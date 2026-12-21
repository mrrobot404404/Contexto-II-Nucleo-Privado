"""Pruebas de Núcleo en el teléfono y el módulo del equipo. Datos temporales y transporte en bucle local."""

import base64
import io
import tempfile
import threading
import time
import unittest
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from pathlib import Path
from xml.etree import ElementTree as ET

from inventario_pc import Control, handler
from movil.conteo import parse, load_catalog, number
from movil.mesa import SEED, DEMO
from movil.enlace_pc import Phone, private


def folio():
    return str(uuid.uuid4())


def guardar(read, action="Conteo", p=DEMO):
    return dict(read, op="save", p=p, action=action, id=folio())


class PruebaMovil(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        fixture = Path(home.name) / "reference-fixture.txt"
        fixture.write_text(
            "\n".join(["B0300480002P"] + [f"TEST-REF-{i:04d}" for i in range(2590)]),
            encoding="utf8",
        )
        read_text = Path.read_text
        def read_fixture(path, *args, **kwargs):
            if path == Path(__file__).resolve().parent / "movil" / "referencia.txt":
                return read_text(fixture, *args, **kwargs)
            return read_text(path, *args, **kwargs)
        with patch.object(Path, "read_text", read_fixture):
            self.control = Control(home.name, "100.74.3.21")
        self.link = self.control.link
        self.m = self.control.mesa
        self.addCleanup(self.m.close)

    def leer(self, text, zone="", p=DEMO):
        return self.m.call(dict(op="read", texts=[text], zone=zone, p=p))

    def estado(self, p=DEMO):
        return self.m.call(dict(op="state", p=p))

    def test_referencia(self):
        state = self.estado(SEED)
        self.assertEqual(state["products"], 2591)
        self.assertEqual(state["project"]["starts"], "2026-12-26")
        self.assertEqual(state["project"]["ends"], "2027-01-02")
        r = self.leer(
            "Código be cero tres cero cero cuatro ocho cero cero cero dos pe, cantidad doce piezas",
            p=SEED,
        )
        self.assertEqual((r["code"], r["quantity"]), ("B0300480002P", 12))
        self.assertEqual(self.estado(SEED)["count"], 0)
        self.assertEqual(
            self.m.call(dict(op="find", p=SEED, key="B0300480002P"))["matches"][0][
                "code"
            ],
            r["code"],
        )

    def test_voz(self):
        for s, q in [
            ("veintiún", 21),
            ("doscientos treinta y dos", 232),
            ("mil doscientos uno", 1201),
            ("0", 0),
            ("cero", 0),
            ("menos dos", None),
            ("2.5", None),
            ("1,5", None),
            ("1000000", None),
        ]:
            self.assertEqual(number(s), q, s)
        for s in ["sí", "confirmo", "confirmar"]:
            self.assertEqual(parse(s, {})["command"], "si")
        self.assertEqual(
            self.leer("ele a be guion cero cero uno cantidad veinte")["code"], "LAB-001"
        )
        self.assertEqual(self.leer("LAB guion cero cero i, cinco")["code"], "LAB-00I")
        r = self.m.call(
            dict(op="read", p=DEMO, texts=["cantidad veintitrés"], awaiting="0007")
        )
        self.assertEqual((r["code"], r["quantity"]), ("0007", 23))

    def test_solo_coincidencias(self):
        for s in [
            "NX-999 1",
            "LAB-00O 10",
            "LAB-001 -3",
            "LAB-001 1.2",
            "LAB-001 cantidad dos o tres",
            "LAB-001 cantidad 2,5",
        ]:
            with self.assertRaises(ValueError, msg=s):
                self.leer(s)
        with self.assertRaises(ValueError):
            parse("12 3", {"12", "123"})
        with self.assertRaises(ValueError):
            self.m.call(dict(op="read", p=DEMO, texts=["LAB-001 2", "LAB-00I 2"]))
        self.assertEqual(self.estado()["lines"], 0)

    def test_foto(self):
        def leer(photo):
            return self.m.call(dict(op="read", p=DEMO, photo=photo))

        r = leer(["Marca", "LAB-002", "LAB-002"])
        self.assertEqual((r["code"], r["quantity"]), ("LAB-002", None))
        for photo in (["SIN-SKU"], ["LAB-001", "LAB-002"]):
            with self.assertRaises(ValueError):
                leer(photo)
        self.assertEqual(self.estado()["lines"], 0)

    def test_valida_al_guardar(self):
        op = guardar(self.leer("LAB-001 5"))
        for change in [
            dict(quantity=None),
            dict(quantity=True),
            dict(quantity=-1),
            dict(quantity=1.2),
            dict(quantity=1000000),
            dict(code="INEXISTENTE"),
            dict(revision="otra"),
            dict(action="Corregir"),
        ]:
            with self.assertRaises(ValueError):
                self.m.call({**op, **change})
        self.assertEqual(self.estado()["lines"], 0)

    def test_concurrencia_y_reintento(self):
        op = guardar(self.leer("LAB-001 3", "A1"))
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(self.m.call, [op] * 16))
        self.assertEqual({s["qty"] for s in results}, {3})
        self.assertEqual(
            self.m.db.execute("select count(*) from movements").fetchone()[0], 1
        )
        with self.assertRaises(ValueError):
            self.m.call(dict(op, quantity=8))
        with self.assertRaises(ValueError):
            self.m.call(dict(op, id=folio()))
        self.assertEqual(self.estado()["qty"], 3)

    def test_corregir_ubicaciones_y_deshacer(self):
        for raw, zone, action in [
            ("0007 9", "a", "Conteo"),
            ("0007 2", "B", "Conteo"),
            ("0007 2", "A", "Sumar"),
            ("0007 0", "b", "Corregir"),
        ]:
            state = self.m.call(guardar(self.leer(raw, zone), action))
        self.assertEqual((state["lines"], state["count"], state["qty"]), (2, 1, 11))
        op = dict(op="undo", p=DEMO, id=folio(), seq=state["last"]["seq"])
        after = self.m.call(op)
        self.assertEqual(after["qty"], 13)
        self.assertEqual(self.m.call(op)["qty"], 13)
        with self.assertRaises(ValueError):
            self.m.call(dict(op, id=folio()))
        self.assertEqual(self.estado(SEED)["qty"], 0)

    def test_excel(self):
        self.m.call(guardar(self.leer("0007 0", "a")))
        self.m.call(guardar(self.leer("LAB-001 55", "B")))
        book = self.m.call(dict(op="book", p=DEMO))
        buf = base64.b64decode(book["data"])
        self.assertEqual(self.m.excel_path(DEMO).read_bytes(), buf)
        with zipfile.ZipFile(io.BytesIO(buf)) as wb:
            self.assertIsNone(wb.testzip())
            for i in [1, 2]:
                root = ET.fromstring(wb.read(f"xl/worksheets/sheet{i}.xml"))
                self.assertEqual(len(root.findall(".//{*}row")), 5)
                self.assertFalse(root.findall(".//{*}f"))
                self.assertIsNotNone(root.find(".//{*}autoFilter"))
                if i == 1:
                    self.assertEqual(
                        root.find('.//{*}c[@r="A4"]/{*}is/{*}t').text, "0007"
                    )
                    self.assertEqual(root.find('.//{*}c[@r="B4"]/{*}v').text, "0")
                    self.assertEqual(root.find('.//{*}c[@r="B5"]/{*}v').text, "55")
        self.assertEqual(set(load_catalog(buf)), {"0007", "LAB-001"})

    def test_excel_ocupado(self):
        with patch("movil.mesa.os.replace", side_effect=PermissionError):
            r = self.m.call(guardar(self.leer("0007 14")))
            self.assertTrue(r["dirty"])
            self.assertEqual(r["qty"], 14)
            with self.assertRaises(ValueError):
                self.m.call(dict(op="book", p=DEMO))
        # States remain cheap while the background retry coalesces updates.
        deadline = time.monotonic() + 4
        while self.estado()["dirty"] and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertFalse(self.estado()["dirty"])
        self.assertTrue(self.m.excel_path(DEMO).exists())

    def test_importar_y_fijar(self):
        op = dict(
            op="catalog",
            p=SEED,
            name="catalogo.csv",
            data=base64.b64encode(
                "Código;Descripción;Presencia\n0004;Tornillo;En ambos\nABC;Tuerca;Solo en VEMSI\nX;A;Solo en SAE".encode()
            ).decode(),
        )
        preview = self.m.call(op)
        self.assertEqual(preview["preview"], 2)
        self.assertEqual(self.estado(SEED)["products"], 2591)
        op["apply"] = preview["revision"]
        self.assertEqual(self.m.call(op)["products"], 2)
        self.m.call(guardar(self.leer("0004 cantidad 20", p=SEED), p=SEED))
        with self.assertRaises(ValueError):
            self.m.call(op)
        with self.assertRaises(ValueError):
            self.m.call(dict(op, p=DEMO))
        with self.assertRaises(ValueError):
            self.leer("X 1", p=SEED)
        self.assertEqual(self.estado(SEED)["qty"], 20)

    def test_csv_problemas(self):
        for data in [
            "",
            "sku,nombre\nR,r\nR,otra",
            "A,B\n1,2",
            "Código\n=2+1",
            "Clave,Presencia\nAB,Pendiente",
        ]:
            with self.assertRaises(ValueError):
                load_catalog(data.encode())

    def test_idea_y_fechas(self):
        op = dict(
            op="create",
            p=folio(),
            title="Preparar resumen",
            idea="Resultados de la semana",
            kind="analisis",
            starts="2026-12-27",
            ends="2026-12-26",
            steps=["Revisar valores"],
        )
        with self.assertRaises(ValueError):
            self.m.call(op)
        op["ends"] = "2026-12-28"
        self.m.call(op)
        self.m.call(
            dict(op="plan", p=op["p"], steps=["Revisar valores", "Calcular variación"])
        )
        pr = self.m.call(dict(op="step", p=op["p"], at=0, done=True))["project"]
        self.assertTrue(pr["steps"][0]["done"])
        self.assertEqual(len(pr["steps"]), 2)
        with self.assertRaises(ValueError):
            self.link.start(op["p"])

    def test_sesion_exclusiva_y_expiracion(self):
        sender = "100.80.2.9"
        for ip in ["8.8.8.8", "127.0.0.1", "192.168.0.1", "test", "100.128.0.1"]:
            self.assertFalse(private(ip))
        code = self.link.start(DEMO)["code"]
        with self.assertRaises(ValueError):
            self.link.remote(dict(op="pair", code=code), "8.8.8.8", "")
        result = self.link.remote(dict(op="pair", code=code), sender, "")
        t = result["token"]
        for b, host, token in [
            (dict(op="pair", code=code), sender, ""),
            (dict(op="state", p=DEMO), sender, ""),
            (dict(op="state", p=SEED), sender, t),
            (dict(op="catalog", p=DEMO), sender, t),
            (dict(op="state", p=DEMO), "100.80.2.10", t),
        ]:
            with self.assertRaises(ValueError):
                self.link.remote(b, host, token)
        self.link.expires = 0
        with self.assertRaises(ValueError):
            self.link.remote(dict(op="state", p=DEMO), sender, t)
        self.link.start(DEMO)
        for _ in range(5):
            with self.assertRaises(ValueError):
                self.link.remote(dict(op="pair", code=""), sender, "")
        self.assertFalse(self.link.info()["p"])

    def test_circuito_telefono_pc_http(self):
        # Solo la prueba usa la dirección de bucle local en vez de la interfaz privada.
        with (
            ThreadingHTTPServer(("127.0.0.1", 0), handler(self.control, True)) as srv,
            patch("movil.enlace_pc.private", side_effect=lambda ip: ip == "127.0.0.1"),
            patch("movil.enlace_pc.PORT", srv.server_port),
        ):
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                code = self.link.start(DEMO)["code"]
                tel = Phone()
                tel.call(dict(op="pair", ip="127.0.0.1", code=code))

                def ask(op, **kwargs):
                    return tel.call(dict(op=op, p=DEMO, **kwargs))

                self.assertEqual([x["id"] for x in ask("state")["projects"]], [DEMO])
                op = guardar(
                    ask("read", texts=["LAB-002 cantidad dieciséis"], zone="B7")
                )
                self.assertEqual(tel.call(op)["qty"], 16)
                self.assertEqual(tel.call(op)["qty"], 16)
                self.assertEqual(self.estado()["qty"], 16)
                self.assertEqual(
                    base64.b64decode(ask("book")["data"]),
                    self.m.excel_path(DEMO).read_bytes(),
                )
                tel.call(dict(op="bye"))
                self.assertFalse(self.link.info()["active"])
                with self.assertRaises(ValueError):
                    ask("state")
            finally:
                srv.shutdown()


if __name__ == "__main__":
    unittest.main()

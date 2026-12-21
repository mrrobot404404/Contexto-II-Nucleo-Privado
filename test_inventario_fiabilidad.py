import base64
import csv
import io
import json
import shutil
import tempfile
import unittest
import uuid
import zipfile
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

from movil.busqueda_contexto import search
from movil.conteo import load_alias_families, load_catalog, load_catalog_details
from movil.enlace_pc import Link
from movil.mesa import DEMO, SEED, Mesa


class Reliability(unittest.TestCase):
    def test_lock_and_stable_instance(self):
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as other:
            first = Mesa(root)
            self.addCleanup(first.close)
            original = first.instance_id
            self.assertEqual(first.call(dict(op="state", p=DEMO))["instanceId"], original)
            self.assertEqual(str(uuid.UUID(original)), original)
            with self.assertRaisesRegex(RuntimeError, "otra instancia"):
                Mesa(Path(root) / ".")
            link = Link(first, "100.70.0.1")
            self.assertEqual(link.info()["instanceId"], original)
            pairing = link.start(DEMO)
            with self.assertRaisesRegex(ValueError, "instancia"):
                link.remote(dict(op="pair", code=pairing["code"], instanceId=str(uuid.uuid4())),
                            "100.70.0.2", "")
            self.assertEqual(link.info()["code"], pairing["code"])
            paired = link.remote(dict(op="pair", code=pairing["code"], instanceId=original),
                                 "100.70.0.2", "")
            self.assertEqual(paired["instanceId"], original)
            read = first.call(dict(op="read", p=DEMO, texts=["LAB-001 6"]))
            save = dict(read, op="save", p=DEMO, id=str(uuid.uuid4()), action="Conteo")
            with self.assertRaisesRegex(ValueError, "instancia"):
                link.remote(dict(save, instanceId=str(uuid.uuid4())), "100.70.0.2", paired["token"])
            self.assertEqual(first.call(dict(op="state", p=DEMO))["qty"], 0)
            first.close(); first.close()
            shutil.copyfile(Path(root) / "proyectos.sqlite3", Path(other) / "proyectos.sqlite3")
            reopened = Mesa(root)
            distinct = Mesa(other)
            try:
                self.assertEqual(reopened.instance_id, original)
                self.assertNotEqual(distinct.instance_id, original)
            finally:
                reopened.close(); distinct.close()

    def test_excel_coalesced_then_book_fresh(self):
        with tempfile.TemporaryDirectory() as root:
            mesa = Mesa(root)
            try:
                first = mesa.call(dict(op="read", p=DEMO, texts=["LAB-001 3"]))
                second = mesa.call(dict(op="read", p=DEMO, texts=["LAB-002 7"]))
                with patch.object(mesa, "_schedule_excel"), patch("movil.mesa.time.monotonic", return_value=40):
                    with patch.object(mesa, "workbook", wraps=mesa.workbook) as writer:
                        for row in (first, second):
                            mesa.call(dict(row, op="save", p=DEMO, id=str(uuid.uuid4()), action="Conteo"))
                        for _ in range(6):
                            st = mesa.call(dict(op="state", p=DEMO))
                            self.assertEqual(st["qty"], 10)
                        self.assertTrue(st["dirty"])
                        self.assertEqual(writer.call_count, 1)
                        self.assertTrue(mesa.call(dict(op="book", p=DEMO))["data"])
                        self.assertEqual(writer.call_count, 2)
                        self.assertFalse(mesa.call(dict(op="state", p=DEMO))["dirty"])
                        self.assertEqual(list(Path(root).glob("*.nuevo")), [])
            finally:
                mesa.close()

    def test_csv_quoted_semicolon_and_unicode(self):
        raw = 'Lista preliminar,a,b,c,d\\n"S K U";Descripción\\n"0007";"Tuerca, tórica, x"\\n'
        raw = raw.replace('\\n','\n')
        self.assertEqual(load_catalog(raw.encode("utf-16")), {"0007": "Tuerca, tórica, x"})
        self.assertEqual(load_catalog("SKU,Descripción\r\n007,\"Llave; 7\"\r\n".encode()), {"007": "Llave; 7"})

    def test_xlsx_visible_sheet_in_workbook_order(self):
        book = io.BytesIO()
        with zipfile.ZipFile(book, "w") as z:
            z.writestr("xl/workbook.xml", '<workbook xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="hidden" state="hidden" r:id="rA"/><sheet name="intro" r:id="rB"/><sheet name="Actual" r:id="rC"/></sheets></workbook>')
            z.writestr("xl/_rels/workbook.xml.rels", '<Relationships><Relationship Id="rA" Type="local/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rB" Type="local/worksheet" Target="worksheets/sheet2.xml"/><Relationship Id="rC" Type="local/worksheet" Target="worksheets/catalog.xml"/></Relationships>')
            def ws(header, code):
                return f'<worksheet><sheetData><row><c r="A1" t="inlineStr"><is><t>{header}</t></is></c></row><row><c r="A2" t="inlineStr"><is><t>{code}</t></is></c></row></sheetData></worksheet>'
            z.writestr("xl/worksheets/sheet1.xml", ws("SKU", "THIS-HIDDEN"))
            z.writestr("xl/worksheets/sheet2.xml", ws("Resumen", "THIS-TITLE"))
            z.writestr("xl/worksheets/catalog.xml", ws("Código", "0007"))
        self.assertEqual(load_catalog(book.getvalue()), {"0007": ""})
        self.assertEqual(load_catalog_details(book.getvalue(), sheet="Actual")[0], {"0007": ""})
        with self.assertRaisesRegex(ValueError, "no existe"):
            load_catalog_details(book.getvalue(), sheet="hidden")
        with self.assertRaisesRegex(ValueError, "solo para libros"):
            load_catalog_details(b"SKU\nX1\n", sheet="una hoja")


    def test_current_family_never_hides_explicit_other_target(self):
        catalog = {"A-1": "Batería motoneta 12N6.5", "A-2": "Batería 12N6.50",
                   "B-1": "Llave perica reforzada", "C-1": "Cargador para batería 12N6.5"}
        self.assertEqual(search(catalog.items(), "doce de la 12N6,5", "bateria")["matches"][0]["code"], "A-1")
        for raw, code in [("B-1","B-1"), ("Busca llave perica","B-1"), ("Cargador para batería", "C-1")]:
            st = search(catalog.items(), raw, "bateria")
            self.assertEqual(st["family"], "")
            self.assertEqual(st["matches"][0]["code"], code)
        st = search(catalog.items(), "12N6.50", "bateria")
        self.assertEqual([m["code"] for m in st["matches"]], ["A-2"])


    def test_alias_config_editable_and_duplicate_rejected(self):
        families = load_alias_families()
        self.assertIn("baterias", families["bateria"]["aliases"])
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "familias.json"
            config = {"freno": {"label":"Frenos","aliases":["freno","frenos"],"exclude_before":[]}}
            path.write_text(json.dumps(config), encoding="utf8")
            self.assertEqual(load_alias_families(path)["freno"]["aliases"], ("freno", "frenos"))
            config["otro"] = {"label":"Duplicado","aliases":["frenos"],"exclude_before":[]}
            path.write_text(json.dumps(config), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "una sola familia"):
                load_alias_families(path)

    def test_reconciliation_opt_in_and_preview_bound_to_options(self):
        data = b"SKU;Descripcion;Presencia;Existencia teorica\n0007;Llave;En ambos;10\n0080;Rin;Pendiente;4\n"
        with self.assertRaisesRegex(ValueError, "Presencia"):
            load_catalog_details(data, theoretical=True)
        with self.assertRaisesRegex(ValueError, "booleanas"):
            load_catalog_details(data, ignore_presence="true")
        with tempfile.TemporaryDirectory() as root:
            mesa = Mesa(root)
            try:
                request = dict(op="catalog", p=SEED, name="corte-ficticio.csv",
                               data=base64.b64encode(data).decode(),
                               ignore_presence=True, theoretical=True)
                before = mesa.call(dict(op="state", p=SEED))["products"]
                preview = mesa.call(request)
                self.assertEqual(preview["theoretical"], 2)
                self.assertTrue(preview["ignore_presence"])
                other = mesa.call(dict(request, apply=preview["revision"], theoretical=False))
                self.assertNotEqual(preview["revision"], other["revision"])
                self.assertEqual(mesa.call(dict(op="state", p=SEED))["products"], before)
                accepted = mesa.call(dict(request, apply=preview["revision"]))
                self.assertEqual((accepted["products"], accepted["theoretical"]), (2, 2))
                for zone, qty in (("A", 3), ("B", 9)):
                    read = mesa.call(dict(op="read", p=SEED, texts=[f"0007 {qty}"], zone=zone))
                    mesa.call(dict(read, op="save", p=SEED, action="Conteo", id=str(uuid.uuid4())))
                blob = base64.b64decode(mesa.call(dict(op="book", p=SEED))["data"])
                with zipfile.ZipFile(io.BytesIO(blob)) as z:
                    for name in z.namelist():
                        if name.endswith((".xml", ".rels")):
                            ET.fromstring(z.read(name))
                    tab = ET.fromstring(z.read("xl/worksheets/sheet3.xml"))
                    cell = lambda address: tab.find(f'.//{{*}}c[@r="{address}"]')
                    self.assertEqual(cell("C4").findtext("{*}v"), "10")
                    self.assertEqual(cell("D4").findtext("{*}v"), "12")
                    self.assertEqual(cell("E4").findtext("{*}v"), "2")
                    self.assertEqual(cell("C5").findtext("{*}v"), "4")
                    self.assertIsNone(cell("D5"))
                    self.assertIsNone(cell("E5"))
                    self.assertEqual(cell("F5").findtext("{*}is/{*}t"), "Sin conteo")
                    workbook = ET.fromstring(z.read("xl/workbook.xml"))
                    self.assertEqual(len(workbook.findall(".//{*}sheet")), 3)
            finally:
                mesa.close()

    def test_exports_share_counts_and_keep_sku_text(self):
        data = (b"SKU;Descripcion;Existencias VEMSI\n"
                b"0007;=3+4;10\n0080;Pendiente;4\n0090;Sin referencia;\n")
        with tempfile.TemporaryDirectory() as root:
            mesa = Mesa(root)
            try:
                with self.assertRaisesRegex(ValueError, "importa"):
                    mesa.call(dict(op="book", p=SEED, format="csv"))
                source = dict(op="catalog", p=SEED, name="=corte-sintetico",
                              data=base64.b64encode(data).decode(), theoretical=True)
                preview = mesa.call(source)
                mesa.call(dict(source, apply=preview["revision"]))
                for zone, sku, quantity in (("A","0007",3),("B","0007",7),("A","0090",1)):
                    read = mesa.call(dict(op="read", p=SEED, texts=[f"{sku} {quantity}"], zone=zone))
                    mesa.call(dict(read, op="save", p=SEED, action="Conteo", id=str(uuid.uuid4())))
                outputs = {kind:mesa.call(dict(op="book", p=SEED, format=kind))
                           for kind in ("xlsx","csv","json")}
                jd = json.loads(base64.b64decode(outputs["json"]["data"]))
                self.assertEqual(jd["esquema"], outputs["json"]["schema"])
                self.assertEqual(jd["unidad"], "pieza")
                self.assertEqual(jd["fuente_teorica"], "=corte-sintetico")
                expected = [("0007",10,10,0,2),("0080",4,None,None,0),("0090",None,1,None,1)]
                self.assertEqual([tuple(row[k] for k in ("sku","existencia_teorica","conteo_fisico",
                    "diferencia","ubicaciones_contadas")) for row in jd["filas"]], expected)
                csvdoc = base64.b64decode(outputs["csv"]["data"]).decode("utf-8-sig")
                stated = list(csv.DictReader(io.StringIO(csvdoc)))
                self.assertEqual(stated[0]["descripcion"], "'=3+4")
                self.assertEqual(stated[0]["fuente_teorica"], "'=corte-sintetico")
                self.assertEqual([tuple(row[k] for k in ("sku","existencia_teorica","conteo_fisico",
                    "diferencia","ubicaciones_contadas")) for row in stated],
                    [tuple("" if v is None else str(v) for v in row) for row in expected])
                with zipfile.ZipFile(io.BytesIO(base64.b64decode(outputs["xlsx"]["data"]))) as z:
                    sheet = ET.fromstring(z.read("xl/worksheets/sheet3.xml"))
                    rows = []
                    for i in range(4,7):
                        vals = []
                        for col in "ACDEG":
                            c = sheet.find(f'.//{{*}}c[@r="{col}{i}"]')
                            vals.append(None if c is None else (c.findtext("{*}is/{*}t") if col=="A"
                                                               else int(c.findtext("{*}v"))))
                        rows.append(tuple(vals))
                    self.assertEqual(rows, expected)
                self.assertEqual(mesa.call(dict(op="state", p=SEED))["qty"], 11)
            finally:
                mesa.close()

    def test_acknowledgment_replays_the_exact_request_not_latest(self):
        with tempfile.TemporaryDirectory() as root:
            mesa = Mesa(root)
            try:
                first = mesa.call(dict(op="read", p=DEMO, zone="A", texts=["LAB-001 3"]))
                req = dict(first, op="save", p=DEMO, id=str(uuid.uuid4()), action="Conteo")
                accepted = mesa.call(req)
                second = mesa.call(dict(op="read", p=DEMO, zone="A", texts=["LAB-001 7"]))
                other = mesa.call(dict(second, op="save", p=DEMO, id=str(uuid.uuid4()), action="Sumar"))
                self.assertEqual(other["receipt"]["total"], 10)
                replay = mesa.call(req)
                self.assertEqual(replay["last"]["total"], 10)
                self.assertEqual(replay["receipt"], accepted["receipt"])
                self.assertEqual(replay["receipt"],
                                 dict(id=req["id"], code="LAB-001", zone="A", op="Conteo", total=3))
                undone_id = str(uuid.uuid4())
                undo = mesa.call(dict(op="undo", p=DEMO, seq=other["last"]["seq"], id=undone_id))
                self.assertEqual(undo["receipt"], dict(id=undone_id, code="LAB-001", zone="A",
                                                      op="Deshacer", total=3))
            finally:
                mesa.close()

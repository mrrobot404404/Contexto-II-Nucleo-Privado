"""Verifica el catálogo histórico por el enlace de un solo inventario en una carpeta temporal."""

import base64, sys, uuid, tempfile, time
from pathlib import Path
from unittest.mock import patch
from inventario_pc import Control
from movil.mesa import SEED, DEMO
from movil.enlace_pc import Phone
from test_servidor import start_api
from openpyxl import load_workbook


def run(path):
    with tempfile.TemporaryDirectory() as root:
        pc = Control(root, "100.67.1.2")
        api = start_api(pc)
        try:
            b = dict(
                op="catalog",
                p=SEED,
                data=base64.b64encode(path.read_bytes()).decode(),
                name=path.name,
            )
            draft = pc.local(b)
            assert draft["preview"] == 1680 and not draft["theoretical"]
            pc.local(dict(b, apply=draft["revision"]))
            assert pc.mesa.state(SEED)["qty"] == 0
            with (
                patch(
                    "movil.enlace_pc.private", side_effect=lambda ip: ip == "127.0.0.1"
                ),
                patch("movil.enlace_pc.PORT", api.server_port),
            ):
                code = pc.local(dict(op="pairStart", p=SEED, workspace=False))["code"]
                phone = Phone()
                pair = phone.call(dict(op="pair", ip="127.0.0.1", code=code))
                assert not pair["workspace"]
                session = str(uuid.uuid4())

                def say(text, p=SEED):
                    return phone.call(
                        dict(
                            op="conversar",
                            p=p,
                            dialog=session,
                            zone="MUESTRA",
                            texts=[text],
                            remote=True,
                        )
                    )

                try:
                    say("chicotes", DEMO)
                except ValueError:
                    pass
                else:
                    raise AssertionError("No debe entrar a otro inventario")
                assert "code" not in say("chicotes de 003")
                assert say("chicotes de 001")["total"] > 1
                assert say("el de freno de FT125")["code"] == "B032IT00101NC"
                result = say("sí agrégale 50")
                read = result["ready"]
                assert read["code"] == "B032IT00101NC" and read["quantity"] == 50
                assert pc.mesa.state(SEED)["qty"] == 0
                packet = dict(
                    op="save",
                    p=SEED,
                    id=str(uuid.uuid4()),
                    remote=True,
                    action=result["action"],
                    **{
                        k: read[k]
                        for k in ("code", "quantity", "zone", "revision", "seq")
                    },
                )
                phone.call(packet)
                assert phone.call(packet)["qty"] == 50
                assert say("ahora tengo de 02")["familia"] == "Chicotes"
                assert pc.mesa.state(SEED)["qty"] == 50
                for _ in range(60):
                    if not pc.mesa.state(SEED)["dirty"]:
                        break
                    time.sleep(0.05)
                book = load_workbook(pc.mesa.excel_path(SEED), read_only=True)
                for sheet in book.worksheets[:2]:
                    entries = [r for r in sheet.values if "B032IT00101NC" in r]
                    assert len(entries) == 1 and 50 in entries[0]
                book.close()
                print(
                    "OK · 1680 referencias sin cantidades iniciales, enlace HTTP limitado a un inventario y un solo registro de prueba en ambas hojas del Excel temporal."
                )
        finally:
            api.shutdown()
            api.server_close()
            pc.mesa.close()


if __name__ == "__main__":
    run(
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else Path(__file__).parent / "Referencias" / "Catalogo-Merida-2026-11-30.csv"
    )

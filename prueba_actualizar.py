"""Comprueba la continuidad del inventario entre los motores 1.0 y 1.1.

Uso: python prueba_actualizar.py <carpeta del proyecto extraído de la versión 1.0>
Solo usa el motor de la carpeta de origen si proviene de tu copia de confianza.
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile


def main():
    previous = Path(sys.argv[1]).resolve()
    current = Path(__file__).resolve().parent
    assert previous != current and (previous / "movil/mesa.py").is_file()
    with tempfile.TemporaryDirectory() as td:
        payload = ""
        for code, folder in (
            (
                """
import uuid
r = db.call(dict(op="read",texts=["LAB-001 12"],p=DEMO,zone="Z1"))
s = dict(r,op="save",p=DEMO,id=str(uuid.uuid4()),action="Conteo")
assert db.call(s)["qty"] == 12
print(json.dumps(s))
""",
                previous,
            ),
            (
                """
import uuid
before = db.call(dict(op="state",p=DEMO))
assert before["qty"] == 12 and before["lines"] == 1
assert db.call(json.loads(sys.stdin.read()))["qty"] == 12
r = db.call(dict(op="read",texts=["0007 4"],p=DEMO,zone="Z2"))
after = db.call(dict(r,op="save",p=DEMO,id=str(uuid.uuid4()),action="Conteo"))
assert after["qty"] == 16 and after["lines"] == 2
assert db.call(dict(op="state",p=SEED))["count"] == 0
print(json.dumps(str(db.excel_path(DEMO))))
""",
                current,
            ),
        ):
            script = (
                "import json,sys; from movil.mesa import Mesa,DEMO,SEED; db=Mesa(sys.argv[1])\n"
                + code
                + "\ndb.close()"
            )
            result = subprocess.run(
                [sys.executable, "-X", "utf8", "-c", script, td],
                input=payload,
                check=False,
                capture_output=True,
                cwd=folder,
                encoding="utf8",
                timeout=45,
            )
            if result.returncode:
                raise RuntimeError(result.stderr)
            payload = result.stdout.strip()
        with ZipFile(json.loads(payload)) as book:
            assert book.testzip() is None
            rows, moves = [
                ET.fromstring(book.read(f"xl/worksheets/sheet{i}.xml")).findall(
                    ".//{*}row"
                )[3:]
                for i in (1, 2)
            ]
            assert len(rows) == len(moves) == 2
            assert {
                r[0].findtext(".//{*}t"): int(r[1].findtext("{*}v")) for r in rows
            } == {"LAB-001": 12, "0007": 4}
        print("1.0 → 1.1 · Dos procesos sobre un directorio temporal")
        print(
            "Primera partida conservada, reintento sin duplicado y segunda partida registrada."
        )
        print(
            "Excel con 16 piezas y dos movimientos. Inventario real de la prueba sin cambios."
        )


if __name__ == "__main__":
    main()

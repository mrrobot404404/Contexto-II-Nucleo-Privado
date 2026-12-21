"""Prueba opcional de volumen. Todos los totales son ficticios y se usan carpetas temporales."""

import json
import tempfile
import uuid
import zipfile
from pathlib import Path
from time import monotonic
from xml.etree import ElementTree as ET
from movil.mesa import Mesa, SEED


def main():
    with tempfile.TemporaryDirectory() as tmp:
        db = Mesa(tmp)
        ref = Path(__file__).parent / "movil" / "referencia.txt"
        codes = ref.read_text(encoding="utf8").splitlines()
        assert len(codes) == len(set(codes)) == 2591
        expected = {}
        started = monotonic()
        for i, sku in enumerate(codes):
            units = (i * 7 + 2) % 37
            expected[sku] = units
            capture = db.call(
                dict(
                    op="read",
                    p=SEED,
                    texts=[sku + " cantidad " + str(units)],
                    zone="PRUEBA-" + str(i // 500),
                )
            )
            assert (capture["code"], capture["quantity"]) == (sku, units)
            result = db.call(
                dict(capture, op="save", p=SEED, action="Conteo", id=str(uuid.uuid4()))
            )
            assert not result["dirty"] and result["count"] == i + 1
            if (i + 1) % 250 == 0:
                print(
                    i + 1, "partidas", round(monotonic() - started, 1), "s", flush=True
                )
        db.close()
        db = Mesa(tmp)
        result = db.call(dict(op="state", p=SEED))
        assert result["qty"] == sum(expected.values())
        assert result["count"] == result["lines"] == len(expected)
        with zipfile.ZipFile(db.excel_path(SEED)) as z:
            assert z.testzip() is None
            rows = ET.fromstring(z.read("xl/worksheets/sheet1.xml")).findall(
                ".//{*}row"
            )[3:]
            entries = {
                r[0].findtext(".//{*}t"): int(r[1].findtext("{*}v")) for r in rows
            }
            assert len(rows) == len(codes) and expected == entries
            moves = ET.fromstring(z.read("xl/worksheets/sheet2.xml")).findall(
                ".//{*}row"
            )[3:]
            assert len(moves) == len(rows)
        db.close()
        print(
            json.dumps(
                dict(
                    prueba="Inventario completo con cantidades ficticias",
                    codigos=len(entries),
                    piezas=sum(expected.values()),
                    movimientos=len(moves),
                    reapertura=True,
                    excel_verificado=True,
                    duracion_segundos=round(monotonic() - started, 1),
                ),
                ensure_ascii=False,
            ),
            flush=True,
        )


if __name__ == "__main__":
    main()

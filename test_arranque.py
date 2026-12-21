"""Reproduce el arranque del lanzador de escritorio con datos efímeros."""

import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import unittest
from urllib.parse import urljoin
from urllib.request import Request, build_opener, ProxyHandler
import uuid
import zipfile


class Arranque(unittest.TestCase):
    def test_lanzador_y_libro_en_carpeta_temporal(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(__file__).parent
            args = [
                sys.executable,
                "-X",
                "utf8",
                str(root / "nucleo.py"),
                "--inventario",
                "--inicio", "inventario",
                "--port",
                "0",
                "--data",
                str(Path(d) / "local.json"),
                "--carpeta-inventario",
                str(Path(d) / "prueba"),
            ]
            env = {**os.environ, "PATH": d, "ProgramFiles": d}
            with subprocess.Popen(
                args,
                cwd=d,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf8",
                env=env,
            ) as child:
                try:
                    q = queue.Queue()
                    threading.Thread(
                        target=lambda: q.put(child.stdout.readline()), daemon=True
                    ).start()
                    start = q.get(timeout=18).strip()
                    self.assertIn("http://127.0.0.1:", start)
                    url = start.split(" ", 1)[1]
                    self.assertTrue(url.endswith("/movil/inicio.html"))
                    http = build_opener(ProxyHandler({}))
                    with http.open(url, timeout=8) as r:
                        self.assertIn("movil.js", r.read().decode())

                    def post(op, **fields):
                        body = dict(fields, op=op, p="ensayo")
                        req = Request(
                            urljoin(url, "/movil/api"),
                            json.dumps(body).encode(),
                            headers={"Content-Type": "application/json", "X-Mesa": "1"},
                        )
                        with http.open(req, timeout=8) as r:
                            return json.load(r)

                    status = post("pairInfo")
                    self.assertTrue(status["escritorio"])
                    self.assertEqual(status["release"], "1.4.0-lab")
                    self.assertEqual(Path(status["folder"]), Path(d) / "prueba")
                    state = post("state")
                    self.assertEqual(state["qty"], 0)
                    r = post("read", texts=["LAB guion cero cero uno cantidad doce"])
                    op = dict(r, id=str(uuid.uuid4()), action="Conteo")
                    self.assertEqual(post("save", **op)["qty"], 12)
                    self.assertEqual(post("save", **op)["qty"], 12)
                    file = Path(d) / "prueba" / "Inventario-ensayo.xlsx"
                    with zipfile.ZipFile(file) as book:
                        self.assertIsNone(book.testzip())
                        self.assertIn(
                            "LAB-001", book.read("xl/worksheets/sheet1.xml").decode()
                        )
                    with http.open(urljoin(url, "/"), timeout=8) as r:
                        self.assertIn("returnHome", r.read().decode())
                finally:
                    child.terminate()
                    child.wait(timeout=10)


if __name__ == "__main__":
    unittest.main()

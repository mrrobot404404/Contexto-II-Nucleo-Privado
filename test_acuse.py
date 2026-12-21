import json
from contextlib import ExitStack
from datetime import datetime
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from urllib.request import Request, urlopen
from uuid import uuid4


class AcuseHTTP(unittest.TestCase):
    def test_recibo_persistente_sin_reenvio_ni_modelo(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as processes:
            data = Path(directory) / "acuse.json"
            task = dict(id=str(uuid4()), text="Planear prueba ficticia",
                        project="Recepción de laboratorio", priority="normal")

            def start():
                p = subprocess.Popen([sys.executable, "-X", "utf8", str(Path(__file__).with_name("nucleo.py")),
                                      "--solo-recepcion", "--port", "0", "--data", str(data)],
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
                processes.callback(stop, p)
                line = p.stdout.readline().strip()
                self.assertRegex(line, r"^Núcleo: http://127\.0\.0\.1:\d+$")
                return p, re.search(r"http://\S+", line).group()

            def stop(p):
                if p.poll() is None:
                    p.terminate()
                p.communicate(timeout=5)

            def get(root, body=None):
                data = None if body is None else json.dumps(body).encode()
                headers = {} if body is None else {"Content-Type":"application/json",
                                                     "X-Nucleo":"1", "Origin":root}
                req = Request(root + ("/api/state" if body is None else "/api/tasks"),
                              data=data, headers=headers)
                with urlopen(req, timeout=3) as reply:
                    return json.load(reply)

            process, root = start()
            snapshot = get(root, task)
            self.assertEqual(snapshot["mode"], "solo-recepcion")
            first = snapshot["tasks"][0]
            receipt = first["receipt"]
            self.assertEqual(receipt["request_id"], task["id"])
            self.assertEqual(receipt["receiver"], "nucleo-lab-local")
            self.assertEqual(receipt["status"], "recibida")
            self.assertEqual(datetime.fromisoformat(receipt["received_at"]).utcoffset().total_seconds(), 0)
            self.assertEqual(first["status"], "pendiente")
            self.assertIsNone(first["assignment"])
            self.assertEqual(json.loads(data.read_text(encoding="utf-8"))["tasks"],
                             [{k: v for k, v in first.items() if k != "reason"}])
            self.assertEqual(get(root, task)["tasks"], [first])
            stop(process)
            process, root = start()
            self.assertEqual(get(root)["tasks"], [first])
            self.assertEqual(get(root, task)["tasks"], [first])
            print("Acuse real de laboratorio:", json.dumps(receipt, ensure_ascii=False))

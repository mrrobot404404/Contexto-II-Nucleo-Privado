import json
import tempfile
import threading
import unittest
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

from nucleo import Conflict, DataLock, Lab, Ollama, handler


class LocalMock(BaseHTTPRequestHandler):
    calls = []
    def send_payload(self, payload):
        data = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.send_payload({"models": [{"name": "A"}, {"name": "B"}]})

    def do_POST(self):
        doc = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.calls.append(doc)
        task = json.loads(doc["messages"][1]["content"])
        if "fallo" in task["tarea"]:
            self.send_error(500)
        elif "incompleto" in task["tarea"]:
            self.send_payload({"message": {"content": "Parcial"}, "done": False})
        elif "gigante" in task["tarea"]:
            self.send_payload({"message": {"content": "x" * 2_000_050}, "done": True})
        elif "surrogate" in task["tarea"]:
            self.send_payload({"message": {"content": "mal \ud800 texto"}, "done": True})
        else:
            self.send_payload({"message": {"content": "Evidencia de prueba"}, "done": True})

    def log_message(self, *args):
        pass


def body(text, priority="normal"):
    return dict(id=str(uuid.uuid4()), text=text, project="Proyecto ficticio", priority=priority)


class Flows(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.file = Path(self.temp.name) / "state.json"
        LocalMock.calls.clear()
        self.provider = ThreadingHTTPServer(("127.0.0.1", 0), LocalMock)
        self.addCleanup(self.provider.server_close)
        self.addCleanup(self.provider.shutdown)
        threading.Thread(target=self.provider.serve_forever, daemon=True).start()
        self.client = Ollama(self.provider.server_port)
        self.lab = Lab(self.file, self.client)
        self.config(True)

    def config(self, active, model="A", roles=None):
        self.lab.update_motor(dict(id="ollama", active=active, roles=roles if roles is not None else
                                   ["auditoria", "planeacion", "despacho", "ejecucion"], model=model))

    def by_id(self, item):
        return next(t for t in self.lab.state()["tasks"] if t["id"] == item["id"])

    def test_priority_switch_role_and_model_without_binding_task(self):
        self.lab.tick()
        self.config(False)
        plan = body("Planear el piloto", "baja")
        audit = body("Auditar el cierre", "alta")
        self.lab.submit(plan)
        self.lab.submit(audit)
        self.assertFalse(self.lab.tick())
        self.assertIsNone(self.by_id(audit)["assignment"])
        self.config(True, "B")
        self.assertTrue(self.lab.tick())
        self.assertEqual(self.by_id(audit)["assignment"]["model"], "B")
        self.assertEqual(self.by_id(audit)["status"], "terminada")
        self.assertEqual(self.by_id(plan)["status"], "pendiente")
        self.config(True, "A", ["planeacion"])
        self.assertTrue(self.lab.tick())
        self.assertEqual(self.by_id(plan)["assignment"]["model"], "A")
        self.assertEqual([x["model"] for x in LocalMock.calls], ["B", "A"])

    def test_unavailable_role_does_not_block_eligible_work(self):
        self.lab.tick()
        self.config(True, roles=["planeacion"])
        self.lab.update_motor(dict(id="nube", active=True, roles=["auditoria"], model="nube-config"))
        blocked = body("Revisar pagos", "alta")
        eligible = body("Organizar entregas", "baja")
        self.lab.submit(blocked)
        self.lab.submit(eligible)
        self.assertTrue(self.lab.tick())
        self.assertEqual(self.by_id(blocked)["status"], "pendiente")
        self.assertEqual(self.by_id(eligible)["status"], "terminada")
        self.assertFalse(self.lab.tick())
        self.assertEqual(len(LocalMock.calls), 1)

    def test_same_task_survives_restart_without_second_effect(self):
        task = body("Redactar guía")
        self.lab.submit(task)
        self.lab.submit(task)
        self.assertTrue(self.lab.tick())
        self.lab = Lab(self.file, self.client)
        self.lab.submit(task)
        self.assertFalse(self.lab.tick())
        self.assertEqual(self.by_id(task)["status"], "terminada")
        self.assertEqual(len(LocalMock.calls), 1)
        with self.assertRaises(Conflict):
            self.lab.submit({**task, "project": "Otro"})

    def test_failure_and_interruption_are_not_replayed(self):
        task = body("Redactar fallo")
        self.lab.submit(task)
        self.assertTrue(self.lab.tick())
        self.assertEqual(self.by_id(task)["status"], "fallida")
        self.assertFalse(self.lab.tick())
        running = body("Planear");
        self.lab.submit(running)
        next(t for t in self.lab.db["tasks"] if t["id"] == running["id"])["status"] = "en_curso"
        self.lab.save()
        self.lab = Lab(self.file, self.client)
        self.assertEqual(self.by_id(running)["status"], "fallida")
        self.assertFalse(self.lab.tick())
        self.assertEqual(len(LocalMock.calls), 1)

    def test_http_rejects_foreign_origin_and_accepts_browser_contract(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
        server.RequestHandlerClass = handler(self.lab, server.server_port)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        root = f"http://127.0.0.1:{server.server_port}"
        task = body("Planear jornada")
        def send(origin, data=task):
            with urlopen(Request(root + "/api/tasks", data=json.dumps(data).encode(),
                        headers={"X-Nucleo": "1", "Origin": origin, "Content-Type": "application/json"})) as r:
                return json.load(r)
        with self.assertRaises(HTTPError) as e:
            send("https://other.invalid")
        self.assertEqual(e.exception.code, 403)
        self.assertEqual(send(root)["tasks"][0]["id"], task["id"])
        with self.assertRaises(HTTPError) as e:
            send(root, {**task, "priority": ["alta"]})
        self.assertEqual(e.exception.code, 400)
        with urlopen(root + "/api/state") as r:
            self.assertEqual(len(json.load(r)["tasks"]), 1)

    def test_atomic_save_failure_and_surrogate_do_not_mutate_ram(self):
        bad = body("Texto \ud800 inválido")
        with self.assertRaises(UnicodeEncodeError):
            self.lab.submit(bad)
        self.assertEqual(self.lab.state()["tasks"], [])
        good = body("Planear respaldo")
        self.lab.submit(good)
        snapshot_motors = json.dumps(self.lab.db["motors"], sort_keys=True)
        with patch.object(self.lab, "save", side_effect=OSError("disco lleno")):
            with self.assertRaises(OSError):
                self.lab.submit(body("Otra tarea"))
            with self.assertRaises(OSError):
                self.lab.update_motor(dict(id="ollama", active=False, roles=[], model="A"))
            with self.assertRaises(OSError):
                self.lab.tick()
        self.assertEqual([t["id"] for t in self.lab.db["tasks"]], [good["id"]])
        self.assertEqual(self.lab.db["tasks"][0]["status"], "pendiente")
        self.assertEqual(json.dumps(self.lab.db["motors"], sort_keys=True), snapshot_motors)
        self.assertEqual(LocalMock.calls, [])

    def test_post_ollama_save_failure_keeps_truth_and_flushes_without_replay(self):
        task = body("Redactar entrega")
        self.lab.submit(task)
        orig_save = self.lab.save
        attempts = {"n": 0}
        def fail_second(data=None):
            attempts["n"] += 1
            if attempts["n"] == 2:
                raise OSError("disco lleno")
            return orig_save(data)
        with patch.object(self.lab, "save", side_effect=fail_second):
            with self.assertRaises(OSError):
                self.lab.tick()
        self.assertEqual(len(LocalMock.calls), 1)
        self.assertEqual(self.by_id(task)["status"], "en_curso")
        self.assertIn("aún no se pudo guardar", self.by_id(task)["reason"])
        self.assertEqual(json.loads(self.file.read_text("utf-8"))["tasks"][0]["status"], "en_curso")
        self.assertTrue(self.lab.tick())
        self.assertEqual(len(LocalMock.calls), 1)
        self.assertEqual(self.by_id(task)["status"], "terminada")
        self.assertEqual(self.by_id(task)["result"], "Evidencia de prueba")
        self.assertEqual(json.loads(self.file.read_text("utf-8"))["tasks"][0]["status"], "terminada")
        self.assertFalse(self.lab.tick())

    def test_post_ollama_save_failure_and_restart_or_surrogate_do_not_replay(self):
        task = body("Redactar persistencia")
        self.lab.submit(task)
        orig_save = self.lab.save
        attempts = {"n": 0}
        def fail_second(data=None):
            attempts["n"] += 1
            if attempts["n"] == 2:
                raise OSError("bloqueado")
            return orig_save(data)
        with patch.object(self.lab, "save", side_effect=fail_second):
            with self.assertRaises(OSError):
                self.lab.tick()
        restarted = Lab(self.file, self.client)
        self.assertEqual(next(t for t in restarted.state()["tasks"] if t["id"] == task["id"])["status"], "fallida")
        self.assertFalse(restarted.tick())
        self.assertEqual(len(LocalMock.calls), 1)
        bad = body("Redactar surrogate")
        restarted.submit(bad)
        self.assertTrue(restarted.tick())
        self.assertEqual(next(t for t in restarted.state()["tasks"] if t["id"] == bad["id"])["status"], "fallida")
        self.assertEqual(restarted.pending_saves, {})
        self.assertEqual(len(LocalMock.calls), 2)

    def test_data_lock_blocks_second_instance(self):
        with DataLock(self.file):
            with self.assertRaises(RuntimeError):
                with DataLock(self.file):
                    pass
        with DataLock(self.file):
            pass

    def test_no_autofijar_y_contrato_de_motor(self):
        self.lab = Lab(self.file.with_name("sin-modelo.json"), self.client)
        row = body("Redactar nota")
        self.lab.submit(row)
        self.assertFalse(self.lab.tick())
        self.assertEqual(self.by_id(row)["status"], "pendiente")
        self.assertEqual(self.lab.db["motors"][0]["model"], "")
        with patch.object(self.client, "models", return_value=["A"]):
            self.assertTrue(self.lab.tick())
        self.assertEqual(self.by_id(row)["assignment"]["model"], "A")
        self.assertEqual(self.lab.db["motors"][0]["model"], "")
        self.lab.update_motor(dict(id="ollama", active=True, roles=["ejecucion"], model="  B  "))
        self.assertEqual(self.lab.db["motors"][0]["model"], "B")
        with self.assertRaises(ValueError):
            self.lab.update_motor(dict(id="ollama", active=True, roles=["ejecucion"], model="   "))
        with self.assertRaises(ValueError):
            self.lab.update_motor(dict(id="nube", active=True, roles=["despacho"], model="nube-x"))
        next(m for m in self.lab.db["motors"] if m["id"] == "nube")["roles"] = ["despacho"]
        self.lab.save()
        dispatch = body("Despachar paquete")
        self.lab.submit(dispatch)
        self.assertFalse(self.lab.tick())
        self.assertEqual(self.by_id(dispatch)["status"], "pendiente")

    def test_ollama_incomplete_and_oversized_responses_fail_without_retry(self):
        inc = body("Redactar incompleto")
        big = body("Redactar gigante")
        self.lab.submit(inc)
        self.lab.submit(big)
        self.assertTrue(self.lab.tick())
        self.assertTrue(self.lab.tick())
        self.assertEqual(self.by_id(inc)["status"], "fallida")
        self.assertEqual(self.by_id(big)["status"], "fallida")
        self.assertFalse(self.lab.tick())
        self.assertEqual(len(LocalMock.calls), 2)

    def test_http_security_motors_conflict_and_errors(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
        server.RequestHandlerClass = handler(self.lab, server.server_port)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        root = f"http://127.0.0.1:{server.server_port}"
        def post(path, raw, headers=None):
            hdr = {"X-Nucleo": "1", "Origin": root, "Content-Type": "application/json"}
            if headers is not None:
                hdr = headers
            with urlopen(Request(root + path, data=raw, headers=hdr)) as r:
                return r.status, json.load(r)
        with urlopen(root + "/") as r:
            self.assertIn("default-src 'none'", r.headers.get("Content-Security-Policy", ""))
            self.assertEqual(r.headers.get("X-Frame-Options"), "DENY")
            self.assertEqual(r.headers.get("X-Content-Type-Options"), "nosniff")
            self.assertEqual(r.headers.get("Cache-Control"), "no-store")
        with self.assertRaises(HTTPError) as e:
            urlopen(Request(root + "/api/state", headers={"Host": "evil.invalid"}))
        self.assertEqual(e.exception.code, 403)
        task = body("Planear revisión")
        with self.assertRaises(HTTPError) as e:
            post("/api/tasks", json.dumps(task).encode(), {"Origin": root, "Content-Type": "application/json"})
        self.assertEqual(e.exception.code, 403)
        with self.assertRaises(HTTPError) as e:
            post("/api/tasks", b"[]")
        self.assertEqual(e.exception.code, 400)
        with self.assertRaises(HTTPError) as e:
            post("/api/tasks", b" " * 80001)
        self.assertEqual(e.exception.code, 400)
        surrogate = json.dumps({**task, "text": "x"}).replace('"x"', '"\\ud800"').encode()
        with self.assertRaises(HTTPError) as e:
            post("/api/tasks", surrogate)
        self.assertEqual(e.exception.code, 400)
        self.assertEqual(self.lab.state()["tasks"], [])
        self.assertEqual(post("/api/tasks", json.dumps(task).encode())[0], 200)
        with self.assertRaises(HTTPError) as e:
            post("/api/tasks", json.dumps({**task, "project": "Otro"}).encode())
        self.assertEqual(e.exception.code, 409)
        motor_ok = dict(id="nube", active=True, roles=["auditoria"], model="nube-lab")
        self.assertEqual(post("/api/motors", json.dumps(motor_ok).encode())[0], 200)
        with self.assertRaises(HTTPError) as e:
            post("/api/motors", json.dumps({**motor_ok, "roles": ["despacho"]}).encode())
        self.assertEqual(e.exception.code, 400)
        other = body("Redactar fallo")
        with patch.object(self.lab, "save", side_effect=OSError("disco lleno")):
            with self.assertRaises(HTTPError) as e:
                post("/api/tasks", json.dumps(other).encode())
        self.assertEqual(e.exception.code, 500)
        self.assertEqual(len(self.lab.state()["tasks"]), 1)


if __name__ == "__main__":
    unittest.main()

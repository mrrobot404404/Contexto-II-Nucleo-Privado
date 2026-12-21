"""Pruebas aisladas. Los clientes solo usan puertos efímeros de esta máquina."""

import base64
import hashlib
import json
import os
import secrets
import socket
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

from flujo import FARO_SHA
from memoria import export_nodes, select
from nucleo import Conflict, Lab, Ollama, ReceptionOnly, handler

TITLE = "Revisar las decisiones del caso Faro"
ROOT = Path(__file__).resolve().parent


def task(text="Visual: Nota de ensayo", **kw):
    return dict(
        {"id": str(uuid4()), "text": text, "project": "Faro", "priority": "normal"},
        **kw,
    )


def node(title="Borrador", **kw):
    return dict(
        {
            "id": str(uuid4()),
            "project": "Faro",
            "version": 1,
            "kind": "decision",
            "active": True,
            "title": title,
            "source": "Minuta LAB",
            "revision": "r1",
            "summary": "Usar datos de ensayo.",
            "links": [],
        },
        **kw,
    )


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def answer(self, data):
        raw = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        try:
            self.wfile.write(raw)
        except OSError:
            pass

    def do_GET(self):
        self.answer(
            {
                "models": [
                    {"name": "fixture:1"},
                    {"name": "fixture:2"},
                    {"name": "gpt-oss:cloud"},
                    {"name": "remote:1", "remote_host": "externo"},
                ]
            }
        )

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.calls.append((self.path, req))
        if self.path == "/api/generate":
            self.answer(
                {
                    "done": True,
                    "model": req["model"],
                    "response": "D-02 y D-03 abiertas. D-01 aprobada.",
                }
            )
            return
        msg = req["messages"][-1]
        txt = msg["content"]
        if "LENTO" in txt:
            self.server.entered.set()
            self.server.release.wait(10)
        resp = "Propuesta de laboratorio"
        if isinstance(req.get("format"), dict):
            resp = json.dumps({"abiertas": self.server.decisions})
        if "images" in msg:
            resp = json.dumps(self.server.coords)
        self.answer(
            {
                "done": True,
                "model": "otro" if "ERROR" in txt else req["model"],
                "message": {"role": "assistant", "content": resp},
                "prompt_eval_count": 21,
                "eval_count": 10,
            }
        )


def mock_server():
    s = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    s.calls = []
    s.entered = threading.Event()
    s.release = threading.Event()
    s.decisions = ["D-03", "D-02"]
    s.coords = {"campo": [152, 200], "guardar": [120, 310]}
    threading.Thread(target=s.serve_forever, args=(0.01,), daemon=True).start()
    return s


class Flujos(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "datos.json"
        self.s = mock_server()
        self.addCleanup(self.s.server_close)
        self.addCleanup(self.s.shutdown)
        self.client = Ollama(self.s.server_port, strict=True)
        self.lab = Lab(self.file, self.client)
        self.lab.update_motor(
            dict(id="ollama", active=True, model="fixture:1",
                 roles=["planeacion", "ejecucion", "despacho"])
        )

    def one(self):
        self.assertTrue(self.lab.tick())
        return self.lab.state()["tasks"][0]

    def test_freefall_real_acentos_y_eventos(self):
        text = 'Ensayo "A" / Mérida • 📦'
        self.lab.submit(task(text, role="visual"))
        t = self.one()
        self.assertEqual(t["proof"]["visual"]["saved"], text)
        self.assertEqual(t["proof"]["visual"]["mode"], "dry-run")
        events = t["proof"]["visual"]["events"]
        self.assertEqual([events[0]["kind"], events[-1]["kind"]], ["click", "click"])
        self.assertEqual(
            "".join(e["text"] for e in events[1:-1] if e["kind"] == "type"), text
        )
        self.assertEqual(self.s.calls, [])
        self.assertEqual(
            t["proof"]["result_sha256"],
            hashlib.sha256(t["result"].encode()).hexdigest(),
        )
        self.assertEqual(
            [e["status"] for e in t["trace"]], ["recibida", "en_curso", "terminada"]
        )

    def test_visual_vision_e_imagen_fija(self):
        self.lab.refresh()
        self.lab.update_motor(
            dict(id="freefall", active=True, model="ollama:fixture:2", roles=["visual"])
        )
        self.lab.submit(task())
        t = self.one()
        self.assertEqual(t["status"], "terminada")
        sent = self.s.calls[0][1]["messages"][0]["images"][0]
        self.assertEqual(
            base64.b64decode(sent), (ROOT / "assets/mesa.jpg").read_bytes()
        )
        self.s.coords["guardar"] = [12, 34]
        self.lab.submit(task())
        self.assertEqual(self.one()["status"], "fallida")
        self.s.coords["campo"] = [-2, 9999]
        self.lab.submit(task())
        self.assertEqual(self.one()["status"], "fallida")
        self.assertEqual(len(self.s.calls), 3)

    def test_faro_visual_folio_unico_con_vision(self):
        self.lab.refresh()
        self.lab.update_motor(
            dict(id="freefall", active=True, model="ollama:fixture:2", roles=["visual"])
        )
        ticket = task(TITLE, role="faro_visual")
        self.lab.submit(ticket)
        r = self.one()
        self.assertEqual(r["proof"]["visual"]["saved"], "Abiertas · D-02 y D-03")
        self.assertEqual(r["proof"]["confirmed_model"], "fixture:1")
        self.assertEqual(
            [req["model"] for _, req in self.s.calls], ["fixture:1", "fixture:2"]
        )
        self.assertEqual(r["proof"]["source_sha256"], FARO_SHA)
        restarted = Lab(self.file, self.client)
        restarted.submit(ticket)
        self.assertFalse(restarted.tick())
        self.assertEqual(len(self.s.calls), 2)

    def test_faro_visual_omite_respuesta_incorrecta_y_continua(self):
        self.s.decisions = ["D-01", "D-02"]
        self.lab.batch([task(TITLE, role="faro_visual"), task()])
        with patch("flujo.simulate") as visual:
            self.assertTrue(self.lab.tick())
            visual.assert_not_called()
        self.assertEqual(self.lab.state()["tasks"][1]["code"], "FARO_DISCREPANCIA")
        self.assertEqual(self.one()["status"], "terminada")

    def test_faro_visual_espera_si_freefall_apagado(self):
        self.lab.update_motor(
            dict(id="freefall", active=False, model="fake:faro", roles=["visual"])
        )
        self.lab.batch([task(TITLE, role="faro_visual"), task(TITLE, role="faro")])
        self.assertEqual(self.one()["status"], "terminada")
        self.assertIn("Freefall", self.lab.state()["tasks"][1]["reason"])
        self.assertFalse(self.s.calls)

    def test_faro_local(self):
        self.lab.submit(task(TITLE, role="faro"))
        t = self.one()
        self.assertIn("D-02", t["result"])
        self.assertIn("D-03", t["result"])
        self.assertIn("D-01", t["result"])
        self.assertEqual(t["proof"]["source_sha256"], FARO_SHA)
        self.assertEqual(self.s.calls, [])

    def test_n04_reconcilia_si_cae_tras_resultado(self):
        t = task(TITLE, role="faro_ia")
        self.lab.submit(t)
        with patch.object(
            self.lab, "flush_pending", side_effect=[False, OSError("espacio")]
        ):
            with self.assertRaises(OSError):
                self.lab.tick()
        new = Lab(self.file, self.client)
        row = new.state()["tasks"][0]
        self.assertEqual(row["status"], "terminada")
        self.assertEqual(row["proof"]["n01_recibo"]["modelo_usado"], "fixture:1")
        new.submit(t)
        self.assertFalse(new.tick())
        self.assertEqual(len(self.s.calls), 1)

    def test_prioridad_lote_error_y_continuidad(self):
        jobs = [
            task("Visual: Hecho", priority="baja"),
            task("ERROR", priority="alta"),
            task("Planear"),
        ]
        self.lab.batch(jobs)
        self.lab.batch(jobs)
        for _ in jobs:
            self.lab.tick()
        self.assertFalse(self.lab.tick())
        self.assertEqual(
            [t["status"] for t in self.lab.db["tasks"]],
            ["terminada", "fallida", "terminada"],
        )
        self.assertIn("ERROR", self.s.calls[0][1]["messages"][1]["content"])
        self.assertEqual(len(self.s.calls), 2)

    def test_sin_duplicados_bajo_concurrencia(self):
        t = task("Escribir")
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(self.lab.submit, [t] * 16))
            list(pool.map(lambda _: self.lab.tick(), range(8)))
        self.assertEqual(len(self.s.calls), 1)
        self.assertEqual(len(self.lab.db["tasks"]), 1)

    def test_lote_todo_o_nada(self):
        t = task()
        with self.assertRaises(Conflict):
            self.lab.batch([t, {**t, "priority": "alta"}])
        with self.assertRaises(ValueError):
            self.lab.batch([t, task("  ")])
        with self.assertRaises(ValueError):
            self.lab.batch([task() for _ in range(101)])
        self.assertEqual([], self.lab.state()["tasks"])

    def test_no_reenvio_al_recuperar_tras_pausa(self):
        t = task()
        self.lab.control({"paused": True})
        self.lab.submit(t)
        old = Lab(self.file, self.client)
        self.assertFalse(old.tick())
        old.control({"paused": False})
        old.control({"cancel": t["id"]})
        self.assertFalse(old.tick())
        self.assertEqual(old.db["tasks"][0]["status"], "cancelada")

    def test_recepcion_no_ejecuta_ni_visual(self):
        lab = Lab(self.file, ReceptionOnly())
        lab.submit(task())
        self.assertFalse(lab.tick())
        self.assertEqual(lab.state()["queue"], [])

    def test_fuentes_minimas_version_y_proyecto(self):
        n = node("A", kind="evidencia")
        other = node("Otra", project="Ajeno")
        decision = node("B", links=[{"id": n["id"], "rel": "depende_de"}])
        for x in (n, other, decision):
            self.lab.node(x)
        with self.assertRaises(ValueError):
            self.lab.submit(task("Texto", nodes=[other["id"]]))
        self.lab.submit(task("Escribir"))
        t = self.one()
        self.assertEqual(len(t["manifest"]["nodes"]), 2)
        self.assertEqual(t["proof"]["usage"]["prompt_eval_count"], 21)
        self.assertNotIn("Ajeno", str(self.s.calls))
        self.lab.node({**decision, "version": 2, "summary": "otro"})
        self.assertTrue(all(x["version"] == 1 for x in t["manifest"]["nodes"]))
        self.assertEqual(len(self.lab.db["nodes"]), 4)
        with self.assertRaises(ValueError):
            self.lab.node(
                {
                    **n,
                    "version": 2,
                    "links": [{"rel": "depende_de", "id": decision["id"]}],
                }
            )

    def test_contradiccion_sustitucion_y_falta_cuota(self):
        x = node("A")
        y = node("B", links=[dict(id=x["id"], rel="contradice")])
        self.lab.node(x)
        self.lab.node(y)
        self.lab.batch(
            [task("Texto", priority="alta"), task("Visual: Libre", priority="baja")]
        )
        self.assertEqual(self.one()["status"], "terminada")
        self.assertIn("contradictorias", self.lab.state()["tasks"][1]["reason"])
        self.lab.node(
            {**y, "version": 2, "links": [dict(id=x["id"], rel="sustituye_a")]}
        )
        self.lab.config(dict(project="Faro", budget=99999999, context_bytes=1))
        self.assertFalse(self.lab.tick())
        self.lab.config(dict(project="Faro", budget=99999999, context_bytes=4000))
        self.assertTrue(self.lab.tick())
        self.assertEqual(self.lab.db["tasks"][0]["proof"]["cost_minor"], 0)
        self.assertEqual(len(select(self.lab.db, self.lab.db["tasks"][0])), 1)

    def test_jsonl_portable(self):
        x = node()
        self.lab.node(x)
        self.lab.node({**x, "version": 2, "active": False})
        data = export_nodes(self.lab.db, "Faro").decode()
        new = Lab(self.file.with_name("other.json"), self.client)
        for _ in range(2):
            new.import_nodes(dict(jsonl=data))
        self.assertEqual(new.db["nodes"], self.lab.db["nodes"])
        with self.assertRaises(ValueError):
            new.import_nodes(dict(jsonl=data.replace("Borrador", "Otro")))

    def test_migracion_con_respaldo(self):
        legacy = {
            "motors": [],
            "tasks": [
                dict(
                    task("Verificar"),
                    role="auditoria",
                    status="pendiente",
                    assignment=None,
                )
            ],
        }
        self.file.write_text(json.dumps(legacy))
        lab = Lab(self.file, self.client)
        self.assertEqual(lab.db["tasks"][0]["role"], "ejecucion")
        self.assertEqual(
            json.loads(next(self.file.parent.glob("*.bak")).read_bytes()), legacy
        )

    def test_credenciales_y_costo(self):
        for t in [
            task("token=valor-falso"),
            task(cost=1),
            task(role="auditoria"),
            task(target="nube"),
        ]:
            with self.assertRaises(ValueError):
                self.lab.submit(t)
        self.assertFalse(self.lab.tick())
        self.assertEqual(self.lab.models, ["fixture:1", "fixture:2"])

    def test_tres_fallos_no_bloquean_freefall(self):
        self.lab.batch([task("ERROR") for _ in range(4)] + [task()])
        for _ in range(4):
            self.lab.tick()
        self.assertFalse(self.lab.tick())
        self.assertEqual(self.lab.db["tasks"][3]["status"], "pendiente")
        self.assertEqual(self.lab.db["tasks"][4]["status"], "terminada")

    def test_privado_con_clave_y_origen(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
        origin = "https://mesa.invalid"
        secret = secrets.token_hex(24)
        server.RequestHandlerClass = handler(
            self.lab, server.server_port, origin, secret
        )
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        headers = {
            "Host": "mesa.invalid",
            "X-Nucleo": "1",
            "Content-Type": "application/json",
            "Origin": origin,
        }

        def send():
            with urlopen(
                Request(
                    f"http://127.0.0.1:{server.server_port}/api/tasks",
                    data=json.dumps(task()).encode(),
                    headers=headers,
                )
            ) as r:
                return r.status

        with self.assertRaises(HTTPError) as e:
            send()
        self.assertEqual(401, e.exception.code)
        headers["Authorization"] = (
            "Basic " + base64.b64encode(("alan:" + secret).encode()).decode()
        )
        self.assertEqual(send(), 200)
        headers["Origin"] = "https://otro.invalid"
        with self.assertRaises(HTTPError) as e:
            send()
        self.assertEqual(403, e.exception.code)


class MCP(unittest.TestCase):
    def setUp(self):
        import uvicorn

        from mcp.server.fastmcp import FastMCP

        self.calls = []
        self.mode = "completed"
        self.seen = []

        async def freefall_run_task(
            text: str, mode: str, provider: str, decider: str
        ) -> dict:
            self.calls.append((text, mode, provider, decider))
            return dict(
                title=text, task_id=19, state="active", notes=[], origin="model"
            )

        async def freefall_task_status(id: int) -> dict:
            self.seen.append(id)
            return dict(
                title=self.calls[-1][0],
                task_id=19 if self.mode != "wrong" else 21,
                state="done" if len(self.seen) > 1 else "active",
                notes=["Plan ficticio"],
                origin="model",
                outcome=self.mode if len(self.seen) > 1 else None,
            )

        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        self.addCleanup(sock.close)
        self.port = sock.getsockname()[1]
        secret = secrets.token_urlsafe(32)
        self.env = patch.dict(os.environ, FREEFALL_MCP_TOKEN=secret)
        self.env.start()
        self.addCleanup(self.env.stop)

        fake = FastMCP("Freefall", host="127.0.0.1", port=self.port)
        fake.tool()(freefall_run_task)
        fake.tool()(freefall_task_status)
        app = fake.streamable_http_app()

        async def limited(scope, receive, send):
            if scope["type"] == "http":
                assert (b"authorization", b"Bearer " + secret.encode()) in scope[
                    "headers"
                ]
            await app(scope, receive, send)

        self.service = uvicorn.Server(
            uvicorn.Config(limited, log_level="error", ws="none")
        )
        self.thread = threading.Thread(
            target=self.service.run, kwargs={"sockets": [sock]}, daemon=True
        )
        self.thread.start()
        self.addCleanup(self.end)
        for _ in range(200):
            if self.service.started:
                break
            time.sleep(0.01)
        self.assertTrue(self.service.started)

    def end(self):
        self.service.should_exit = True
        self.thread.join(5)

    def test_cliente_mcp_y_casos_sin_confirmacion(self):
        with tempfile.TemporaryDirectory() as d:
            s = mock_server()
            self.addCleanup(s.server_close)
            self.addCleanup(s.shutdown)
            lab = Lab(
                Path(d) / "mcp.json",
                Ollama(s.server_port, strict=True),
                mcp_port=self.port,
            )
            lab.refresh()
            lab.update_motor(
                dict(
                    id="enlace",
                    model="ollama:fixture:1",
                    active=True,
                    roles=["plan_visual"],
                )
            )
            for i, mode in enumerate(["completed", "wrong", "needs_input", "stopped"]):
                self.mode = mode
                self.seen.clear()
                sample = task("Plan de prueba " + str(i), role="plan_visual")
                lab.submit(sample)
                lab.submit(sample)
                self.assertTrue(lab.tick())
                result = next(t for t in lab.state()["tasks"] if t["id"] == sample["id"])
                self.assertEqual(
                    result["status"], "terminada" if i == 0 else "fallida", str(result)
                )
                if not i:
                    self.assertEqual(result["proof"]["mcp"]["task_id"], 19)
                    self.assertEqual(self.seen, [19, 19])
                else:
                    self.assertEqual(
                        result["code"],
                        ["", "MCP_FOLIO_DISTINTO", "MCP_INCOMPLETO", "MCP_DETENIDO"][i],
                    )
                self.assertEqual(
                    self.calls[-1],
                    (sample["text"], "dry-run", "ollama:fixture:1", "local"),
                )
                self.assertFalse(lab.tick())
            self.assertEqual(len(self.calls), 4)
            self.assertNotIn(os.environ["FREEFALL_MCP_TOKEN"], str(lab.state()))

"""Sesiones de proyectos. El motor de IA de prueba responde solo por localhost."""

import json
import tempfile
import threading
import unittest
import uuid
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from inventario_pc import Control, handler
from movil.enlace_pc import Phone
from movil.mesa import SEED, DEMO
from nucleo import Ollama
from test_integracion import Fake


class Modelo(Fake):
    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.calls.append(req)
        self.answer(
            {
                "done": True,
                "model": req["model"],
                "message": {"role": "assistant", "content": self.server.response},
            }
        )


def modelo():
    ai = ThreadingHTTPServer(("127.0.0.1", 0), Modelo)
    ai.calls = []
    ai.response = json.dumps(
        dict(
            steps=["Clasificar etiquetas por pasillo", "Probar el dictado en la zona C"]
        )
    )
    threading.Thread(target=ai.serve_forever, args=(0.02,), daemon=True).start()
    return ai


def start_api(controller):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler(controller, True))
    threading.Thread(target=srv.serve_forever, args=(0.02,), daemon=True).start()
    return srv


class Servidor(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.control = Control(tmp.name, "100.67.1.2")
        self.addCleanup(self.control.mesa.close)
        self.ai = modelo()
        self.control.link.ideas.model = Ollama(self.ai.server_port, strict=True)
        self.srv = start_api(self.control)
        for server in self.ai, self.srv:
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
        self.enterContext(patch("movil.enlace_pc.PORT", self.srv.server_port))
        self.enterContext(
            patch("movil.enlace_pc.private", side_effect=lambda ip: ip == "127.0.0.1")
        )
        self.tel = Phone()

    def pair(self, workspace=True):
        code = self.control.local(dict(op="pairStart", p=SEED, workspace=workspace))[
            "code"
        ]
        return self.tel.call(dict(op="pair", ip="127.0.0.1", code=code))

    def test_una_sesion_para_dos_proyectos(self):
        self.assertTrue(self.pair()["workspace"])
        pid = str(uuid.uuid4())
        self.tel.call(
            dict(
                op="create",
                p=pid,
                title="Cierre",
                kind="analisis",
                idea="Revisar diferencias",
                starts="",
                ends="",
                steps=["Reunir conteos"],
            )
        )
        self.tel.call(dict(op="step", p=pid, at=0, done=True))
        self.assertTrue(
            self.control.local(dict(op="state", p=pid))["project"]["steps"][0]["done"]
        )
        self.assertIn(
            pid, [x["id"] for x in self.tel.call(dict(op="state", p=SEED))["projects"]]
        )
        self.assertEqual(self.tel.call(dict(op="state", p=DEMO))["qty"], 0)
        self.control.local(dict(op="pairStop"))
        with self.assertRaises(ValueError):
            self.tel.call(dict(op="state", p=pid))

    def test_el_permiso_acotado_no_abre_proyectos_ni_ia(self):
        self.assertFalse(self.pair(False)["workspace"])
        for op in (
            "create",
            "plan",
            "step",
            "suggest",
            "pairStart",
            "open",
            "catalog",
            "lab",
        ):
            with self.assertRaises(ValueError):
                self.tel.call(dict(op=op, p=SEED, workspace=True))
        self.assertEqual(self.ai.calls, [])

    def test_limites_modo_proyectos(self):
        self.pair()
        for op in (
            "open",
            "pairStart",
            "pairStop",
            "pairInfo",
            "lab",
            "catalog",
            "motors",
        ):
            with self.assertRaises(ValueError):
                self.tel.call(dict(op=op, p=SEED))

    def test_modelo_y_propuesta_editable(self):
        self.pair()
        query = dict(op="suggest", p=SEED, change="Ajusta el plan al pasillo C")
        self.assertEqual(self.tel.call(query)["models"], ["fixture:1", "fixture:2"])
        with self.assertRaises(ValueError):
            self.tel.call(dict(query, model="gpt-oss:cloud"))
        before = self.control.local(dict(op="state", p=SEED))["project"]
        plan = self.tel.call(dict(query, model="fixture:2"))
        self.assertEqual(plan["model"], "fixture:2")
        prompt = json.loads(self.ai.calls[0]["messages"][1]["content"])
        self.assertEqual(
            set(prompt), {"title", "idea", "kind", "starts", "ends", "steps", "ajuste"}
        )
        self.assertEqual(len(plan["steps"]), 2)
        self.assertEqual(
            self.control.local(dict(op="state", p=SEED))["project"], before
        )
        self.tel.call(dict(op="plan", p=SEED, steps=plan["steps"][:1]))
        self.assertEqual(
            self.control.local(dict(op="state", p=SEED))["project"]["steps"][-1][
                "text"
            ],
            plan["steps"][0],
        )

    def test_respuesta_invalida_no_modifica_el_proyecto(self):
        self.pair()
        before = self.control.local(dict(op="state", p=SEED))["project"]
        for value in ("respuesta libre", '{"steps":[]}', '{"steps":[{"op":"delete"}]}'):
            self.ai.response = value
            with self.assertRaises(ValueError):
                self.tel.call(dict(op="suggest", p=SEED, model="fixture:1"))
        self.assertEqual(
            before, self.control.local(dict(op="state", p=SEED))["project"]
        )

    def test_servidor_sin_modelo_mantiene_inventario(self):
        self.pair()
        with patch.object(self.control.link.ideas.model, "models", return_value=[]):
            with self.assertRaisesRegex(ValueError, "Ollama"):
                self.tel.call(dict(op="suggest", p=SEED))
        r = self.tel.call(dict(op="read", p=DEMO, texts=["0007 12"]))
        state = self.tel.call(
            dict(r, op="save", p=DEMO, id=str(uuid.uuid4()), action="Conteo")
        )
        self.assertEqual(state["qty"], 12)
        self.assertTrue(self.control.mesa.excel_path(DEMO).is_file())


if __name__ == "__main__":
    unittest.main()

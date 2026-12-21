"""Puente de mensajes de la aplicación. No abre puertos en Android."""

import json
import threading
from pathlib import Path

from .enlace_pc import Phone
from .mesa import Mesa

_api = None


class Api:
    def __init__(self, home, assets):
        self.home = Path(home)
        self.assets = Path(assets)
        self.lab = None
        self.desk = Mesa(self.home / "inventarios", self.assets / "movil")
        self.phone = Phone()
        self.lock = threading.RLock()

    def original(self, req):
        import flujo
        import memoria
        import visual
        from nucleo import Lab

        class Local:
            def models(self):
                return []

        if not self.lab:
            flujo.ROOT = visual.ROOT = self.assets
            self.lab = Lab(self.home / "nucleo.json", Local())
            self.lab.start()
        path = req["path"]
        data = req.get("data")
        if path.startswith("context/"):
            from urllib.parse import unquote

            return {
                "text": memoria.export_nodes(self.lab.db, unquote(path[8:])).decode()
            }
        if path != "state":
            actions = {
                "projects": self.lab.config,
                "nodes": self.lab.node,
                "import": self.lab.import_nodes,
                "tasks": self.lab.submit,
                "batch": lambda b: self.lab.batch(b["tasks"]),
                "control": self.lab.control,
                "motors": self.lab.update_motor,
            }
            actions[path](data)
        return self.lab.state()

    def call(self, b):
        with self.lock:
            if b.get("op") == "lab":
                return self.original(b)
            if b.get("op") == "linkInfo":
                return {
                    "peer": self.phone.peer,
                    "p": self.phone.p,
                    "workspace": self.phone.workspace,
                }
            if b.get("op") in ("pair", "bye", "remember", "resumeSaved", "forgetSaved"):
                return self.phone.call(b)
            if b.get("remote"):
                return self.phone.call(b)
            return self.desk.call(b)


def start(home, assets):
    global _api
    if _api is None:
        _api = Api(home, assets)
    return True


def dispatch(raw):
    try:
        r = {"value": _api.call(json.loads(raw))}
    except ValueError as exc:
        r = {"error": str(exc)}
    except Exception as exc:
        r = {"error": "No se confirmó el cambio. " + type(exc).__name__}
    return json.dumps(r, ensure_ascii=False)

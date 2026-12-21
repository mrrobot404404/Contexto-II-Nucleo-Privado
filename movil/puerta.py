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
        self.link_lock = threading.RLock()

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
        op = b.get("op")
        if op == "linkInfo":
            with self.link_lock:
                return {
                    "peer": self.phone.peer,
                    "p": self.phone.p,
                    "workspace": self.phone.workspace,
                    "instanceId": self.phone.instance_id if self.phone.peer else self.desk.instance_id,
                }
        if op == "workspaceStatus":
            with self.link_lock:
                # This route never accepts a new address, project, token, or command from the WebView.
                return self.phone.call({"op": "workspaceStatus"})
        if b.get("remote") or op in ("pair", "bye", "remember", "resumeSaved", "forgetSaved"):
            with self.link_lock:
                return self.phone.call(b)
        with self.lock:
            if op == "lab":
                return self.original(b)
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

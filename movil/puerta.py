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

    def call(self, b):
        if not isinstance(b,dict): raise ValueError("Solicitud no válida.")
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
                raise ValueError("El laboratorio de escritorio no está en el móvil.")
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

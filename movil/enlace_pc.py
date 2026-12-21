"""Sesión privada limitada a un inventario o a proyectos cuando se elige en el servidor. El transporte privado lo aporta Tailscale."""

import hmac
import hashlib
import sqlite3
import ipaddress
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
from contextlib import closing
from pathlib import Path
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

PORT = 18917
WORKSPACE_STATUSES = frozenset(("ready", "no-models", "offline", "not-configured"))
MODEL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}")


def workspace_view(snapshot, origin="pc"):
    """Only stable names and availability, never settings, endpoints, or secrets."""
    if not isinstance(snapshot, dict):
        snapshot = {}
    raw = snapshot.get("models")
    safe = {}
    if isinstance(raw, (list, tuple)):
        for entry in raw[:120]:
            if not isinstance(entry, dict):
                continue
            name = entry.get("name")
            available = entry.get("available")
            if (
                not isinstance(name, str)
                or not MODEL_NAME.fullmatch(name)
                or "://" in name
                or type(available) is not bool
            ):
                continue
            if name not in safe and len(safe) == 24:
                break
            safe[name] = safe.get(name, False) or available
    status = snapshot.get("status")
    if not isinstance(status, str) or status not in WORKSPACE_STATUSES:
        status = "ready" if any(safe.values()) else "no-models"
    if status == "ready" and not any(safe.values()):
        status = "no-models"
    return {
        "origin": origin,
        "status": status,
        "models": [{"name": name, "available": available} for name, available in safe.items()],
    }


def private(ip):
    try:
        return ipaddress.ip_address(ip) in ipaddress.ip_network("100.64.0.0/10")
    except ValueError:
        return False


def interface():
    exe = shutil.which("tailscale") or str(
        Path(os.getenv("ProgramFiles", "C:/Program Files")) / "Tailscale/tailscale.exe"
    )
    try:
        value = (
            subprocess.check_output(
                [exe, "ip", "-4"], stderr=subprocess.DEVNULL, timeout=4, text=True
            )
            .strip()
            .splitlines()[0]
        )
        return value if private(value) else ""
    except (OSError, IndexError, subprocess.SubprocessError):
        return ""


class Link:
    def __init__(self, desk, ip, port=PORT):
        from .ideas import Ideas

        self.ideas = Ideas(desk)
        self.workspace_status = None
        self.desk = desk
        self.ip = ip
        self.port = port
        self.lock = threading.RLock()
        self._trusted_ready = False
        self._count_until = 0
        self._count_value = 0
        self.clear()

    def clear(self):
        with self.lock:
            self.project = ""
            self.workspace = False
            self.viewing = ""
            self.code = ""
            self.secret = ""
            self.expires = 0
            self.failures = 0
            self.client = ""
            self.preview = None
            self.preview_until = 0
            self.active_device = ""

    def grants(self):
        db = sqlite3.connect(self.desk.root / "equipos-vinculados.sqlite3", timeout=3)
        if not self._trusted_ready:
            try:
                with self.lock, db:
                    db.execute("create table if not exists trusted(digest text primary key, peer text not null, project text not null, expires integer not null)")
                    self._trusted_ready = True
            except BaseException:
                db.close()
                raise
        return db

    def remembered_count(self):
        # The count is display-only. Authentication always reads SQLite.
        with self.lock:
            tick = time.monotonic()
            if tick >= self._count_until:
                with closing(self.grants()) as db:
                    self._count_value = db.execute(
                        "select count(*) from trusted where expires>?", (int(time.time()),)
                    ).fetchone()[0]
                self._count_until = tick + 2
            return self._count_value

    def revoke_all(self):
        with self.lock, closing(self.grants()) as db:
            with db:
                db.execute("delete from trusted")
            self._count_until = 0
            self.clear()
            return self.info()

    def remember(self, sender):
        if self.workspace: raise ValueError("Recuerda solo un inventario, no todo el espacio de trabajo.")
        device=secrets.token_urlsafe(32)
        digest=hashlib.sha256(device.encode()).hexdigest()
        with closing(self.grants()) as db:
            with db:
                db.execute("delete from trusted where expires<=?",(int(time.time()),))
                if self.active_device:
                    db.execute("delete from trusted where digest=?",(self.active_device,))
                if db.execute("select count(*) from trusted").fetchone()[0]>=16:
                    raise ValueError("Hay demasiados equipos recordados. Revísalos en la PC.")
                db.execute("insert into trusted values(?,?,?,?)",(digest,sender,self.project,int(time.time())+90*86400))
        self._count_until = 0
        self.active_device=digest
        return {"device":device,"p":self.project,"instanceId":self.desk.instance_id}

    def saved(self, body, sender, forget=False):
        device=body.get("device")
        if not isinstance(device,str) or len(device)!=43 or not device.isascii():
            raise ValueError("El equipo no está autorizado. Vincúlalo con un código.")
        digest=hashlib.sha256(device.encode()).hexdigest()
        with closing(self.grants()) as db:
            row=db.execute("select project from trusted where digest=? and peer=? and expires>?",(digest,sender,int(time.time()))).fetchone()
            if not row:
                raise ValueError("El permiso se revocó, venció o cambió la dirección. Vincula de nuevo.")
            p=row[0]
            if forget:
                with db: db.execute("delete from trusted where digest=?",(digest,))
                self._count_until = 0
                if self.active_device==digest: self.clear()
                return {"forgotten":True}
        if self.secret and self.active_device!=digest:
            raise ValueError("Ya hay una sesión en uso. Desconéctala antes de elegir otra.")
        with self.desk.lock:
            project=self.desk.project(p)
        if not project or project["kind"]!="inventario":
            raise ValueError("El inventario autorizado ya no está disponible.")
        self.clear()
        self.project=p
        self.client=sender
        self.secret=secrets.token_urlsafe(36)
        self.active_device=digest
        self.expires=time.monotonic()+8*3600
        return dict(p=p,token=self.secret,workspace=False,instanceId=self.desk.instance_id)

    def watching(self, project):
        with self.lock:
            if (
                self.info()["p"]
                and self.viewing == project
                and self.secret
                and time.monotonic() < self.preview_until
            ):
                return self.preview
            return None

    def info(self):
        with self.lock:
            if time.monotonic() >= self.expires:
                self.clear()
            return dict(
                ip=(f"{self.ip}:{self.port}" if self.ip and self.port!=PORT else self.ip),
                p=self.project,
                code=self.code,
                active=bool(self.secret),
                remembered=self.remembered_count(),
                instanceId=self.desk.instance_id,
                workspace=self.workspace,
                expires=max(0, int(self.expires - time.monotonic())),
            )

    def start(self, p, workspace=False):
        with self.lock:
            if not self.ip:
                raise ValueError("Falta Tailscale en este equipo.")
            if self.desk.call(dict(op="state", p=p))["project"]["kind"] != "inventario":
                raise ValueError("Elige un inventario.")
            self.clear()
            self.project = p
            self.workspace = workspace is True
            self.code = f"{secrets.randbelow(100000000):08d}"
            self.expires = time.monotonic() + 300
            return self.info()

    def remote(self, b, sender, token):
        result = self._request(b, sender, token)
        if b.get("op") == "suggest":
            proposal = self.ideas.propose(b)
            self._request(b, sender, token)
            return proposal
        if b.get("op") == "workspaceStatus":
            provider = self.workspace_status
            if provider is None:
                snapshot = {"status": "not-configured"}
            else:
                try:
                    snapshot = provider()
                except Exception:
                    snapshot = {"status": "offline"}
            # The status callback may take time; do not disclose results after revocation, expiry, or reassignment.
            self._request(b, sender, token)
            return workspace_view(snapshot)
        return result

    def _request(self, b, sender, token):
        with self.lock:
            if not private(sender):
                raise ValueError("Conexión no autorizada.")
            expected = b.get("instanceId")
            if "instanceId" in b and (not isinstance(expected, str) or expected != self.desk.instance_id):
                raise ValueError("La instancia del inventario cambió. Vincula nuevamente y revisa los registros pendientes.")
            info=self.info()
            op=b.get("op")
            if op in ("resumeSaved","forgetSaved"):
                return self.saved(b,sender,forget=op=="forgetSaved")
            if not info["p"]:
                raise ValueError("Sesión cerrada en la PC.")
            if op == "pair":
                if not self.code:
                    raise ValueError("Pide un código nuevo en la PC.")
                if not hmac.compare_digest(
                    self.code.encode(), str(b.get("code", "")).encode()
                ):
                    self.failures += 1
                    if self.failures >= 5:
                        self.clear()
                    raise ValueError("Código no válido.")
                self.secret = secrets.token_urlsafe(36)
                self.code = ""
                self.expires = time.monotonic() + 8 * 3600
                self.client = sender
                return dict(p=self.project, token=self.secret, workspace=self.workspace, instanceId=self.desk.instance_id)
            if (
                not self.secret
                or not hmac.compare_digest(str(token).encode(), self.secret.encode())
                or sender != self.client
            ):
                raise ValueError("Vuelve a vincular el teléfono.")
            if op == "remember":
                return self.remember(sender)
            if op == "bye":
                self.clear()
                return {"closed": True}
            op = b.get("op")
            if op == "workspaceStatus":
                if (
                    not self.workspace
                    or expected != self.desk.instance_id
                    or b.get("p") != self.project
                    or not set(b).issubset(("op", "p", "instanceId"))
                ):
                    raise ValueError("Solo la sesión de Proyectos de esta PC puede consultar sus modelos.")
                return {}
            permitted = ("conversar","state", "read", "save", "undo", "find", "book")
            if self.workspace:
                permitted += ("create", "step", "plan", "dates", "suggest", "centro","orientar","altaCentro","ficha","evidenciaERP","notaCentro","pasoCentro","contexto")
            if (
                (not self.workspace and b.get("p") != self.project)
                or not b.get("p")
                or op not in permitted
            ):
                raise ValueError("Esta conexión solo admite el conteo compartido.")
            if op == "suggest":
                return {}
            if b["op"] in ("read","conversar"):
                self.preview = None
            data = self.desk.call(b)
            if b["op"] in ("read","conversar") and "code" in data:
                self.viewing = b["p"]
                self.preview = {
                    k: data[k]
                    for k in ("code", "description", "zone", "prior", "quantity")
                }
                self.preview_until = time.monotonic() + 60
            if b["op"] in ("save", "undo"):
                self.preview = None
            if "projects" in data and not self.workspace:
                data["projects"] = [
                    x for x in data["projects"] if x["id"] == self.project
                ]
            return data


class Direct(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Phone:
    def __init__(self):
        self.peer = ""
        self.workspace = False
        self.p = ""
        self.token = ""
        self.instance_id = None

    def request(self, ip, b):
        host, colon, tail = ip.partition(":")
        if not private(host) or (colon and (not tail.isascii() or not tail.isdigit() or len(tail)>5 or not 1<=int(tail)<=65535)):
            raise ValueError("Usa la dirección privada de Tailscale que muestra la PC.")
        port = int(tail) if colon else PORT
        url = f"http://{host}:{port}/conteo"
        req = Request(
            url,
            json.dumps(b, ensure_ascii=False).encode(),
            headers={
                "Content-Type": "application/json",
                "X-Mesa": "1",
                "Authorization": "Bearer " + (self.token if b["op"] != "pair" else ""),
            },
        )
        try:
            with build_opener(ProxyHandler({}), Direct()).open(
                req, timeout=98 if b["op"] == "suggest" else 10
            ) as r:
                out = json.loads(r.read(16000000))
        except (OSError, ValueError) as exc:
            raise ValueError("Sin conexión con la PC. Revisa Tailscale.") from exc
        if out.get("error"):
            raise ValueError(out["error"])
        return out

    def call(self, b):
        if b["op"] == "workspaceStatus":
            if not self.peer:
                return {"origin": "phone", "status": "local-only", "models": []}
            if not self.workspace:
                return {"origin": "phone", "status": "count-only", "models": []}
            if not self.instance_id:
                return {"origin": "pc", "status": "not-configured", "models": []}
            snapshot = self.request(self.peer, {
                "op": "workspaceStatus", "p": self.p, "instanceId": self.instance_id,
            })
            return workspace_view(snapshot)
        if b["op"] in ("pair","resumeSaved"):
            if self.peer:
                raise ValueError("Desconecta la PC anterior.")
            ip = b["ip"].strip()
            cmd={"op":"pair","code":b["code"].strip()} if b["op"]=="pair" else {"op":"resumeSaved","device":b["device"]}
            if "instanceId" in b:
                cmd["instanceId"] = b["instanceId"]
            r = self.request(ip, cmd)
            self.peer, self.p, self.token = ip, r["p"], r["token"]
            self.workspace = r.get("workspace") is True
            self.instance_id = r.get("instanceId")
            return dict(p=self.p, peer=self.peer, workspace=self.workspace, instanceId=self.instance_id)
        if b["op"] == "forgetSaved":
            ip=b["ip"].strip()
            cmd = {"op":"forgetSaved","device":b["device"]}
            if "instanceId" in b:
                cmd["instanceId"] = b["instanceId"]
            r=self.request(ip,cmd)
            if self.peer==ip: self.__init__()
            return r
        if b["op"] == "remember":
            if not self.peer: raise ValueError("Vincula la PC antes de recordarla.")
            r=self.request(self.peer,{"op":"remember"})
            return {**r,"peer":self.peer}
        if b["op"] == "bye":
            try:
                if self.peer:
                    self.request(self.peer, {"op": "bye"})
            finally:
                self.__init__()
            return {"closed": True}
        if not self.peer or (not self.workspace and b["p"] != self.p):
            raise ValueError("Sin sesión. Conecta nuevamente con la PC.")
        return self.request(self.peer, b)

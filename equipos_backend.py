
from pathlib import Path
def read(n):return Path(n).read_text(encoding='utf8')
def write(n,s):Path(n).write_text(s,encoding='utf8')
def rep(s,a,b):
 assert s.count(a)==1,(a,s.count(a))
 return s.replace(a,b)
n='movil/enlace_pc.py';s=read(n)
s=rep(s,'import hmac','import hmac\nimport hashlib\nimport sqlite3')
s=rep(s,'            self.preview_until = 0','            self.preview_until = 0\n            self.active_device = ""')
s=rep(s,'                active=bool(self.secret),','                active=bool(self.secret),\n                remembered=self.remembered_count(),')
a=s.index('    def watching(')
s=s[:a]+'''    def grants(self):
        db=sqlite3.connect(self.desk.root / "equipos-vinculados.sqlite3",timeout=3)
        db.execute("create table if not exists trusted(digest text primary key, peer text not null, project text not null, expires integer not null)")
        return db

    def remembered_count(self):
        from contextlib import closing
        with closing(self.grants()) as db:
            return db.execute("select count(*) from trusted where expires>?",(int(time.time()),)).fetchone()[0]

    def revoke_all(self):
        from contextlib import closing
        with self.lock, closing(self.grants()) as db:
            with db:
                db.execute("delete from trusted")
            self.clear()
            return self.info()

    def remember(self, sender):
        from contextlib import closing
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
        self.active_device=digest
        return {"device":device,"p":self.project}

    def saved(self, body, sender, forget=False):
        from contextlib import closing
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
        return dict(p=p,token=self.secret,workspace=False)

'''+s[a:]
s=rep(s,'''            if not private(sender) or not self.info()["p"]:
                raise ValueError("Sesión cerrada en la PC.")
            if b.get("op") == "pair":''','''            if not private(sender):
                raise ValueError("Conexión no autorizada.")
            info=self.info()
            op=b.get("op")
            if op in ("resumeSaved","forgetSaved"):
                return self.saved(b,sender,forget=op=="forgetSaved")
            if not info["p"]:
                raise ValueError("Sesión cerrada en la PC.")
            if op == "pair":''')
s=rep(s,'''            if b.get("op") == "bye":
                self.clear()
                return {"closed": True}''','''            if op == "remember":
                return self.remember(sender)
            if op == "bye":
                self.clear()
                return {"closed": True}''')
s=rep(s,'''        if b["op"] == "pair":
            if self.peer:
                raise ValueError("Desvincula la PC anterior.")
            ip = b["ip"].strip()
            r = self.request(ip, {"op": "pair", "code": b["code"].strip()})''','''        if b["op"] in ("pair","resumeSaved"):
            if self.peer:
                raise ValueError("Desconecta la PC anterior.")
            ip = b["ip"].strip()
            cmd={"op":"pair","code":b["code"].strip()} if b["op"]=="pair" else {"op":"resumeSaved","device":b["device"]}
            r = self.request(ip, cmd)''')
s=rep(s,'''        if b["op"] == "bye":
            try:''','''        if b["op"] == "forgetSaved":
            ip=b["ip"].strip()
            r=self.request(ip,{"op":"forgetSaved","device":b["device"]})
            if self.peer==ip: self.__init__()
            return r
        if b["op"] == "remember":
            if not self.peer: raise ValueError("Vincula la PC antes de recordarla.")
            r=self.request(self.peer,{"op":"remember"})
            return {**r,"peer":self.peer}
        if b["op"] == "bye":
            try:''')
write(n,s)
n='movil/puerta.py';s=read(n);s=rep(s,'if b.get("op") in ("pair", "bye"):','if b.get("op") in ("pair", "bye", "remember", "resumeSaved", "forgetSaved"):');write(n,s)
n='inventario_pc.py';s=read(n);s=rep(s,'        if b["op"] == "pairStop":','        if b["op"] == "revokeRemembered":\n            return self.link.revoke_all()\n        if b["op"] == "pairStop":')
s=rep(s,'choices=[18917,18919]','choices=[18917,18919,18921]')
write(n,s)

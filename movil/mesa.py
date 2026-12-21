"""Proyectos y conteo transaccional. La misma lógica funciona en Android y en PC."""

import base64
import hashlib
import json
import os
import sqlite3
import socket
import tempfile
import threading
import time
import unicodedata
import uuid
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .conteo import (RECONCILIATION_SCHEMA, code_candidates, load_catalog_details,
                     parse, reconciliation_csv, reconciliation_json, xlsx)

MX = timezone(timedelta(hours=-6))
ROOT = Path(__file__).resolve().parent

def search_text(value):
    return "".join(c for c in unicodedata.normalize("NFD", str(value or "").casefold())
                   if unicodedata.category(c) != "Mn")

HIST = "VEMSI · corte 02/11/2026"
SEED = "inventario-2026"
DEMO = "ensayo"
STEPS = [
    "Probar el dictado en Practicar con LAB-001 y doce piezas.",
    "Elegir dónde se guardará el conteo. Para verlo en la computadora, vincularla antes del primer registro.",
    "Actualizar el catálogo de VEMSI en el equipo que llevará el Excel. Revisar la fecha de corte y conservar los ceros iniciales.",
    "Recorrer cada ubicación indicando el código y la cantidad. Al repetir un código en la misma ubicación, sumar o corregir.",
    "Consultar de nuevo las etiquetas dudosas y registrar únicamente los códigos verificados.",
    "Guardar una copia del Excel al terminar cada jornada. Al cierre, comprobar las partidas y las piezas en la hoja Conteo.",
]


def txt(s, n=100, empty=False):
    if (
        not isinstance(s, str)
        or len(s) > n
        or not s.isprintable()
        or (not empty and not s.strip())
    ):
        raise ValueError("Revisa el texto o su longitud.")
    return s.strip()


def uid(value):
    try:
        return str(uuid.UUID(str(value)))
    except (ValueError, TypeError):
        raise ValueError("Folio no válido.") from None


def now():
    return datetime.now(MX).strftime("%Y-%m-%d %H:%M:%S")


def serialize(o):
    return json.dumps(o, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def fp(o):
    return hashlib.sha256(serialize(o).encode()).hexdigest()


def period(a, b):
    if a:
        date.fromisoformat(a)
    if b:
        date.fromisoformat(b)
    if a and b and a > b:
        raise ValueError("La fecha de término es anterior al inicio.")
    return [a, b]


class FolderWriter:
    """The unchanged lock file coordinates process lifetime; never unlink it."""
    def __init__(self, path):
        self.file = path.open("a+b")
        try:
            if os.fstat(self.file.fileno()).st_size == 0:
                self.file.write(b"0")
                self.file.flush()
            self.file.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            self.file.close()
            raise RuntimeError("La carpeta de proyectos ya está abierta en otra instancia.") from exc

    def close(self):
        if not self.file.closed:
            self.file.close()


class Mesa:
    def __init__(self, path, resources=None):
        self.root = Path(path)
        self.src = Path(resources) if resources else ROOT
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self._writer = FolderWriter(self.root / ".mesa.lock")
        self.db = None
        try:
            self._initialize()
        except BaseException:
            if self.db is not None:
                self.db.close()
            self._writer.close()
            raise

    def _initialize(self):
        self.db = sqlite3.connect(
            self.root / "proyectos.sqlite3", check_same_thread=False, timeout=8
        )
        self.db.row_factory = sqlite3.Row
        self.db.create_function('search_text', 1, search_text, deterministic=True)
        self.db.executescript("""
    PRAGMA foreign_keys=ON;
    PRAGMA synchronous=FULL;
    CREATE TABLE IF NOT EXISTS mesa_identity(key TEXT PRIMARY KEY, value TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY,title TEXT NOT NULL,kind TEXT,idea TEXT,starts TEXT,ends TEXT,steps TEXT,catalog TEXT,revision TEXT,created TEXT);
    CREATE TABLE IF NOT EXISTS products(p TEXT REFERENCES projects(id),code TEXT,description TEXT,PRIMARY KEY(p,code));
    CREATE TABLE IF NOT EXISTS theoretical(p TEXT,code TEXT,qty INTEGER NOT NULL,PRIMARY KEY(p,code), FOREIGN KEY(p,code) REFERENCES products(p,code) ON DELETE CASCADE);
    CREATE TABLE IF NOT EXISTS movements(seq INTEGER PRIMARY KEY AUTOINCREMENT,p TEXT REFERENCES projects(id),stamp TEXT,code TEXT,zone TEXT,op TEXT,amount INTEGER,prior INTEGER,total INTEGER,request TEXT UNIQUE,payload TEXT,source TEXT);
    CREATE INDEX IF NOT EXISTS history ON movements(p,seq);
    CREATE TABLE IF NOT EXISTS stock(p TEXT REFERENCES projects(id),code TEXT,zone TEXT,total INTEGER,seq INTEGER,PRIMARY KEY(p,code,zone));
    """)
        self.dirty = set()
        self._excel_next = {}
        self._excel_timer = None
        self._closed = False
        self.catalog_model = ""
        with self.db:
            self.db.execute("insert or ignore into mesa_identity values('instanceId',?)", (str(uuid.uuid4()),))
            scope = socket.gethostname() + "\0" + os.path.normcase(str(self.root.resolve()))
            known = self.db.execute("select value from mesa_identity where key='scope'").fetchone()
            if known is not None and known[0] != scope:
                # A copied database in another folder or host may not accept old replays.
                self.db.execute("update mesa_identity set value=? where key='instanceId'", (str(uuid.uuid4()),))
            self.db.execute("insert or replace into mesa_identity values('scope',?)", (scope,))
            self.instance_id = self.db.execute("select value from mesa_identity where key='instanceId'").fetchone()[0]
            if not self.project(SEED):
                codes = (self.src / "referencia.txt").read_text("utf8").splitlines()
                self.create(
                    SEED,
                    "Inventario · cierre de año",
                    "inventario",
                    "Contar por voz, verificar cada código y reunir el conteo en Excel.",
                    "2026-12-26",
                    "2027-01-02",
                    STEPS,
                    HIST,
                    dict.fromkeys(codes, ""),
                )
            if not self.project(DEMO):
                self.create(
                    DEMO,
                    "Práctica sin afectar el inventario",
                    "inventario",
                    "Prueba el dictado y el archivo Excel en un espacio separado.",
                    "",
                    "",
                    [],
                    "Ejemplo ficticio",
                    {
                        "LAB-001": "Etiqueta de prueba",
                        "LAB-00I": "Termina en letra i",
                        "LAB-002": "Segunda etiqueta",
                        "LAB-003": "Tercera etiqueta",
                        "B0300480002P": "Ejemplo para dictar",
                        "0007": "Código con ceros",
                        "LAB-BAT-65": "Acumulador 12N6.5-BS motoneta",
                        "LAB-BAT-70": "Batería 12N7-BS motoneta",
                        "LAB-BAT-55": "Batería 12N5.5-BS motoneta",
                        "LAB-TER-65": "Terminal para batería 12N6.5",
                        "LAB-CAR-12": "Cargador para acumulador 12N6.5",
                    },
                )
            # Ampliar exclusivamente el ejemplo ficticio al actualizar desde 1.3.
            before = self.db.total_changes
            self.db.executemany("insert or ignore into products(p,code,description) values(?,?,?)", [
                (DEMO,"CH-A-003","Chicote de acelerador FT150"),
                (DEMO,"CH-F-003","Chicote de freno FT150"),
                (DEMO,"CH-F-002","Chicote de freno FT125"),
                (DEMO,"ESP-003","Espejo FT150")])
            if self.db.total_changes != before:
                sample = dict(self.db.execute("select code,description from products where p=?", (DEMO,)))
                self.db.execute("update projects set revision=? where id=?", (fp(sample), DEMO))
        for (p,) in self.db.execute("select distinct p from movements").fetchall():
            self.flush(p)
        self._schedule_excel()

    def close(self):
        with self.lock:
            if self._closed:
                return
            self._closed = True
            if self._excel_timer:
                self._excel_timer.cancel()
                self._excel_timer = None
            try:
                for p in tuple(self.dirty):
                    self.flush(p)
            finally:
                try:
                    self.db.close()
                finally:
                    self._writer.close()

    def project(self, p):
        r = self.db.execute("select * from projects where id=?", (p,)).fetchone()
        if not r:
            return None
        o = dict(r)
        o["steps"] = json.loads(o["steps"])
        return o

    def create(self, p, title, kind, idea, a, b, steps, label="", items=None):
        period(a, b)
        if kind not in ("inventario", "general", "entrega", "analisis"):
            raise ValueError("Tipo de proyecto no admitido.")
        if not isinstance(steps, list) or len(steps) > 60:
            raise ValueError("Máximo 60 pasos.")
        todos = [dict(text=txt(x, 400), done=False) for x in steps]
        data = (
            p,
            txt(title, 100),
            kind,
            txt(idea, 1500, True),
            a,
            b,
            serialize(todos),
            label,
            fp(items or {}),
            now(),
        )
        self.db.execute("insert into projects values(?,?,?,?,?,?,?,?,?,?)", data)
        if items:
            self.db.executemany(
                "insert into products values(?,?,?)",
                [(p, c, d) for c, d in items.items()],
            )

    def excel_path(self, p):
        return self.root / ("Inventario-" + p + ".xlsx")

    def workbook(self, p):
        pr = self.project(p)
        caption = (
            pr["title"]
            + "   ·   "
            + (pr["starts"] or "Sin fecha")
            + " — "
            + (pr["ends"] or "Sin fecha")
            + "   ·   "
            + pr["catalog"]
        )
        counts = self.db.execute(
            """select s.code,s.total,s.zone,pr.description,m.stamp,m.source
    from stock s join products pr on pr.p=s.p and pr.code=s.code join movements m on m.seq=s.seq where s.p=? order by s.zone,s.code""",
            (p,),
        ).fetchall()
        events = self.db.execute(
            "select stamp,code,zone,op,amount,prior,total,request from movements where p=? order by seq",
            (p,),
        ).fetchall()
        # Until a snapshot is explicitly imported, the classic XLSX stays at two tabs.
        # After it is imported, XLSX and text formats share reconciliation_rows.
        reconciliation = self.reconciliation_rows(p) if self.lleva_teorico(p) else None
        return xlsx(self.src / "plantilla.xlsx", caption, counts, events, reconciliation)

    def lleva_teorico(self, p):
        return self.db.execute("select 1 from theoretical where p=? limit 1", (p,)).fetchone() is not None

    def reconciliation_rows(self, p):
        return self.db.execute(
            """with aggregate as (
                   select code, sum(total) as physical, count(*) as zones from stock where p=? group by code
               )
            select product.code,product.description,theory.qty,aggregate.physical,
                case when aggregate.zones is not null and theory.qty is not null
                     then aggregate.physical-theory.qty end,
                case when aggregate.zones is null then 'Sin conteo'
                     when theory.qty is null then 'Sin teórica'
                     when aggregate.physical=theory.qty then 'Coincide' else 'Diferencia' end,
                coalesce(aggregate.zones,0)
            from products product
            left join theoretical theory on theory.p=product.p and theory.code=product.code
            left join aggregate on aggregate.code=product.code
            where product.p=? and (theory.qty is not null or aggregate.zones is not null)
            order by product.code""",
            (p, p),
        ).fetchall()

    def export_reconciliation(self, p, form, project):
        if not self.lleva_teorico(p):
            raise ValueError("Primero importa un catálogo con Existencia teórica para exportar la conciliación.")
        source = project["catalog"] or None
        rows = self.reconciliation_rows(p)
        if form == "csv":
            data, mime = reconciliation_csv(rows, source), "text/csv;charset=utf-8"
        else:
            data, mime = reconciliation_json(rows, source), "application/json"
        if len(data) > 10_000_000:
            raise ValueError("La conciliación de texto supera 10 MB. Descarga el archivo XLSX.")
        return dict(data=base64.b64encode(data).decode("ascii"),
                    name=f"Conciliacion-v1-{p}.{form}", mime=mime,
                    schema=RECONCILIATION_SCHEMA)

    def _excel_tick(self):
        with self.lock:
            self._excel_timer = None
            if self._closed:
                return
            now_tick = time.monotonic()
            for project in tuple(self.dirty):
                if now_tick >= self._excel_next.get(project, 0):
                    self.flush(project)
            self._schedule_excel()

    def _schedule_excel(self):
        if self._closed or self._excel_timer or not self.dirty:
            return
        now_tick = time.monotonic()
        when = min(self._excel_next.get(p, now_tick) for p in self.dirty)
        self._excel_timer = threading.Timer(max(0.05, when - now_tick), self._excel_tick)
        self._excel_timer.daemon = True
        self._excel_timer.start()

    def changed_excel(self, p):
        self.dirty.add(p)
        if time.monotonic() >= self._excel_next.get(p, 0):
            self.flush(p)
        self._schedule_excel()

    def flush(self, p):
        path = self.excel_path(p)
        temp = None
        self.dirty.add(p)
        self._excel_next[p] = time.monotonic() + 0.75
        try:
            data = self.workbook(p)
            with tempfile.NamedTemporaryFile(prefix=".inventario-", suffix=".nuevo",
                                               dir=self.root, delete=False) as f:
                temp = Path(f.name)
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp, path)
            self.dirty.discard(p)
        except (OSError, ValueError, KeyError, zipfile.BadZipFile):
            # SQLite is the source of truth. Keep existing Excel and retry later.
            self._excel_next[p] = time.monotonic() + 2
        finally:
            if temp is not None:
                try:
                    temp.unlink(missing_ok=True)
                except OSError:
                    pass

    def state(self, p):
        projects = [
            dict(row)
            for row in self.db.execute(
                "select id,title,kind,starts,ends from projects order by rowid desc"
            )
        ]
        pr = self.project(p)
        if not pr:
            raise ValueError("Proyecto desconocido.")
        out = dict(projects=projects, project=pr, instanceId=self.instance_id)
        if pr["kind"] == "inventario":
            rows = [
                dict(x)
                for x in self.db.execute(
                    """select s.code,s.total,s.zone,s.seq,pr.description from stock s join products pr on pr.p=s.p and pr.code=s.code where s.p=? order by s.seq desc limit 50""",
                    (p,),
                )
            ]
            count, qty, lines = self.db.execute(
                "select count(distinct code),coalesce(sum(total),0),count(*) from stock where p=?",
                (p,),
            ).fetchone()
            last = self.db.execute(
                "select seq,code,op,total,zone,stamp from movements where p=? order by seq desc limit 1",
                (p,),
            ).fetchone()
            out.update(
                rows=rows,
                count=count,
                qty=qty,
                lines=lines,
                last=dict(last) if last else None,
                dirty=p in self.dirty,
                theoretical=self.db.execute("select count(*) from theoretical where p=?", (p,)).fetchone()[0],
                products=self.db.execute(
                    "select count(*) from products where p=?", (p,)
                ).fetchone()[0],
            )
        return out

    def receipt(self, p, token):
        row = self.db.execute(
            "select request as id,code,zone,op,total from movements where p=? and request=?",
            (p, token),
        ).fetchone()
        return dict(row) if row else None

    def call(self, b):
        if not isinstance(b, dict):
            raise ValueError("Se esperaba un objeto.")

        if "instanceId" in b and b["instanceId"] != self.instance_id:
            raise ValueError("La instancia del inventario cambió. Revisa los registros pendientes.")
        if b.get("op") in ("centro","orientar","altaCentro","ficha","evidenciaERP","notaCentro","pasoCentro","contexto"):
            from .centro import serve
            with self.lock:
                return serve(self,b)
        if b.get("op") == "conversar":
            from .bodega import converse
            return converse(self,b)
        if b.get("op") == "find" and b.get("voice") is True:
            from .busqueda_contexto import search
            p = b.get("p", SEED)
            with self.lock:
                pr = self.project(p)
                if not pr or pr["kind"] != "inventario":
                    raise ValueError("Abre un inventario.")
                items = list(self.db.execute("select code,description from products where p=?", (p,)))
            valid_family = b.get("family","") if b.get("revision") == pr["revision"] else ""
            candidates = (self.root / "familias_catalogo.json", self.src / "familias_catalogo.json")
            family_path = next((file for file in candidates if file.is_file()), None)
            result = search(items, b.get("key", ""), valid_family, self.catalog_model,
                            runner=getattr(self, "catalog_runner", None), family_path=family_path)
            with self.lock:
                if self.project(p)["revision"] != pr["revision"]:
                    raise ValueError("Cambió el catálogo. Busca de nuevo.")
            return {**result,"revision":pr["revision"]}
        with self.lock:
            op = b.get("op")
            p = b.get("p", SEED)
            if op == "create":
                p = uid(p)
                with self.db:
                    if not self.project(p):
                        self.create(
                            p,
                            b["title"],
                            b["kind"],
                            b["idea"],
                            b["starts"],
                            b["ends"],
                            b["steps"],
                        )
                return self.state(p)
            pr = self.project(p)
            if not pr:
                raise ValueError("Proyecto desconocido.")
            if op == "state":
                self._schedule_excel()
                return self.state(p)
            if op in ("step", "plan", "dates"):
                with self.db:
                    if op == "dates":
                        a, end = period(b["starts"], b["ends"])
                        self.db.execute(
                            "update projects set starts=?,ends=? where id=?",
                            (a, end, p),
                        )
                    else:
                        s = pr["steps"]
                        if op == "step":
                            i = b["at"]
                            if (
                                type(i) is not int
                                or not 0 <= i < len(s)
                                or type(b["done"]) is not bool
                            ):
                                raise ValueError("Paso desconocido.")
                            s[i]["done"] = b["done"]
                        else:
                            for item in b["steps"]:
                                t = txt(item, 400)
                                if not any(x["text"] == t for x in s):
                                    s.append(dict(text=t, done=False))
                                if len(s) > 60:
                                    raise ValueError("Máximo 60 pasos.")
                        self.db.execute(
                            "update projects set steps=? where id=?", (serialize(s), p)
                        )
                if op == "dates" and (self.excel_path(p).exists() or p in self.dirty):
                    self.changed_excel(p)
                return self.state(p)
            if pr["kind"] != "inventario":
                raise ValueError("Abre un inventario.")
            if op == "book":
                form = b.get("format", "xlsx")
                if form not in ("xlsx", "csv", "json"):
                    raise ValueError("Elige XLSX, CSV o JSON.")
                if form != "xlsx":
                    return self.export_reconciliation(p, form, pr)
                if p in self.dirty or not self.excel_path(p).exists():
                    self.flush(p)
                if p in self.dirty:
                    raise ValueError("No se pudo actualizar el archivo. Cierra Excel y vuelve a intentar.")
                return dict(
                    data=base64.b64encode(self.excel_path(p).read_bytes()).decode(),
                    name=self.excel_path(p).name,
                )
            if op == "catalog":
                if p == DEMO:
                    raise ValueError("La práctica usa etiquetas fijas.")
                options = dict(sheet=b.get("sheet"), ignore_presence=b.get("ignore_presence", False),
                               theoretical=b.get("theoretical", False))
                try:
                    items, baseline = load_catalog_details(base64.b64decode(b["data"], validate=True),
                                                           **options)
                except ValueError:
                    raise
                except Exception as exc:
                    raise ValueError("Archivo no válido. Usa CSV o XLSX.") from exc
                title = txt(b["name"], 160)
                revision = fp(dict(items=items, baseline=baseline, options=options, title=title))
                if b.get("apply") != revision:
                    return dict(preview=len(items), revision=revision, examples=list(items)[:4],
                                theoretical=len(baseline), ignore_presence=options["ignore_presence"],
                                sheet=options["sheet"])
                if self.db.execute(
                    "select 1 from movements where p=? limit 1", (p,)
                ).fetchone():
                    raise ValueError(
                        "Ya hay movimientos. Crea otro inventario para cambiar el catálogo."
                    )
                with self.db:
                    self.db.execute("delete from products where p=?", (p,))
                    self.db.executemany(
                        "insert into products values(?,?,?)",
                        [(p, c, d) for c, d in items.items()],
                    )
                    self.db.executemany(
                        "insert into theoretical(p,code,qty) values(?,?,?)",
                        [(p, c, q) for c, q in baseline.items()],
                    )
                    self.db.execute(
                        "update projects set catalog=?,revision=? where id=?",
                        (title, revision, p),
                    )
                if self.excel_path(p).exists():
                    self.changed_excel(p)
                return self.state(p)
            if op == "find":
                raw = txt(b["key"], 50, True)
                key = search_text(raw)
                return dict(
                    matches=[
                        dict(r)
                        for r in self.db.execute(
                            """select a.code,a.description,coalesce(sum(s.total),0) total,count(s.seq) as locations from products a left join stock s on a.p=s.p and a.code=s.code where a.p=? and (instr(search_text(a.code),?)>0 or instr(search_text(a.description),?)>0) group by a.code order by (a.code=?) desc,a.code limit 25""",
                            (p, key, key, raw.upper()),
                        )
                    ]
                )
            if op == "read":
                catalog = dict(
                    self.db.execute(
                        "select code,description from products where p=?", (p,)
                    )
                )
                if not catalog:
                    raise ValueError("Carga el catálogo primero.")
                if b.get("photo"):
                    words = b["photo"][:120]
                    hits = set()
                    for s in words:
                        if isinstance(s, str) and 0 < len(s) <= 55:
                            hits.update(code_candidates(s, catalog))
                    if len(hits) != 1:
                        raise ValueError(
                            "Veo varios códigos. Acércate."
                            if hits
                            else "Sin coincidencia. Acércate."
                        )
                    response = dict(code=hits.pop(), quantity=None)
                else:
                    alternatives = b["texts"][:5]
                    response = parse(alternatives[0], catalog, b.get("awaiting", ""))
                    if response.get("command"):
                        return response
                    for s in alternatives[1:]:
                        try:
                            other = parse(s, catalog, b.get("awaiting", ""))
                        except ValueError:
                            continue
                        if other != response:
                            raise ValueError("Oí dos opciones. Repite.")
                zone = txt(b.get("zone", ""), 50, True).upper()
                prior = self.db.execute(
                    "select total,seq from stock where p=? and code=? and zone=?",
                    (p, response["code"], zone),
                ).fetchone()
                return {
                    **response,
                    "description": catalog[response["code"]],
                    "zone": zone,
                    "prior": prior[0] if prior else None,
                    "seq": prior[1] if prior else None,
                    "revision": pr["revision"],
                }
            if op not in ("save", "undo"):
                raise ValueError("Operación no disponible.")
            token = uid(b["id"])
            seen = self.db.execute(
                "select payload from movements where request=?", (token,)
            ).fetchone()
            if seen:
                if seen[0] != fp(b):
                    raise ValueError("Folio en conflicto.")
                self._schedule_excel()
                return dict(self.state(p), receipt=self.receipt(p, token))
            with self.db:
                self.db.execute("begin immediate")
                if op == "undo":
                    prev = self.db.execute(
                        "select * from movements where p=? order by seq desc limit 1",
                        (p,),
                    ).fetchone()
                    if not prev or prev["seq"] != b["seq"] or prev["op"] == "Deshacer":
                        raise ValueError("El último conteo cambió.")
                    code, zone, prior, total, action, amount = (
                        prev["code"],
                        prev["zone"],
                        prev["total"],
                        prev["prior"],
                        "Deshacer",
                        None,
                    )
                else:
                    code = txt(b["code"], 50)
                    zone = txt(b["zone"], 50, True).upper()
                    amount = b["quantity"]
                    if type(amount) is not int or not 0 <= amount <= 999999:
                        raise ValueError("Indica una cantidad entera de cero a 999999.")
                    if (
                        b["revision"] != pr["revision"]
                        or not self.db.execute(
                            "select 1 from products where p=? and code=?", (p, code)
                        ).fetchone()
                    ):
                        raise ValueError("Código sin verificar en el catálogo vigente.")
                    existing = self.db.execute(
                        "select total,seq from stock where p=? and code=? and zone=?",
                        (p, code, zone),
                    ).fetchone()
                    if b.get("seq") != (existing[1] if existing else None):
                        raise ValueError("Cambió el conteo. Consulta otra vez.")
                    prior = existing[0] if existing else None
                    action = b["action"]
                    if (prior is None and action != "Conteo") or (
                        prior is not None and action not in ("Sumar", "Corregir")
                    ):
                        raise ValueError("Ya existe. Di sumar o corregir.")
                    total = (prior + amount) if action == "Sumar" else amount
                    if total > 999999999:
                        raise ValueError("Revisa la cantidad.")
                m = self.db.execute(
                    "insert into movements(p,stamp,code,zone,op,amount,prior,total,request,payload,source) values(?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        p,
                        now(),
                        code,
                        zone,
                        action,
                        amount,
                        prior,
                        total,
                        token,
                        fp(b),
                        pr["catalog"],
                    ),
                )
                if total is None:
                    self.db.execute(
                        "delete from stock where p=? and code=? and zone=?",
                        (p, code, zone),
                    )
                else:
                    self.db.execute(
                        "insert or replace into stock values(?,?,?,?,?)",
                        (p, code, zone, total, m.lastrowid),
                    )
            self.changed_excel(p)
            return dict(self.state(p), receipt=self.receipt(p, token))

"""Curated local terminology; no live inventory and no transcript ingestion."""
import re
import sqlite3
import unicodedata


def norm(text, limit=100):
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= limit:
        raise ValueError("Texto fuera del límite.")
    if any(unicodedata.category(c).startswith("C") for c in text):
        raise ValueError("Texto no válido.")
    return " ".join("".join(
        c for c in unicodedata.normalize("NFKD", text.casefold())
        if not unicodedata.combining(c)
    ).split())


def key(text, *, empty=False):
    if text == "" and empty:
        return text
    if not isinstance(text, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", text):
        raise ValueError("Identificador no válido.")
    return text


class Knowledge:
    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=3)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        pragma foreign_keys=on;
        create table if not exists concept(
          id text primary key, label text not null, family text not null);
        create table if not exists alias(
          term text not null, concept text references concept(id) not null,
          scope text not null, source text not null,
          primary key(term,concept,scope));
        create index if not exists alias_scope_term on alias(scope,term);
        create table if not exists proposal(
          id integer primary key, term text not null, concept text references concept(id) not null,
          project text not null, source text not null);
        create index if not exists proposal_project on proposal(project,id);
        create table if not exists relation(
          src text references concept(id) not null, kind text not null,
          dst text references concept(id) not null, scope text not null, source text not null,
          primary key(src,kind,dst,scope));
        create table if not exists equivalence(
          code text not null, equivalent text not null, family text not null,
          subfamily text not null, scope text not null, source text not null,
          primary key(code,equivalent,scope));
        create index if not exists equiv_target on equivalence(equivalent,scope);
        create table if not exists fitment(
          concept text references concept(id) not null, model text not null,
          start integer not null, end integer not null, variant text not null,
          scope text not null, source text not null,
          primary key(concept,model,start,end,variant,scope));
        """)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.db.close()

    def seed(self):
        # Conservative automotive terminology, not manufacturer fitment.
        with self.db:
            self.db.executemany("insert or ignore into concept values(?,?,?)", [
                ("bateria", "Batería", "electricidad"),
                ("corona_transmision", "Corona de transmisión", "transmision"),
                ("pinon_transmision", "Piñón de transmisión", "transmision"),
                ("engrane_arranque", "Engrane de arranque", "arranque"),
            ])
            self.db.executemany("insert or ignore into alias values(?,?,?,?)", [
                (term, part, "", "glosario general automotriz")
                for term, part in (
                    ("bateria", "bateria"), ("baterias", "bateria"),
                    ("acumulador", "bateria"), ("acumuladores", "bateria"),
                    ("corona de transmision", "corona_transmision"),
                    ("pinon de transmision", "pinon_transmision"),
                    ("engrane de arranque", "engrane_arranque"),
                    ("sprocket", "corona_transmision"), ("sprocket", "pinon_transmision"),
                )
            ])

    def lookup(self, term, project="", family=""):
        q, scope, group = norm(term), key(project, empty=True), key(family, empty=True)
        rows = self.db.execute("""
        select c.id,c.label,c.family,a.source
        from alias a join concept c on a.concept=c.id
        where a.term=? and a.scope in ('',?) and (?='' or c.family=?)
        order by c.id,a.scope desc limit 33
        """, (q, scope, group, group)).fetchall()
        matches = {}
        for item in rows:
            matches.setdefault(item["id"], dict(item))
        return {"status": "matched" if len(matches) == 1 else
                ("ambiguous" if matches else "unknown"),
                "matches": list(matches.values())[:16]}

    def propose(self, project, term, concept, source):
        scope, token, part = key(project), norm(term), key(concept)
        proof = self._source(source)
        with self.db:
            return self.db.execute(
                "insert into proposal(term,concept,project,source) values(?,?,?,?)",
                (token, part, scope, proof)
            ).lastrowid

    def proposals(self, project):
        return [dict(r) for r in self.db.execute(
            "select id,term,concept,source from proposal where project=? order by id desc limit 40",
            (key(project),)
        )]

    def promote(self, proposal, project, *, shared=False, approval_source, shared_term=None):
        """Trusted approval path only. Never invoke directly from voice or chat."""
        if type(proposal) is not int or type(shared) is not bool:
            raise ValueError("Aprobación no válida.")
        proof, scope = self._source(approval_source), key(project)
        term = None
        if shared:
            # An operator re-enters the sanitized term, never the proposal verbatim.
            term = norm(shared_term)
            if not re.fullmatch(r"[a-z]{2,30}(?:[ -][a-z]{2,30}){0,4}", term):
                raise ValueError("Indica un término compartido curado, sin identificadores personales.")
        elif shared_term is not None:
            raise ValueError("El término compartido requiere una aprobación compartida.")
        with self.db:
            row = self.db.execute("select * from proposal where id=? and project=?",
                                  (proposal, scope)).fetchone()
            if row is None:
                raise ValueError("Propuesta no disponible en el proyecto.")
            self.db.execute("insert into alias values(?,?,?,?) on conflict do update set source=excluded.source",
                            (term if shared else row["term"], row["concept"], "" if shared else scope, proof))
            self.db.execute("delete from proposal where id=? and project=?", (proposal, scope))

    @staticmethod
    def _source(source):
        norm(source, 200)
        return source.strip()

    def record_relation(self, src, kind, dst, source, project=""):
        if kind not in ("parte_de", "relacionado", "confundido_con") or src == dst:
            raise ValueError("Relación no válida.")
        with self.db:
            self.db.execute("insert into relation values(?,?,?,?,?) on conflict do update set source=excluded.source",
                            (key(src), kind, key(dst), key(project, empty=True), self._source(source)))

    def relations(self, concept, project=""):
        return [dict(r) for r in self.db.execute(
            "select kind,dst,source from relation where src=? and scope in ('',?) order by kind,dst limit 16",
            (key(concept), key(project, empty=True))
        )]

    @staticmethod
    def _code(value):
        if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._ /+-]{0,49}", value.strip()):
            raise ValueError("Código no válido.")
        return value.strip().upper()

    def record_equivalence(self, code, equivalent, family, subfamily, source, *, project="", shared=False):
        """Register a human-verified exact interchange, never an inferred match."""
        if type(shared) is not bool or (shared and project != ""):
            raise ValueError("Elige un solo alcance de aprobación.")
        scope = "" if shared else key(project)
        a, b = sorted((self._code(code), self._code(equivalent)))
        if a == b:
            raise ValueError("Los códigos deben ser distintos.")
        with self.db:
            self.db.execute("""insert into equivalence values(?,?,?,?,?,?)
                on conflict do update set family=excluded.family,
                subfamily=excluded.subfamily,source=excluded.source""",
                (a, b, key(family), key(subfamily), scope, self._source(source)))

    def equivalences(self, code, project="", *, family="", subfamily=""):
        token = self._code(code)
        scope = key(project, empty=True)
        group, subgroup = key(family, empty=True), key(subfamily, empty=True)
        return [dict(r) for r in self.db.execute("""
          select case when code=? then equivalent else code end as code,
                 family,subfamily,source,case when scope='' then 'compartido' else 'proyecto' end as scope
          from equivalence
          where (code=? or equivalent=?) and scope in ('',?)
            and (?='' or family=?) and (?='' or subfamily=?)
          order by 1,scope limit 16
        """, (token, token, token, scope, group, group, subgroup, subgroup))]

    def record_fitment(self, concept, model, start, end, variant, source, project=""):
        if type(start) is not int or type(end) is not int or not 1900 <= start <= end <= 2100:
            raise ValueError("Intervalo de años no válido.")
        with self.db:
            self.db.execute("insert into fitment values(?,?,?,?,?,?,?) on conflict do update set source=excluded.source",
                            (key(concept), norm(model), start, end, norm(variant),
                             key(project, empty=True), self._source(source)))

    def fitments(self, concept, model, year=None, project=""):
        if year is not None and (type(year) is not int or not 1900 <= year <= 2100):
            raise ValueError("Año no válido.")
        return [dict(r) for r in self.db.execute("""
          select model,start,end,variant,source from fitment
            where concept=? and model=? and scope in ('',?) and (? is null or ? between start and end)
            order by start,end,variant limit 16
        """, (key(concept), norm(model), key(project, empty=True), year, year))]

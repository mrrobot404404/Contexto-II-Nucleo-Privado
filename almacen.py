"""Persistencia opcional para una base local dedicada, sin crear roles ni tocar nucleo_lab."""

import os
import re
from contextlib import contextmanager

from memoria import encode


class Pg:
    def __init__(self, database, port):
        import psycopg

        if not re.fullmatch(r"nucleo_mesa_[a-z0-9_]{1,40}", database):
            raise ValueError("Se requiere una base exclusiva nucleo_mesa_…")
        self.conn = psycopg.connect(
            host="127.0.0.1",
            hostaddr="127.0.0.1",
            port=port,
            dbname=database,
            user=os.environ.get("PGUSER", "nucleo_mesa"),
            connect_timeout=4,
            autocommit=True,
            options="-c search_path=pg_catalog -c statement_timeout=8000",
        )
        with self.tx() as c:
            if not c.execute("SELECT pg_try_advisory_lock(71443354)").fetchone()[0]:
                raise RuntimeError("Otra instancia usa la base de Núcleo.")
            c.execute("CREATE SCHEMA IF NOT EXISTS nucleo_mesa")
            c.execute(
                "CREATE TABLE IF NOT EXISTS nucleo_mesa.config(id int PRIMARY KEY CHECK(id=1), data jsonb NOT NULL)"
            )
            c.execute(
                "CREATE TABLE IF NOT EXISTS nucleo_mesa.tasks(seq bigint GENERATED ALWAYS AS IDENTITY, id uuid PRIMARY KEY, data jsonb NOT NULL)"
            )
            c.execute(
                "CREATE TABLE IF NOT EXISTS nucleo_mesa.nodes(seq bigint GENERATED ALWAYS AS IDENTITY, project text NOT NULL, id uuid, version int, data jsonb NOT NULL, PRIMARY KEY(id,version))"
            )

    @contextmanager
    def tx(self):
        import psycopg

        try:
            with self.conn.transaction(), self.conn.cursor() as cur:
                yield cur
        except psycopg.Error as exc:
            raise OSError("No se confirmó la transacción de Núcleo.") from exc

    def read(self):
        with self.tx() as c:
            meta = c.execute(
                "SELECT data FROM nucleo_mesa.config WHERE id=1"
            ).fetchone()
            if not meta:
                return None
            return {
                **meta[0],
                "tasks": [
                    r[0]
                    for r in c.execute(
                        "SELECT data FROM nucleo_mesa.tasks ORDER BY seq"
                    )
                ],
                "nodes": [
                    r[0]
                    for r in c.execute(
                        "SELECT data FROM nucleo_mesa.nodes ORDER BY seq"
                    )
                ],
            }

    def write(self, db, prior):
        old = {t["id"]: t for t in prior.get("tasks", [])}
        with self.tx() as c:
            meta = {k: v for k, v in db.items() if k not in ("tasks", "nodes")}
            c.execute(
                "INSERT INTO nucleo_mesa.config VALUES(1,%s::jsonb) ON CONFLICT(id) DO UPDATE SET data=excluded.data",
                (encode(meta).decode(),),
            )
            for t in db["tasks"]:
                if old.get(t["id"]) != t:
                    c.execute(
                        "INSERT INTO nucleo_mesa.tasks(id,data) VALUES(%s,%s::jsonb) ON CONFLICT(id) DO UPDATE SET data=excluded.data",
                        (t["id"], encode(t).decode()),
                    )
            for n in db["nodes"][len(prior.get("nodes", [])) :]:
                c.execute(
                    "INSERT INTO nucleo_mesa.nodes(project,id,version,data) VALUES(%s,%s,%s,%s::jsonb)",
                    (n["project"], n["id"], n["version"], encode(n).decode()),
                )

    def close(self):
        self.conn.close()

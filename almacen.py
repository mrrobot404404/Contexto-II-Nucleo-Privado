"""Persistencia opcional: conexión local exclusiva con recuperación conservadora."""

import os
import re
import threading
from contextlib import contextmanager

from memoria import encode


class _ConnectionLost(OSError):
    """Un fallo de conexión, distinto de una transacción rechazada."""


class Pg:
    def __init__(self, database, port):
        import psycopg

        if not re.fullmatch(r"nucleo_mesa_[a-z0-9_]{1,40}", database):
            raise ValueError("Se requiere una base exclusiva nucleo_mesa_.")
        self._driver = psycopg
        self._params = dict(
            host="127.0.0.1",
            hostaddr="127.0.0.1",
            port=port,
            dbname=database,
            user=os.environ.get("PGUSER", "nucleo_mesa"),
            connect_timeout=4,
            autocommit=True,
            options="-c search_path=pg_catalog -c statement_timeout=8000",
        )
        self._mutex = threading.RLock()
        self._closed = False
        self._needs_compare = False
        self.conn = self._connect(initial=True)
        try:
            with self._tx() as c:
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
        except BaseException:
            self.close()
            raise

    def _close_connection(self, conn):
        try:
            conn.close()
        except self._driver.Error:
            pass

    def _connect(self, *, initial=False):
        conn = None
        try:
            conn = self._driver.connect(**self._params)
            with conn.cursor() as cur:
                acquired = cur.execute("SELECT pg_try_advisory_lock(71443354)").fetchone()
            if not acquired or acquired[0] is not True:
                if initial:
                    raise RuntimeError("Otra instancia usa la base de Núcleo.")
                raise OSError("No se recuperó el bloqueo exclusivo de Núcleo.")
            return conn
        except self._driver.Error as exc:
            if conn is not None:
                self._close_connection(conn)
            raise _ConnectionLost("No se pudo abrir la conexión local de Núcleo.") from exc
        except BaseException:
            if conn is not None:
                self._close_connection(conn)
            raise

    def _discard(self):
        previous, self.conn = self.conn, None
        self._needs_compare = True
        if previous is not None:
            self._close_connection(previous)

    def _connection(self):
        if self._closed:
            raise OSError("El almacén PostgreSQL de Núcleo está cerrado.")
        if self.conn is not None and (self.conn.closed or self.conn.broken):
            self._discard()
        if self.conn is None:
            self._needs_compare = True
            self.conn = self._connect()
        return self.conn

    def _lost(self, conn, exc):
        state = getattr(exc, "sqlstate", None) or ""
        return (
            conn.closed
            or conn.broken
            or state.startswith("08")
            or state in ("57P01", "57P02", "57P03")
            or (not state and isinstance(exc, self._driver.OperationalError))
        )

    @contextmanager
    def _tx(self, *, writing=False):
        conn = self._connection()
        try:
            with conn.transaction(), conn.cursor() as cur:
                yield cur
        except self._driver.Error as exc:
            if writing:
                # El COMMIT pudo ocurrir. Nunca repetir SQL de la escritura actual.
                self._needs_compare = True
            if self._lost(conn, exc):
                self._discard()
                raise _ConnectionLost("Se perdió la conexión local de Núcleo.") from exc
            raise OSError("No se confirmó la transacción de Núcleo.") from exc

    @staticmethod
    def _read(cur):
        meta = cur.execute("SELECT data FROM nucleo_mesa.config WHERE id=1").fetchone()
        if not meta:
            return None
        return {
            **meta[0],
            "tasks": [
                r[0]
                for r in cur.execute("SELECT data FROM nucleo_mesa.tasks ORDER BY seq")
            ],
            "nodes": [
                r[0]
                for r in cur.execute("SELECT data FROM nucleo_mesa.nodes ORDER BY seq")
            ],
        }

    def read(self):
        with self._mutex:
            try:
                with self._tx() as cur:
                    return self._read(cur)
            except _ConnectionLost:
                # Solo la lectura completa se puede reintentar una vez.
                with self._tx() as cur:
                    return self._read(cur)

    def write(self, db, prior):
        old = {t["id"]: t for t in prior.get("tasks", [])}
        with self._mutex:
            with self._tx(writing=True) as c:
                if self._needs_compare and (self._read(c) or {}) != prior:
                    raise OSError(
                        "El estado de PostgreSQL cambió; concilia el último guardado antes de escribir."
                    )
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
            self._needs_compare = False

    def close(self):
        with self._mutex:
            self._closed = True
            self._discard()

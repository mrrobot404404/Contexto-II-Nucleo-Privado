"""Reconexión de PostgreSQL contra un doble en memoria; nunca accede a una BD."""

from contextlib import contextmanager
import copy
import json
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from almacen import Pg


class PgError(Exception):
    sqlstate = None


class OperationalError(PgError):
    sqlstate = "08006"


class FakePg:
    def __init__(self):
        self.state = dict(config=None, tasks={}, nodes=[])
        self.calls = []
        self.connection_count = 0
        self.lock_owner = None
        self.external_holder = False
        self.fail_reads = 0
        self.commit_failure = ""
        self.write_attempts = 0

    def connect(self, **params):
        assert params["host"] == params["hostaddr"] == "127.0.0.1"
        assert params["dbname"] == "nucleo_mesa_ensayo"
        self.connection_count += 1
        return Connection(self, self.connection_count)


class Connection:
    def __init__(self, pg, number):
        self.closed = False
        self.broken = False
        self.pg = pg
        self.number = number
        self.work = None

    def close(self):
        self.closed = True
        if self.pg.lock_owner == self.number:
            self.pg.lock_owner = None

    def lose(self):
        self.broken = True
        self.close()
        raise OperationalError("fin de sesión simulado")

    @contextmanager
    def transaction(self):
        self.work = copy.deepcopy(self.pg.state)
        try:
            yield
            if self.pg.commit_failure:
                failure, self.pg.commit_failure = self.pg.commit_failure, ""
                if failure == "committed":
                    self.pg.state = self.work
                self.lose()
            self.pg.state = self.work
        finally:
            self.work = None

    @contextmanager
    def cursor(self):
        yield Cursor(self)


class Cursor:
    def __init__(self, conn):
        self.conn = conn
        self.result = []

    def execute(self, statement, params=()):
        conn, result = self.conn, []
        pg = conn.pg
        pg.calls.append((conn.number, statement))
        if statement.startswith("SELECT pg_try_advisory_lock"):
            assert conn.work is None
            assert statement == "SELECT pg_try_advisory_lock(71443354)"
            got_lock = not pg.external_holder and pg.lock_owner is None
            if got_lock:
                pg.lock_owner = conn.number
            self.result = [(got_lock,)]
            return self
        assert conn.work is not None
        assert pg.lock_owner == conn.number, "Se usó PostgreSQL sin readquirir el lock"
        row = conn.work
        if statement.startswith("SELECT data FROM nucleo_mesa.config"):
            if pg.fail_reads:
                pg.fail_reads -= 1
                conn.lose()
            result = [] if row["config"] is None else [(row["config"],)]
        elif statement.startswith("SELECT data FROM nucleo_mesa.tasks"):
            result = [(data,) for data in row["tasks"].values()]
        elif statement.startswith("SELECT data FROM nucleo_mesa.nodes"):
            result = [(data,) for data in row["nodes"]]
        elif statement.startswith("INSERT INTO nucleo_mesa.config"):
            pg.write_attempts += 1
            row["config"] = json.loads(params[0])
        elif statement.startswith("INSERT INTO nucleo_mesa.tasks"):
            row["tasks"][params[0]] = json.loads(params[1])
        elif statement.startswith("INSERT INTO nucleo_mesa.nodes"):
            n = json.loads(params[3])
            assert n not in row["nodes"], "Se repitió el INSERT incierto"
            row["nodes"].append(n)
        elif not statement.startswith("CREATE "):
            raise AssertionError(statement)
        self.result = result
        return self

    def fetchone(self):
        return self.result[0] if self.result else None

    def __iter__(self):
        return iter(self.result)


OLD = {"version": 2, "tasks": [], "nodes": [], "mark": "viejo"}
NEXT = {
    **OLD,
    "mark": "nuevo",
    "nodes": [{"id": "fixture", "version": 1, "project": "ensayo"}],
}


class TestPgReconnect(unittest.TestCase):
    def setUp(self):
        self.fake = FakePg()
        module = SimpleNamespace(
            connect=self.fake.connect, Error=PgError, OperationalError=OperationalError
        )
        self.enter = patch.dict(sys.modules, {"psycopg": module})
        self.enter.start()
        self.addCleanup(self.enter.stop)
        self.pg = Pg("nucleo_mesa_ensayo", 5432)
        self.addCleanup(self.pg.close)
        self.pg.write(OLD, {})

    def assert_lock_first(self, connection):
        first = next(sql for n, sql in self.fake.calls if n == connection)
        self.assertEqual(first, "SELECT pg_try_advisory_lock(71443354)")

    def test_read_can_reconnect_once(self):
        self.fake.fail_reads = 1
        self.assertEqual(self.pg.read(), OLD)
        self.assertEqual(self.fake.connection_count, 2)
        self.assert_lock_first(2)

    def test_read_does_not_retry_forever(self):
        self.fake.fail_reads = 3
        with self.assertRaises(OSError):
            self.pg.read()
        self.assertEqual(self.fake.connection_count, 2)
        self.assertEqual(self.fake.fail_reads, 1)

    def test_stale_connection_before_write_revalidates_prior(self):
        self.pg.conn.close()
        self.pg.write(NEXT, OLD)
        self.assertEqual(self.pg.read(), NEXT)
        self.assert_lock_first(2)

    def test_uncertain_commit_not_replayed_and_stale_prior_cannot_overwrite(self):
        self.fake.commit_failure = "committed"
        with self.assertRaises(OSError):
            self.pg.write(NEXT, OLD)
        self.assertEqual(self.fake.connection_count, 1)
        writes = self.fake.write_attempts
        with self.assertRaisesRegex(OSError, "concilia"):
            self.pg.write(NEXT, OLD)
        self.assertEqual(self.fake.write_attempts, writes)
        self.assert_lock_first(2)
        self.assertEqual(self.pg.read(), NEXT)
        self.assertEqual(len(self.fake.state["nodes"]), 1)
        # Una operación posterior que ya tiene el estado confirmado no duplica.
        again = {**NEXT, "mark": "confirmado"}
        self.pg.write(again, NEXT)
        self.assertEqual(self.pg.read(), again)
        self.assertEqual(len(self.fake.state["nodes"]), 1)

    def test_rollback_cannot_be_replayed_implicitly(self):
        self.fake.commit_failure = "rolled-back"
        with self.assertRaises(OSError):
            self.pg.write(NEXT, OLD)
        self.assertEqual(self.fake.connection_count, 1)
        self.assertEqual(self.fake.state["nodes"], [])
        # Solo una nueva invocación, sobre el estado revalidado, escribe.
        self.pg.write(NEXT, OLD)
        self.assertEqual(self.pg.read(), NEXT)
        self.assertEqual(len(self.fake.state["nodes"]), 1)

    def test_no_operations_if_lock_reacquisition_is_denied(self):
        self.pg.conn.close()
        self.fake.external_holder = True
        with self.assertRaisesRegex(OSError, "bloqueo"):
            self.pg.write(NEXT, OLD)
        self.assertEqual(
            [sql for n, sql in self.fake.calls if n == 2],
            ["SELECT pg_try_advisory_lock(71443354)"],
        )
        self.fake.external_holder = False
        self.assertEqual(self.pg.read(), OLD)

    def test_closed_store_stays_closed(self):
        self.pg.close()
        with self.assertRaisesRegex(OSError, "cerrado"):
            self.pg.read()
        self.assertEqual(self.fake.connection_count, 1)


if __name__ == "__main__":
    unittest.main()

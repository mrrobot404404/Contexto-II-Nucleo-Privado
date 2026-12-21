"""Pruebas del arranque sin instalar servicios en la cuenta que ejecuta la batería."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import bala
from test_integracion import mock_server


class Arranque(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.unit = self.home / ".config/systemd/user" / bala.SERVICE

    def test_ensayo_con_y_sin_modelo(self):
        s = mock_server()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        path = self.home / "uno"
        r = bala.probe(path, s.server_port, "fixture:2")
        self.assertTrue(r["sin_duplicados"])
        self.assertEqual(
            (r["expedientes"], r["guardado"], r["modelo_confirmado"]),
            (3, "Abiertas · D-02 y D-03", "fixture:2"),
        )
        self.assertEqual(r["estado"], "CONFIRMADO")
        self.assertEqual(len(s.calls), 1)
        r = bala.probe(self.home / "dos", s.server_port, "gpt-oss:cloud")
        self.assertEqual((r["estado"], r["expedientes"]), ("SIN_MODELO_LOCAL", 2))
        self.assertTrue(r["faro_y_freefall"])
        self.assertEqual(len(s.calls), 1)
        with self.assertRaises(FileExistsError):
            bala.probe(path, s.server_port)

    def test_version_portatil_sin_paquetes(self):
        folder, unit = bala.stage(self.home)
        self.assertEqual((folder, unit), bala.stage(self.home))
        self.assertIn("Restart=on-failure", unit)
        self.assertFalse((folder / ".git").exists())
        subprocess.run(
            [
                sys.executable,
                "-B",
                "-S",
                "-c",
                "import asyncio,visual; assert asyncio.run(visual.simulate('Prueba'))['visual']['saved']=='Prueba'",
            ],
            cwd=folder,
            check=True,
            timeout=10,
        )

    def fake_install(self, healthy, active=False):
        info = (
            b"LoadState=not-found\nActiveState=inactive\n"
            if not active
            else b"LoadState=loaded\nActiveState=active\n"
        )
        with (
            patch.object(sys, "platform", "linux"),
            patch.object(os, "geteuid", return_value=1000, create=True),
            patch.object(bala, "system") as calls,
            patch.object(bala, "healthy", return_value=healthy),
            patch.object(bala.socket, "socket"),
            patch.object(
                bala.subprocess,
                "run",
                return_value=subprocess.CompletedProcess([], 0, stdout=info),
            ),
        ):
            message = bala.install(self.home)
            return calls.call_args_list, message

    def test_servicio_simulado_y_copia(self):
        src = self.home / ".nucleo" / "nucleo-acuse.json"
        src.parent.mkdir()
        src.write_bytes(b'{"tasks":[]}')
        calls, msg = self.fake_install(True)
        self.assertIn("Servicio de usuario activo", msg)
        self.assertTrue(self.unit.is_file())
        self.assertTrue(any(x.args[0] == "enable" for x in calls))
        copies = list(
            (self.home / ".local/share/nucleo-freefall/respaldos").rglob(
                "*-nucleo-acuse.json"
            )
        )
        self.assertEqual(len(copies), 1)
        self.assertEqual(copies[0].read_bytes(), src.read_bytes())
        calls, _ = self.fake_install(True)
        self.assertFalse(any(x.args[0] == "enable" for x in calls))

    def test_fallo_arranque_conserva_unidad_anterior(self):
        prior = bala.MARK + "# versión anterior\n"
        bala.put(self.unit, prior)
        with self.assertRaises(RuntimeError):
            self.fake_install(False)
        self.assertEqual(self.unit.read_text(encoding="utf-8"), prior)
        with self.assertRaises(ValueError):
            self.fake_install(True, active=True)
        self.assertEqual(self.unit.read_text(encoding="utf-8"), prior)
        bala.put(self.unit, "# unidad ajena")
        with self.assertRaises(ValueError):
            self.fake_install(True)
        self.assertEqual(self.unit.read_text(encoding="utf-8"), "# unidad ajena")



class ActualizacionControlada(unittest.TestCase):
    old_rev = "1122334455667788"
    new_rev = "8877665544332211"
    state = {
        "version": 2,
        "mode": "local",
        "storage": "JSON local",
        "queue": [],
        "problem": "",
        "paused": True,
        "tasks": [{"id": "negocio-ficticio", "status": "terminada"}],
    }

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.unit = self.home / ".config/systemd/user" / bala.SERVICE
        self.release = self.home / ".local/share/nucleo-freefall"
        self.old = bala._unit_definition(self.old_rev)
        self.new = bala._unit_definition(self.new_rev)
        (self.release / self.old_rev).mkdir(parents=True)
        (self.release / self.old_rev / "nucleo.py").write_text("# anterior\n", "utf-8")
        (self.release / self.new_rev).mkdir()
        (self.release / self.new_rev / "nucleo.py").write_text("# candidato\n", "utf-8")
        bala.put(self.unit, self.old)
        self.data = self.home / ".nucleo/nucleo-mesa.json"
        self.data.parent.mkdir()
        self.original = json.dumps({k: self.state[k] for k in ("version", "paused", "tasks")}).encode()
        self.data.write_bytes(self.original)
        self.receipt = self.data.with_suffix(".faro") / "fixture.json"
        self.receipt.parent.mkdir()
        self.receipt.write_bytes(b'{"prueba":"recibo confirmado"}')
        self.status = dict(
            LoadState="loaded", ActiveState="active", FragmentPath=str(self.unit),
            UnitFileState="enabled", DropInPaths="", NeedDaemonReload="no",
            Transient="no", WorkingDirectory=str(self.release / self.old_rev),
        )
        self.events = []

    def dry(self, *, selected=True, responses=None, action=None, verify=None):
        def call(*args):
            self.events.append(args)
            if action:
                action(*args)
        with (
            patch.object(sys, "platform", "linux"),
            patch.object(os, "geteuid", return_value=1000, create=True),
            patch.object(bala, "system", side_effect=call),
            patch.object(bala, "_unit_status", return_value=self.status),
            patch.object(bala, "stage", return_value=(self.release / self.new_rev, self.new)) as stage,
            patch.object(bala, "healthy_state", side_effect=responses or [self.state, self.state]),
            patch.object(bala.socket, "socket"),
            patch.object(bala.subprocess, "run"),
        ):
            try:
                return bala.install(self.home, actualizar_controlado=selected)
            finally:
                if verify:
                    verify(stage)

    def saved(self):
        return list((self.release / "respaldos").glob("*"))

    def test_refuses_active_by_default(self):
        with self.assertRaisesRegex(ValueError, "servicio activo"):
            self.dry(selected=False, verify=lambda stage: stage.assert_not_called())
        self.assertEqual(self.unit.read_text("utf-8"), self.old)
        self.assertEqual(self.events, [("show", "--property=Version", "--value")])
        self.assertEqual(self.saved(), [])

    def test_refuses_noncanonical_or_overridden_unit(self):
        self.status["DropInPaths"] = "/ejemplo_override.conf"
        with self.assertRaisesRegex(ValueError, "servicio canónico"):
            self.dry(verify=lambda stage: stage.assert_not_called())
        self.status["DropInPaths"] = ""
        bala.put(self.unit, self.old + "# adicional\n")
        with self.assertRaisesRegex(ValueError, "personalizaciones"):
            self.dry(verify=lambda stage: stage.assert_not_called())
        self.assertFalse(any(x[0] == "stop" for x in self.events))

    def test_refuses_pg_unhealthy_unpaused_or_running(self):
        for state in (
            None, {**self.state, "storage": "PostgreSQL"}, {**self.state, "paused": False},
            {**self.state, "problem": "guardado incierto"},
            {**self.state, "tasks": [{"status": "en_curso"}]},
        ):
            with self.subTest(state=state), self.assertRaises(ValueError):
                self.dry(responses=[state], verify=lambda stage: stage.assert_not_called())
        self.assertFalse(any(x[0] == "stop" for x in self.events))
        self.assertEqual(self.saved(), [])

    def test_refuses_core_with_inventory(self):
        (self.data.parent / "Nucleo-Inventario").mkdir()
        with self.assertRaisesRegex(ValueError, "inventario local"):
            self.dry(verify=lambda stage: stage.assert_not_called())
        self.assertFalse(any(x[0] == "stop" for x in self.events))
        self.assertEqual(self.saved(), [])

    def test_success_preserves_state_and_verifies_one_backup(self):
        msg = self.dry()
        self.assertIn("Actualización controlada confirmada", msg)
        self.assertEqual(self.unit.read_text("utf-8"), self.new)
        self.assertEqual(self.data.read_bytes(), self.original)
        self.assertEqual(len(self.saved()), 1)
        backup = self.saved()[0]
        manifest = json.loads((backup / "SHA256.json").read_bytes())
        self.assertEqual(set(manifest), {bala.SERVICE, self.data.name, "nucleo-mesa.faro/fixture.json"} if os.name != "nt" else {bala.SERVICE, self.data.name, "nucleo-mesa.faro\\fixture.json"})
        for p, expected in manifest.items():
            self.assertEqual(bala.digest((backup / p).read_bytes()), expected)
        self.assertEqual((backup / bala.SERVICE).read_text("utf-8"), self.old)
        self.assertEqual(self.events[1:], [("stop", bala.SERVICE), ("daemon-reload",), ("start", bala.SERVICE)])

    def test_refuses_changed_state_after_stop_without_installing_candidate(self):
        def change(*args):
            if args[0] == "stop":
                self.data.write_bytes(self.original + b"\n")
        with self.assertRaisesRegex(RuntimeError, "restableció.*conciliación"):
            self.dry(action=change)
        self.assertEqual(self.unit.read_text("utf-8"), self.old)
        self.assertEqual(self.data.read_bytes(), self.original + b"\n")
        self.assertEqual(self.saved(), [])
        self.assertEqual(self.events[1:], [("stop", bala.SERVICE), ("start", bala.SERVICE)])

    def test_bad_health_restores_old_unit_once_without_overwriting_data(self):
        def change(*args):
            if args[0] == "start" and self.unit.read_text("utf-8") == self.new:
                self.data.write_bytes(self.original + b"\n")
        with self.assertRaisesRegex(RuntimeError, "restableció.*conciliación"):
            self.dry(responses=[self.state, None, self.state], action=change)
        self.assertEqual(self.unit.read_text("utf-8"), self.old)
        self.assertEqual(self.data.read_bytes(), self.original + b"\n")
        self.assertEqual(len(self.saved()), 1)
        self.assertEqual((self.saved()[0] / self.data.name).read_bytes(), self.original)
        self.assertEqual([args[0] for args in self.events[1:]], ["stop","daemon-reload","start","stop","daemon-reload","start"])

    def test_unconfirmed_rollback_is_reported(self):
        with self.assertRaisesRegex(RuntimeError, "Reversión no confirmada.*Respaldo:"):
            self.dry(responses=[self.state, None, None])
        self.assertEqual(self.unit.read_text("utf-8"), self.old)
        self.assertEqual(self.data.read_bytes(), self.original)
        self.assertEqual(len(self.saved()), 1)

"""Pruebas del arranque sin instalar servicios en la cuenta que ejecuta la batería."""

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

"""Casos de arranque, apagado y salida para el corte de auditoría."""
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from nucleo import Lab, clean_model_output


class Corte(unittest.TestCase):
    def test_ejemplo_tecnico_no_pausa_y_valor_sigue_bloqueado(self):
        self.assertIn("ejemplo sin valor", clean_model_output("Usa token=<TOKEN> para el ejemplo", 100))
        with self.assertRaises(ValueError):
            clean_model_output("token=valor-ficticio-de-prueba", 100)

    def test_apagado_espera_al_worker(self):
        with tempfile.TemporaryDirectory() as d:
            lab = Lab(Path(d) / "a.json", object())
            entered, release, stopped = (threading.Event() for _ in range(3))
            def run():
                entered.set()
                release.wait(3)
                return True
            with patch.object(lab, "tick", side_effect=run):
                lab.start()
                try:
                    self.assertTrue(entered.wait(3))
                    closer = threading.Thread(target=lambda: (lab.shutdown(), stopped.set()))
                    closer.start()
                    self.assertFalse(stopped.wait(.1))
                finally:
                    release.set()
                    lab.shutdown()
                self.assertTrue(stopped.wait(3))
                closer.join(3)

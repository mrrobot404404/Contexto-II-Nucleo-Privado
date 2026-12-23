import tempfile
import unittest
from pathlib import Path
from conocimiento_motos import Knowledge


class TestKnowledge(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.k = self.enterContext(Knowledge(Path(folder.name) / "kb.sqlite3"))
        self.k.seed()
        self.k.seed()

    def test_seed_is_conservative(self):
        self.assertEqual(self.k.lookup(" ACUMULÁDOR ")["matches"][0]["id"], "bateria")
        self.assertEqual(self.k.lookup("sprocket")["status"], "ambiguous")
        self.assertEqual(self.k.lookup("sprocket FT 150")["status"], "unknown")
        self.assertEqual(self.k.fitments("bateria", "FT 150"), [])
        self.assertEqual(self.k.lookup("0007")["status"], "unknown")

    def test_promotion_is_scoped(self):
        pending = self.k.propose("inventario", "pieza de señal", "bateria", "criterio ficticio")
        self.assertEqual(self.k.lookup("pieza de señal", "inventario")["status"], "unknown")
        with self.assertRaises(ValueError):
            self.k.promote(pending, "marketing", approval_source="revisión ficticia")
        self.k.promote(pending, "inventario", approval_source="revisión ficticia")
        self.assertEqual(self.k.lookup("pieza de señal", "marketing")["status"], "unknown")
        self.assertEqual(self.k.lookup("pieza de señal", "inventario")["status"], "matched")
        pending = self.k.propose("inventario", "etiqueta de ejemplo", "bateria", "criterio ficticio")
        with self.assertRaises(ValueError):
            self.k.promote(pending, "inventario", shared=True, approval_source="revisión ficticia")
        self.k.promote(pending, "inventario", shared=True, shared_term="término neutro",
                       approval_source="revisión ficticia")
        self.assertEqual(self.k.lookup("etiqueta de ejemplo", "marketing")["status"], "unknown")
        self.assertEqual(self.k.lookup("término neutro", "marketing")["status"], "matched")

    def test_evidence_does_not_create_alias(self):
        self.k.record_relation("pinon_transmision", "confundido_con", "engrane_arranque", "ficticio")
        self.assertEqual(self.k.relations("pinon_transmision")[0]["dst"], "engrane_arranque")
        self.assertEqual(self.k.lookup("engrane de arranque")["matches"][0]["id"], "engrane_arranque")
        self.k.record_fitment("pinon_transmision", "modelo ficticio", 2022, 2024, "variante a", "ficticio", "demo")
        self.assertEqual(self.k.fitments("pinon_transmision", "modelo ficticio", 2023), [])
        self.assertEqual(self.k.fitments("pinon_transmision", "modelo ficticio", 2021, "demo"), [])
        self.assertEqual(self.k.fitments("pinon_transmision", "modelo ficticio", 2023, "demo")[0]["variant"], "variante a")


    def test_exact_equivalences_have_scope_and_taxonomy(self):
        self.assertEqual(self.k.equivalences("0007"), [])
        with self.assertRaises(ValueError):
            self.k.record_equivalence("0007","A-08","frenos","pastillas","ficticio")
        self.k.record_equivalence("0007","A-08","frenos","pastillas","ficticio",project="inventario")
        self.assertEqual(self.k.equivalences("0007","marketing"), [])
        self.assertEqual(self.k.equivalences("7","inventario"), [])
        self.assertEqual(self.k.equivalences("a-08","inventario",subfamily="discos"), [])
        self.assertEqual(self.k.equivalences("a-08","inventario")[0]["code"], "0007")
        self.k.record_equivalence("X-000","Y-000","frenos","discos","aprobación ficticia",shared=True)
        self.assertEqual(self.k.equivalences("X-000","marketing")[0]["code"], "Y-000")
        self.assertEqual(self.k.lookup("X-000")["status"], "unknown")

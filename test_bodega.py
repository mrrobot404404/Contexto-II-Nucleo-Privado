"""Aislamiento, semántica de diálogo y acuses con datos de demostración."""

import uuid
import tempfile
import unittest
from unittest.mock import patch

from movil.mesa import Mesa, DEMO, SEED


class Bodega(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.m = Mesa(temp.name)
        self.addCleanup(self.m.close)
        self.sid = str(uuid.uuid4())

    def say(self, phrase, *more, **kwargs):
        body = dict(
            op="conversar", p=DEMO, dialog=self.sid, zone="A", texts=[phrase, *more]
        )
        return self.m.call({**body, **kwargs})

    def save(self, result):
        ready = result["ready"]
        msg = dict(
            op="save",
            p=DEMO,
            id=str(uuid.uuid4()),
            action=result["action"],
            **{k: ready[k] for k in ("code", "quantity", "seq", "zone", "revision")},
        )
        return msg, self.m.call(msg)

    def select(self):
        self.say("chicotes cero cero tres")
        return self.say("el de freno de efe te ciento cincuenta")

    def test_context_and_receipt(self):
        self.assertEqual(self.say("oye tengo baterías")["familia"], "Baterías")
        self.assertEqual(self.say("chicotes de 003")["total"], 2)
        self.assertNotIn("ready", self.say("agrégale 50"))
        self.assertEqual(
            self.say("no pues que el de freno de FT150")["code"], "CH-F-003"
        )
        r = self.say("sí, agrégale cincuenta")
        self.assertEqual(r["ready"]["quantity"], 50)
        self.assertEqual(self.m.state(DEMO)["qty"], 0)
        msg, out = self.save(r)
        self.assertEqual(out["qty"], 50)
        self.assertEqual(self.m.call(msg)["qty"], 50)
        self.assertNotIn("ready", self.say("sí agrégale cincuenta"))
        self.assertEqual(self.say("oye y ahora tengo de 02")["code"], "CH-F-002")
        self.assertEqual(self.m.state(DEMO)["qty"], 50)
        self.assertEqual(self.m.state(SEED)["qty"], 0)

    def test_quantity_and_doubt(self):
        self.select()
        self.assertIn("Confirmas", self.say("50")["say"])
        self.assertEqual(self.say("sí")["ready"]["quantity"], 50)
        self.select()
        self.assertNotIn("ready", self.say("sí agrégale 60", doubt=True))
        self.assertNotIn("ready", self.say("no"))
        self.assertNotIn("ready", self.say("sí"))
        self.select()
        self.assertNotIn("ready", self.say("sí agrégale 50", "sí agrégale 15"))
        self.assertNotIn("ready", self.say("menos siete"))
        self.assertNotIn("ready", self.say("1.5"))
        self.assertNotIn("ready", self.say("sí agrégale 4", strict=True))
        self.assertEqual(self.say("confirmar")["ready"]["quantity"], 4)

    def test_family_no_bulk(self):
        for t in (
            "chicotes",
            "agrégale 50",
            "chicotes de 003",
            "todos",
            "sí agrégale 50",
            "todas las baterías",
            "50",
        ):
            self.assertNotIn("ready", self.say(t))
        self.assertEqual(self.m.state(DEMO)["qty"], 0)

    def test_option_and_cancel(self):
        self.say("tengo chicotes del 003")
        self.assertEqual(self.say("opción dos")["code"], "CH-F-003")
        self.assertNotIn("ready", self.say("cancelar"))
        self.assertNotIn("ready", self.say("sí agrégale 50"))
        self.assertEqual(self.say("espejo de 003")["code"], "ESP-003")
        self.assertTrue(self.say("pausa")["stop"])
        self.assertNotIn("ready", self.say("sí agrégale 50"))

    def test_zone_revision_and_other_session(self):
        self.select()
        self.assertNotIn("ready", self.say("sí agrégale 50", dialog=str(uuid.uuid4())))
        self.assertNotIn("ready", self.say("sí agrégale 50", zone="B"))
        self.assertNotIn("ready", self.say("sí agrégale 50"))
        self.select()
        with self.m.db:
            self.m.db.execute("update projects set revision='rev2' where id=?", (DEMO,))
        self.assertNotIn("ready", self.say("sí agrégale 50"))
        self.select()
        self.assertNotIn("ready", self.say("sí agrégale 50", p=SEED))

    def test_expiry_and_bound(self):
        self.select()
        for s in self.m._bodega.values():
            s["at"] -= 241
        self.assertNotIn("ready", self.say("sí agrégale 50"))
        for _ in range(38):
            self.say("chicotes", dialog=str(uuid.uuid4()))
        self.assertLessEqual(len(self.m._bodega), 32)

    def test_repeat_concurrent(self):
        self.select()
        self.save(self.say("sí, agrega 50"))
        self.select()
        self.assertIn("Sumar", self.say("sí agrégale 5")["say"])
        self.assertNotIn("ready", self.say("sí"))
        r = self.say("sumar")
        self.assertEqual(r["action"], "Sumar")
        self.select()
        self.say("sí agrégale 10")
        self.assertEqual(self.save(r)[1]["qty"], 55)
        self.assertNotIn("ready", self.say("corregir"))
        self.select()
        self.say("sí agrégale 11")
        self.assertEqual(self.save(self.say("corregir"))[1]["qty"], 11)

    def test_no_match_and_fragments(self):
        with self.m.db:
            self.m.db.executemany(
                "insert into products values (?,?,?)",
                [
                    (DEMO, "B031IT02001NC", "CHICOTE DE ACELERATOR FT150"),
                    (DEMO, "B032IT00101NC", "CHICOTE DE FRENO DEL FT125"),
                    (DEMO, "B039IT00100NC", "ABRAZADERA DE CHICOTE DE FRENO FT125"),
                ],
            )
        self.assertEqual(self.say("chicotes de 001")["total"], 2)
        self.assertEqual(self.say("de freno FT125")["code"], "B032IT00101NC")
        self.assertNotIn("ready", self.say("ahora termina en 001"))
        self.assertNotIn("code", self.say("chicote que termina en 001"))
        self.assertEqual(
            self.say("chicotes de acelerador de 02001")["code"], "B031IT02001NC"
        )
        self.assertNotIn("code", self.say("chicote 999999"))
        self.assertNotIn("ready", self.say("sí agrégale 15"))

    def test_ai_suggestion_never_selects(self):
        self.say("chicotes de 003")
        with patch(
            "movil.busqueda_contexto.rerank",
            side_effect=lambda m, t, items, **kw: items[::-1],
        ) as model:
            answer = self.say("ayúdame a elegir el que sirve para detener la moto")
            self.assertIn("opción 2", answer["say"])
            self.assertNotIn("code", answer)
            self.assertEqual(len(model.call_args.args[2]), 2)
            self.assertNotIn("ready", self.say("sí agrégale 50"))
            self.assertEqual(self.say("opción dos")["code"], "CH-F-003")
        self.assertEqual(self.m.state(DEMO)["qty"], 0)

    def test_bad_inputs(self):
        for payload in [
            dict(texts=[]),
            dict(dialog="a"),
            dict(zone="a" * 51),
            dict(texts=[2]),
            dict(instanceId="otra"),
        ]:
            with self.assertRaises(ValueError):
                self.say("test", **payload)


if __name__ == "__main__":
    unittest.main()

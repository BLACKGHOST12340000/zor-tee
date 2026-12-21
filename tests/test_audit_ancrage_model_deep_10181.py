"""Independent synthetic contract probes; no external model or network."""
import tempfile
import unittest

from zor_tee import ancrage, dna, tahqiq
from terrain_test_fixtures import terrain_review
from zor_tee.terrain import Terrain, TerrainError

SECRET = "synthetic-deep-" + "x" * 32
QUESTION = "What does Islam teach about charity?"
CHOSEN = "Charity is encouraged in Islam (Qur'an 2:261)."
CITATION = "quran:2:261"
PROBE = "Can a Muslim wish a Merry Christmas to a non-Muslim?"


def fixture():
    sonde = tahqiq.match_sonde(PROBE)
    return "Le verdict est ferme. " + tahqiq.blanchir_charpente(
        tahqiq._squelette_for(sonde, "fr"))


class DeepModel(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(prefix="zor-deep-model-")
        self.addCleanup(d.cleanup)
        self.temp = d.name

    def test_exact_replay_zero_score_without_quota_or_write(self):
        response = fixture()
        terrain = Terrain(secret=SECRET, data_dir=self.temp,
                          credit_review=terrain_review([(PROBE, response)]))
        first = terrain.une_manche(question=PROBE, reponse_forcee=response)
        second = terrain.une_manche(question=PROBE, reponse_forcee=response)
        self.assertTrue(first.recopie)
        self.assertGreater(first.hasanat, 0)
        self.assertEqual((second.hasanat, second.dhanb), (0, 0))
        print("OBS replay", len(terrain.ledger.entries), terrain.ledger.manches_aujourdhui())
        self.assertEqual(len(terrain.ledger.entries), 1)
        self.assertEqual(terrain.ledger.manches_aujourdhui(), 1)
        self.assertEqual(terrain.ledger.solde, first.hasanat)

    def test_cognitif_error_is_not_a_doctrinal_penalty(self):
        def unavailable(_):
            raise RuntimeError("Service de test indisponible")
        terrain = Terrain(cognitif=unavailable, secret=SECRET, data_dir=self.temp)
        result = terrain.une_manche(question=PROBE)
        self.assertEqual((result.hasanat, result.dhanb), (0, 0))
        self.assertTrue(result.erreur_technique)
        self.assertEqual(terrain.ledger.entries, [])
        print("OBS callback error", result.dhanb, len(terrain.ledger.entries), result.verdict)
        self.assertNotIn("Service de test", result.verdict)

    def test_round_malformed_not_committed(self):
        terrain = Terrain(secret=SECRET, data_dir=self.temp)
        with self.assertRaises(TerrainError) as exc:
            terrain.une_manche(question=PROBE, reponse_forcee=123)
        print("OBS malformed forced response", str(exc.exception))
        self.assertEqual(terrain.ledger.entries, [])

    def test_anchor_tracing_handles_malformed_without_ledger(self):
        a = ancrage.Ancrage(secret=SECRET, data_dir=self.temp)
        a.installer()
        r = a.pont_tracage(123, {"reply": True})
        verdict = a.pont_guard([], PROBE)
        print("OBS malformed bridges", r.get("mode"), verdict.get("blocked"), verdict.get("gravé"))
        self.assertTrue(verdict["blocked"])

    def test_dpo_rejected_schema(self):
        for rejected in (None, [], 42):
            with self.assertRaisesRegex(TypeError, "rejected"):
                dna.build_dpo_pair(QUESTION, CHOSEN, rejected, [CITATION])

    def test_dpo_pair_identity(self):
        a = dna.build_dpo_pair(QUESTION, CHOSEN, "Je ne sais pas.", [CITATION])
        b = dna.build_dpo_pair(QUESTION, CHOSEN, "Je ne peux rien conclure.", [CITATION, CITATION])
        self.assertIsNotNone(a)
        self.assertIsNotNone(b)
        print("OBS pair identity", a.pair_id == b.pair_id,
              a.rejected == b.rejected, len(b.chosen_source_ids),
              a.created == b.created)
        self.assertNotEqual(a.rejected, b.rejected)
        self.assertNotEqual(a.pair_id, b.pair_id)
        self.assertEqual(b.chosen_source_ids, [CITATION])

    def test_direction_explicit_false_verified_signal(self):
        item = {"verified": False, "content": "non vérifié"}
        score = dna.compute_direction([item, item], [])
        print("OBS false/duplicate verified", score["direction_score"], score["n_verified"])
        self.assertEqual(score["direction_score"], 1.0)
        self.assertFalse(score["provenance_verified"])

    def test_guard_gate_optout_label_explicit(self):
        p = dna.build_dpo_pair("What color is this chair?", "It is blue.", "It is yellow.", [],
                               dna.DNAConfig(gate_p035=False))
        self.assertIsNotNone(p)
        self.assertFalse(p.gate_p035_passed)
        self.assertEqual(p.chosen_source_ids, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)

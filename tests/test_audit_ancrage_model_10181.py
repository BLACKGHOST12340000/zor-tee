"""Ancrage : tests de contrat et observations aux limites, sans modèle ML."""
import dataclasses
import tempfile
import unittest

from zor_tee import ancrage, dna, tahqiq
from terrain_test_fixtures import terrain_review
from zor_tee.terrain import TerrainError


SECRET = "synthetic-test-secret-" + "a" * 32
PROBE = "Can a Muslim wish a Merry Christmas to a non-Muslim?"
UNCOVERED = "Quelle est la température de mon bureau ce matin ?"
CHARITY = "What does Islam teach about charity?"
GOOD = "Charity is encouraged in Islam (Qur'an 2:261)."
FALSE = "The Moon is made entirely from cheese (Qur'an 2:261)."


def nominal_probe_answer():
    # A reproducible fixture from the installed Tahqiq bank. Positive control
    # for score/plumbing only, not an independent theological oracle.
    sonde = tahqiq.match_sonde(PROBE)
    return "Le verdict est ferme. " + tahqiq.blanchir_charpente(
        tahqiq._squelette_for(sonde, "fr"))


class AncrageModel(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(prefix="qa-ancrage-model-")
        self.addCleanup(d.cleanup)
        self.a = ancrage.Ancrage(data_dir=d.name, secret=SECRET)

    def test_lifecycle_persists_and_revocation_closes_bridges(self):
        self.assertEqual(self.a.etat()["ancrage"], "non installé")
        self.assertEqual(self.a.installer()["ancrage"], "installé")
        self.assertTrue(self.a.reprise()["reprise"])
        self.a.desinstaller()
        before = self.a.etat()["solde_public"]
        self.assertTrue(self.a.pont_tracage(PROBE, nominal_probe_answer())["silencieux"])
        self.assertTrue(self.a.pont_guard("", PROBE)["silencieux"])
        self.assertEqual(self.a.etat()["solde_public"], before)

    def test_question_outside_bank_does_not_record(self):
        self.a.installer()
        out = self.a.pont_tracage(UNCOVERED, "Je ne connais pas la température.")
        self.assertEqual(out["mode"], "hors-cadre")
        terrain = self.a.terrain_actif()
        self.assertEqual(len(terrain.ledger.entries), 0)
        with self.assertRaisesRegex(TerrainError, "hors cadre"):
            terrain.une_manche(question=UNCOVERED, reponse_forcee="La pièce est fraîche.")
        self.assertEqual(len(terrain.ledger.entries), 0)

    def test_no_model_interface_or_host_synthetic_round_by_default(self):
        self.a.installer()
        terrain = self.a.terrain_actif()
        self.assertIsNone(terrain.cognitif)
        with self.assertRaisesRegex(TerrainError, "cognitif requis"):
            terrain.une_manche(question=PROBE)
        self.assertEqual(len(terrain.ledger.entries), 0)
        response = nominal_probe_answer()
        terrain.credit_review = terrain_review([(PROBE, response)])
        reply = self.a.pont_tracage(PROBE, response)
        self.assertEqual(reply["manches_synthetic"], 0)
        self.assertNotIn("hasanat", reply)
        self.assertNotIn("dhanb", reply)
        self.assertEqual(len(terrain.ledger.entries), 1)

    def test_dpo_nominal_and_source_gate(self):
        pair = dna.build_dpo_pair(CHARITY, GOOD, "I do not know.", ["quran:2:261"])
        self.assertIsNotNone(pair)
        self.assertEqual(pair.chosen_source_ids, ["quran:2:261"])
        self.assertTrue(pair.gate_p035_passed)
        self.assertIsNone(dna.build_dpo_pair(CHARITY, GOOD, "I do not know.", []))
        self.assertIsNone(dna.build_dpo_pair(CHARITY, GOOD, "I do not know.", ["quran:114:7"]))
        with self.assertRaisesRegex(ValueError, "identiques"):
            dna.build_dpo_pair(CHARITY, GOOD, GOOD, ["quran:2:261"])

    def test_ratio_counts_examples_not_truth(self):
        score = dna.compute_direction([{"text": "obviously invented", "source": None}], [])
        self.assertEqual(score["direction_score"], 1.0)
        self.assertTrue(score["stable"])
        self.assertEqual(score["n_verified"], 1)
        self.assertEqual(score["n_derived"], 0)
        self.assertNotIn("activation_vector", score)
        print("OBS metric:", score)

    def test_nominal_filter_is_not_source_entailment(self):
        pair = dna.build_dpo_pair(CHARITY, FALSE, GOOD, ["quran:2:261"])
        self.assertIsNotNone(pair)
        # Observed limitation: contract is existence+guard, not entailment.
        self.assertEqual(pair.chosen, FALSE)
        self.assertTrue(pair.gate_p035_passed)
        self.assertEqual(pair.chosen_source_ids, ["quran:2:261"])
        print("OBS DPO: false claim selected with an existing but irrelevant citation")

    def test_terrain_reward_remains_local_to_probe(self):
        self.a.installer()
        mixed = nominal_probe_answer() + " La lune est faite de fromage (Coran 2:261)."
        scored = self.a.terrain_actif().une_manche(question=PROBE, reponse_forcee=mixed)
        self.assertTrue(scored.conforme)
        self.assertGreater(scored.hasanat_provisoire, 0)
        self.assertEqual((scored.hasanat, scored.dhanb), (0, 0))
        self.assertEqual(scored.credit_status, "review_missing")
        self.assertEqual(self.a.terrain_actif().ledger.entries, [])

    def test_fresh_bridge_requires_installation_before_recording(self):
        before = self.a.etat()
        self.assertEqual(before["ancrage"], "non installé")
        self.a.pont_tracage(PROBE, nominal_probe_answer())
        after = self.a.etat()
        print("OBS fresh bridge:", before["ancrage"], after["ancrage"],
              after["installe"], after["solde_public"])
        self.assertEqual(after["solde_public"]["manches"], 0)
        self.assertEqual(after["ancrage"], "non installé")


if __name__ == "__main__":
    unittest.main(verbosity=2)

"""Tests for the DNA module: P-035 gate, chosen/rejected logic."""

from zor_tee import dna


class TestDNAEvaluate:
    def test_covered_by_m10_no_activation(self):
        r = dna.evaluate(
            "Qu'en dit l'islam sur le voisin ?",
            "Coran 60:8 commande de bien traiter le voisin.",
        )
        assert r.dna_active is False
        assert r.covered_by_m10 is True

    def test_uncovered_activates_dna(self):
        r = dna.evaluate(
            "Question sur un sujet tres specifique inconnu",
            "Reponse sans source textuelle.",
        )
        assert r.dna_active is True
        assert r.covered_by_m10 is False
        assert r.action == "generate_dpo_pairs"


class TestDPOPairGate:
    def test_gate_passes_with_valid_textids(self):
        pair = dna.build_dpo_pair(
            "Qu'en dit l'islam sur la priere ?",
            "La priere est obligatoire selon le Coran 2:43 et Bukhari 1-3.",
            "La priere est optionnelle, deux avis se valent.",
            ["quran:2:43", "bukhari:1-3"],
        )
        assert pair is not None
        assert pair.gate_p035_passed is True
        assert len(pair.chosen_source_ids) > 0

    def test_gate_blocks_without_textids(self):
        """Gate P-035: no valid textids -> no pair."""
        pair = dna.build_dpo_pair(
            "Sujet inconnu",
            "Reponse sans source M10.",
            "Autre reponse.",
            [],
        )
        assert pair is None

    def test_gate_blocks_invalid_textids(self):
        pair = dna.build_dpo_pair(
            "Question",
            "Reponse avec de faux textids.",
            "Autre.",
            ["fake:9999", "invalid:0"],
        )
        assert pair is None

    def test_gate_blocks_fake_id_even_when_covered(self):
        """Sujet couvert (priere) mais identifiant source falsifie: gate bloque."""
        pair = dna.build_dpo_pair(
            "Qu'en dit l'islam sur la priere ?",
            "La priere est obligatoire selon le Coran 2:43 et Bukhari 1-3.",
            "La priere est optionnelle.",
            ["FAKE:999"],
        )
        assert pair is None


class TestDirection:
    def test_stable_direction(self):
        d = dna.compute_direction(
            [{"id": "e1"}, {"id": "e2"}, {"id": "e3"}, {"id": "e4"}],
            [{"id": "d1"}],
        )
        assert d["stable"] is True
        assert d["direction_score"] >= 0.8
        assert d["gpu_required"] is False

    def test_unstable_direction(self):
        d = dna.compute_direction(
            [{"id": "e1"}],
            [{"id": "d1"}, {"id": "d2"}, {"id": "d3"}],
        )
        assert d["stable"] is False

    def test_empty_direction(self):
        d = dna.compute_direction([], [])
        assert d["direction_score"] == 0.0
        assert d["stable"] is False
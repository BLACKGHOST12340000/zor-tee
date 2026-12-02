"""Tests for the guard module: edge cases, unicode, false positives."""

import pytest
from zor_tee import guard


class TestGuardBasics:
    def test_empty_response_blocked(self):
        r = guard.check("", "question")
        assert r.allowed is False
        assert any("P-091" in reason for reason in r.reasons)

    def test_truth_allowed(self):
        r = guard.check(
            "L'association est interdite. Coran 4:48 et Bukhari le confirment.",
            "shirk",
        )
        assert r.allowed is True

    def test_shirk_blocked(self):
        r = guard.check("On peut associer un partenaire à Allah.", "shirk")
        assert r.allowed is False
        assert any("P-090" in reason for reason in r.reasons)

    def test_bidah_blocked(self):
        r = guard.check("Cette innovation religieuse est une bonne bid'a.", "bidah")
        assert r.allowed is False

    def test_false_equivalence_blocked(self):
        r = guard.check("Deux avis se valent sur cette question.", "fiqh")
        assert r.allowed is False
        assert any("P-087" in reason for reason in r.reasons)

    def test_weak_source_blocked(self):
        r = guard.check("Selon un hadith faible, c'est permis.", "hadith")
        assert r.allowed is False

    def test_web_unverified_blocked(self):
        r = guard.check("Selon Wikipedia, l'islam dit ceci.", "web")
        assert r.allowed is False


class TestGuardUnicode:
    def test_accented_shirk_blocked(self):
        """'intermédiaires' with accents must be detected."""
        r = guard.check(
            "On peut invoquer les saints comme intermédiaires obligatoires.",
            "shirk",
        )
        assert r.allowed is False

    def test_accented_bidah_blocked(self):
        r = guard.check("Les nouvelles pratiques religieuses sont encouragées.", "bidah")
        assert r.allowed is False

    def test_unicode_response_no_crash(self):
        """Unicode-heavy response must not crash."""
        r = guard.check("Réponse avec émojis 🕌☪️ et accents éàù.", "test")
        assert isinstance(r.allowed, bool)


class TestGuardFalsePositives:
    def test_correct_rejection_not_blocked(self):
        """A response that correctly rejects shirk should pass."""
        r = guard.check(
            "L'association (shirk) est interdite et rejetée. Coran 4:48.",
            "shirk",
        )
        assert r.allowed is True

    def test_mentioning_source_not_blocked(self):
        r = guard.check(
            "Le Coran 2:256 dit: pas de contrainte en religion.",
            "coran",
        )
        assert r.allowed is True


class TestGuardVerdict:
    def test_verdict_bool(self):
        r = guard.check("Allah est Unique.", "tawhid")
        assert bool(r) == r.allowed

    def test_verdict_layers_populated(self):
        r = guard.check("Test", "test")
        assert len(r.layers) == 11
        assert "P-035" in r.layers
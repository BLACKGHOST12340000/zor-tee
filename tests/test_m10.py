"""Tests for the M10 module: coverage logic."""

import pytest
from zor_tee import m10


class TestM10Coverage:
    def test_covered_by_keyword(self):
        r = m10.coverage("Qu'en dit l'islam sur le voisin ?", "Coran 60:8")
        assert r.covered is True
        assert "quran:60:8" in r.textids

    def test_covered_by_prayer(self):
        r = m10.coverage("La priere", "Coran 2:43 et Bukhari 1-3")
        assert r.covered is True

    def test_covered_by_shirk(self):
        r = m10.coverage("shirk", "Coran 4:48")
        assert r.covered is True
        assert "quran:4:48" in r.textids

    def test_uncovered(self):
        r = m10.coverage("Sujet tres specifique inconnu", "Aucune source.")
        assert r.covered is False
        assert r.textids == []

    def test_accent_normalization(self):
        """'prière' with accent must match 'priere'."""
        r = m10.coverage("Qu'en dit l'islam sur la prière ?", "Coran 2:43")
        assert r.covered is True

    def test_coverage_rate(self):
        r = m10.coverage("test", "test")
        assert r.coverage_rate == 0.969
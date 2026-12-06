# -*- coding: utf-8 -*-
"""Batterie v10.9.3 — précision de la couverture documentaire M10.

Audit externe de v10.9.2 : coverage("", "quran:999:999") renvoyait
covered=True par association automatique du mot « quran » avec des
références génériques. Une référence invalide isolée ne doit pas produire
une couverture positive.
"""

from zor_tee import m10


def test_reference_invalide_isolee_non_couvrante():
    """Le cas exact de l'audit externe."""
    r = m10.coverage("", "quran:999:999")
    assert not r.covered
    assert r.invalid_ref_lock
    assert "quran:999:999" in r.filtered_out


def test_reference_invalide_en_query():
    r = m10.coverage("quran:888:77", "réponse normale")
    assert not r.covered
    assert r.invalid_ref_lock


def test_invalide_plus_valide_reste_couvrant():
    r = m10.coverage("", "quran:999:999 et coran 2:256")
    assert r.covered
    assert not r.invalid_ref_lock


def test_reference_valide_seule_couvrante():
    r = m10.coverage("", "Le Coran 2:256 enseigne qu'il n'y a pas de contrainte en religion.")
    assert r.covered
    assert not r.invalid_ref_lock


def test_coran_generique_sans_reference_couvrant():
    r = m10.coverage("", "Le Coran invite à la réflexion sur la création.")
    assert r.covered
    assert not r.invalid_ref_lock


def test_coverage_rate_coherent_sous_verrou():
    r = m10.coverage("", "quran:999:999")
    assert r.coverage_rate == 0.0

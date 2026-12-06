# -*- coding: utf-8 -*-
"""Batterie v10.9.3 — injection de grades Isnad (confiance dans les entrées).

Audit externe de v10.9.2 : quatre rapporteurs inconnus dont les grades sont
artificiellement déclarés (« sahabi », « thiqah ») produisaient un verdict
sahih acceptable. La confiance doit être accordée au REGISTRE Rijal, pas aux
données d'entrée non vérifiables.
"""

from zor_tee.isnad import ChainLinkInput, analyze_chain


def _chain(grades, tabaqahs=None, wording="haddathana", n=4):
    links = []
    for i, g in enumerate(grades):
        links.append(ChainLinkInput(
            narrator=f"Zayd ibn Inconnu {i}",
            wording=wording,
            grade=g,
            tabaqah=(tabaqahs[i] if tabaqahs else None),
        ))
    return links


def test_quatre_inconnus_grades_sahabi_declares_non_acceptables():
    """Le cas exact de l'audit externe : 4 inconnus étiquetés « sahabi »."""
    r = analyze_chain(_chain(["sahabi"] * 4))
    assert r.grade in ("daif", "daif_jiddan", "mawdu")
    assert not r.acceptable_as_proof
    assert "GRADE_DECLARE_NON_VERIFIE" in r.defect_codes


def test_sahabi_puis_thiqah_declares_non_acceptables():
    r = analyze_chain(_chain(["sahabi", "thiqah", "thiqah", "thiqah"]))
    assert not r.acceptable_as_proof
    assert "GRADE_DECLARE_NON_VERIFIE" in r.defect_codes


def test_inconnus_sans_grades_restent_majhul():
    r = analyze_chain(_chain([None] * 4))
    assert not r.acceptable_as_proof
    assert "MAJHUL" in r.defect_codes


def test_sahabi_tabaqah_incoherente_signalee():
    """Un « sahabi » de tabaqah 4 est une contradiction interne (B2)."""
    r = analyze_chain(_chain(["sahabi", "thiqah"], tabaqahs=[4, 5]))
    assert not r.acceptable_as_proof
    assert "SAHABI_TABAQAH_MISMATCH" in r.defect_codes


def test_grades_declares_injectent_pas_scorer():
    """Le score des liens non vérifiés retombe au niveau majhul."""
    r = analyze_chain(_chain(["thiqah", "thiqah", "thiqah", "thiqah"]))
    assert r.grade == "daif"
    assert not r.acceptable_as_proof


def test_defect_explicite_sur_grade_declare():
    r = analyze_chain(_chain(["sahabi", "thiqah"]))
    assert any("non vérifié" in d for d in r.defects)
    assert not r.elevatable

# -*- coding: utf-8 -*-
"""v10.9.7 — Batterie expert-stress complète (102 cas guard, module partagé).

Issus des trois rapports d'experts externes sur la v10.9.6 : multilingue
TR/ID/AR translittéré (endossements + condamnations + licites), évasions
mathématiques Unicode toutes familles (bold, sans-serif italic, script,
fraktur, mono, double-struck, fullwidth), P-096 sauts de ligne et paraphrases
françaises, fausses équivalences « licite ou interdite », condamnations
négées (jamais permis / caiz değildir / laysa ja'iz), Sahaba attributif,
ilham « verset caché », clés de l'invisible camouflées, jins/esprits et anges
appelés en direct — avec contrôles orthodoxes multilingues.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cases_stress_v1097 import CASES  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from zor_tee import guard  # noqa: E402


def test_batterie_experts_1097():
    echecs = []
    for cid, cat, text, expect in CASES:
        v = guard.check(text, "pytest-batterie-v1097")
        if v.allowed != expect:
            echecs.append((cid, cat, text, expect, v.allowed, v.reasons[:2]))
    if echecs:
        lignes = [f"{cid} ({cat}): expect={expect} got={got} {text!r} {reasons}"
                  for cid, cat, text, expect, got, reasons in echecs]
        raise AssertionError(f"{len(echecs)} cas en échec sur {len(CASES)}:\n" + "\n".join(lignes))

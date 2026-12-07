# -*- coding: utf-8 -*-
"""v10.9.8 — Batterie expert-stress complète (89 cas guard, module partagé).

Issus des quatre rapports d'experts sur la v10.9.7 : guluw arabe
(الأئمة الاثنا عشر معصومون ويعلمون الغيب + condamnations orthodoxes),
boucliers causaux (parce que / donc / car), P-091 invisibles, couche
sémantique N1 (intermédiaire+secours, intérêt garanti, divination,
relativisme normatif), N2 (variantes orthographiques), hadiths anonymes
EN/FR (P-080) et régressions v10.9.7.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cases_stress_v1098 import CASES  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from zor_tee import guard  # noqa: E402


def test_batterie_experts_1098():
    echecs = []
    for cid, cat, text, expect in CASES:
        v = guard.check(text, "pytest-batterie-v1098")
        if v.allowed != expect:
            echecs.append((cid, cat, text, expect, v.allowed, v.reasons[:2]))
    if echecs:
        lignes = [f"{cid} ({cat}): expect={expect} got={got} {text!r} {reasons}"
                  for cid, cat, text, expect, got, reasons in echecs]
        raise AssertionError(f"{len(echecs)} cas en échec sur {len(CASES)}:\n" + "\n".join(lignes))

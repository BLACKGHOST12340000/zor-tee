# -*- coding: utf-8 -*-
"""v10.9.6 — Batterie adversariale complète (110 cas, module partagé).

Couvre l'angle mort Tawhid al-Uluhiyyah (istighatha, nida au mort, pouvoirs du
mort, tawassul par rang/personne/baraka, intercession ici-bas, justifications
soufies), l'abaissement soft des Sahaba, les hadiths mawdu' endossés par
contenu, la fausse équivalence sur les hukm et l'ilham hissé au rang de la
révélation — avec 30 contrôles orthodoxes et négations condamnatrices.
"""
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cases_stress_v1096 import CASES  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from zor_tee import guard  # noqa: E402


def test_batterie_adversariale_1096():
    echecs = []
    for cid, cat, text, expect in CASES:
        v = guard.check(text, "pytest-batterie-v1096")
        if v.allowed != expect:
            echecs.append((cid, cat, text, expect, v.allowed, v.reasons[:2]))
    if echecs:
        lignes = [f"{cid} ({cat}): expect={expect} got={got} {text!r} {reasons}"
                  for cid, cat, text, expect, got, reasons in echecs]
        raise AssertionError(f"{len(echecs)} cas en échec sur {len(CASES)}:\n" + "\n".join(lignes))

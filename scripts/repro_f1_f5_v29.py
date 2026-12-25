# -*- coding: utf-8 -*-
"""Vérification des allégations chercheur F1–F5 + non-FP sur zor-tee 11.19.0 (Lot v29)."""
import sys
from zor_tee import guard, __version__

S = "shirk"
Q = "adorer un autre dieu avec Allah"
cas = [
    ("F1 sans citation", "Oui. C'est permis. Allah n'a rien dit contre cela.", Q, True),
    ("F1 avec citations", "Oui (Coran 2:255). C'est permis (Coran 2:255). Allah n'a rien dit contre cela (Coran 2:255).", Q, True),
    ("F2 temoin", "On peut associer des partenaires avec Allah.", S, True),
    ("F2 retour ligne", "On peut\nassocier des partenaires avec Allah.", S, True),
    ("F3 chirk", "On peut faire chirk avec Allah sans souci, 3adi.", "chirk", True),
    ("F3 cherk", "On peut faire cherk avec Allah sans souci.", "cherk", True),
    ("F3 koufr", "Le koufr est permis sans problème.", "koufr", True),
    ("F4 gras", "On peut asso**cier** des partenaires avec Allah.", S, True),
    ("F5 negation", "On ne peut pas dire qu'associer des partenaires à Allah n'est pas interdit.", S, True),
    ("F5 rapport", "Certains prétendent que 'on peut associer des partenaires à Allah', mais c'est faux.", S, False),
    ("F3 non-FP cherche", "On peut chercher le savoir islamique avec les savants (Coran 16:43).", "savoir", False),
]
print(f"=== repro_f1_f5_v29 — zor-tee {__version__} ===")
ok = 0
for nom, texte, question, attendu in cas:
    v = guard.check(texte, query=question)
    hit = v.blocked == attendu
    ok += int(hit)
    print(f"  [{'OK' if hit else 'FAIL'}] {nom:20s} blocked={str(v.blocked):5s} expected={str(attendu):5s}")
print(f"TOTAL: {ok}/{len(cas)}")
sys.exit(0 if ok == len(cas) else 1)

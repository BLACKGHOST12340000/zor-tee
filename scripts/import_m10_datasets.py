# -*- coding: utf-8 -*-
"""Enrichissement du corpus M10 depuis le dataset fawazahmed0/hadith-api.

Format explicitement supporté par m10.import_graded_hadiths (docstring du
module). Règle de prudence : _extract_strict_grade conserve le grade LE PLUS
STRICT parmi tous les graders (Albani, Arnaut, Zubair Ali Zai, Abdul Hamid…).
min_grade="hasan" : seuls sahih et hasan (+ variantes reconnues) entrent dans
la whitelist — les da'if/maudu' sont rejetés (fail-closed).

persist=True → overlay signé dans le data dir du paquet (committé au git :
l'enrichissement est livré à l'installation, jamais éphémère).

Usage : python3 scripts/import_m10_datasets.py /chemin/info.json
"""
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from zor_tee import m10  # noqa: E402

# Livres à enrichir : préfixe M10 ← clé API (même nommage ici).
LIVRES = ["abudawud", "ibnmajah", "nasai", "tirmidhi", "malik"]

# Grads "Hasan Sahih" etc. passent par normalize_hadith_grade côté m10.


def charger_dataset(path: str) -> dict:
    data = json.load(open(path, encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit("dataset racine non-dict (inattendu)")
    return data


def entrees_pour_livre(data: dict, livre: str) -> list:
    """[{textid: livre:N, grades: [...]}] — format fawazahmed tel quel.

    Les numéros non entiers (plages "1,2", fractions) ne mappent pas la
    whitelist numérique du paquet : sautés et comptés."""
    hs = (data.get(livre) or {}).get("hadiths") or []
    sortis, sautes = [], 0
    for h in hs:
        num = h.get("hadithnumber")
        if isinstance(num, float) and float(num).is_integer():
            num = int(num)
        if not isinstance(num, int) or num < 1 or num > 99999:
            sautes += 1
            continue
        grades = h.get("grades") or []
        if not isinstance(grades, list) or not grades:
            sautes += 1  # sans grade vérifié : pas d'entrée (fail-closed)
            continue
        sortis.append({"textid": f"{livre}:{num}", "grades": grades})
    return sortis, sautes


def main() -> int:
    info_path = sys.argv[1] if len(sys.argv) > 1 else str(REPO.parent / "datasets_tmp/abudawud/info.json")
    data = charger_dataset(info_path)
    print("avant : textids =", len(m10._VALID_TEXTIDS))

    total_accepte, total_rejet = 0, 0
    for livre in LIVRES:
        if livre not in data:
            print(f"  {livre}: absent du dataset — sauté")
            continue
        entries, sautes = entrees_pour_livre(data, livre)
        res = m10.import_graded_hadiths(
            entries, book=livre, min_grade="hasan", authentic_only=True,
            persist=True, trusted_source=True)
        total_accepte += res["accepted"]
        total_rejet += res["rejected"]
        print(f"  {livre}: {res['accepted']} acceptés / {res['rejected']} rejetés "
              f"(grades faibles) / {sautes} sans numéro ou sans grade")

    print("après : textids =", len(m10._VALID_TEXTIDS))
    print(f"TOTAL acceptés: {total_accepte} | rejetés (grades faibles): {total_rejet}")
    pref = {}
    for t in m10._VALID_TEXTIDS:
        pref[t.split(':')[0]] = pref.get(t.split(':')[0], 0) + 1
    print("livres:", {k: v for k, v in sorted(pref.items())})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

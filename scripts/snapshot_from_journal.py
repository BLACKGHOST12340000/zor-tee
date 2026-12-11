#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Snapshot du dataset de gravure mixte depuis le JOURNAL persisté — aucun
appel API. Reproduit exactement la finalisation de generer_dataset_modele.py :
paires (clés sans '_') → dataset_from_reports (miroir + invariant par ligne).
Usage : python3 scripts/snapshot_from_journal.py [journal] [sortie]
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from zor_tee import tahqiq as T  # noqa: E402

journal = ROOT / "datasets" / "gravure_mixte_c3_journal.jsonl"
sortie = ROOT / "datasets" / "gravure_mixte_c3.jsonl"
if len(sys.argv) > 1:
    journal = Path(sys.argv[1])
if len(sys.argv) > 2:
    sortie = Path(sys.argv[2])

paires = []
with journal.open(encoding="utf-8") as f:
    for ligne in f:
        ligne = ligne.strip()
        if not ligne:
            continue
        d = json.loads(ligne)
        paires.append({k: v for k, v in d.items() if not k.startswith("_")})

print(f"journal : {len(paires)} réponses")
rep = T.dataset_from_reports(paires, max_rounds=3)
sortie.write_text(rep.jsonl, encoding="utf-8")
rapport_p = sortie.with_name(sortie.stem + "_rapport.json")
rapport_p.write_text(json.dumps(rep.to_dict(), ensure_ascii=False, indent=1),
                     encoding="utf-8")
d = rep.to_dict()
print(f"dataset : {d['n_lignes']} lignes gravées | écartées : {d['n_ecartees']} "
      f"| digest : {d['digest'][:16]}…")
print(f"écrit : {sortie.name} + {rapport_p.name}")

# copie vers download/
dl = Path("/home/z/my-project/download")
dl.mkdir(exist_ok=True)
(dl / sortie.name).write_text(rep.jsonl, encoding="utf-8")
(dl / rapport_p.name).write_text(
    json.dumps(rep.to_dict(), ensure_ascii=False, indent=1), encoding="utf-8")
print(f"copié : {dl / sortie.name} + {dl / rapport_p.name}")

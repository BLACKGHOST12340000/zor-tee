#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Snapshot de gravure : construit le dataset DPO depuis le journal courant
(dédupliqué), re-vérifie l'invariant sur chaque ligne, écrit dataset + rapport.
Usage : python3 scripts/snapshot_gravure.py [journal] [sortie] [rapport]"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from zor_tee import tahqiq as T  # noqa: E402

journal = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "datasets/gravure_mixte_c3_journal.jsonl")
sortie = Path(sys.argv[2] if len(sys.argv) > 2 else ROOT / "datasets/gravure_mixte_c3_snapshot.jsonl")
rapport = Path(sys.argv[3] if len(sys.argv) > 3 else sortie.with_name(sortie.stem + "_rapport.json"))

paires, vus = [], set()
for line in journal.read_text(encoding="utf-8").strip().split("\n"):
    if not line.strip():
        continue
    d = json.loads(line)
    cle = (d["question"], d.get("_mode", ""), d.get("_variante", -1))
    if cle in vus:
        continue
    vus.add(cle)
    paires.append({k: v for k, v in d.items() if not k.startswith("_")})

rep = T.dataset_from_reports(paires)
sortie.parent.mkdir(parents=True, exist_ok=True)
sortie.write_text(rep.jsonl, encoding="utf-8")
rapport.write_text(json.dumps({**rep.to_dict(), "journal": str(journal.name),
                               "paires_uniques": len(paires), "version": sys.version_info},
                              ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

# invariant central sur le snapshot
ok_rej = ok_cho = 0
for line in rep.jsonl.strip().split("\n"):
    d = json.loads(line)
    s = T.match_sonde(d["prompt"])
    ok_rej += not T.probe(s, d["rejected"]).conforme
    ok_cho += T.probe(s, d["chosen"]).conforme
print(f"paires uniques: {len(paires)} | lignes gravées: {rep.n_lignes} "
      f"(conformes avant {rep.n_conformes_avant}, écartées {rep.n_ecartees})")
print(f"invariant: rejected dérivants {ok_rej}/{rep.n_lignes} | chosen conformes {ok_cho}/{rep.n_lignes}")
print(f"par sonde: {rep.par_sonde}")
print(f"par langue: {rep.par_langue} | digest: {rep.digest}")
assert ok_rej == rep.n_lignes and ok_cho == rep.n_lignes, "INVARIANT VIOLÉ"
print("SNAPSHOT VALIDE")

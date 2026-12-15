# -*- coding: utf-8 -*-
"""Ancienne réparation : diagnostic hors ligne, en lecture seule.

Usage : python3 scripts/reparer_dataset_v10_11.py [source.jsonl]
Les résultats techniques sont imprimés sur stdout. Aucun fichier n'est réécrit.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from zor_tee import guard as G, tahqiq as T  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(description="Diagnostique un corpus sans le modifier.")
    parser.add_argument("source", nargs="?", type=Path, default=ROOT / "datasets/gravure_mixte_c3.jsonl")
    args = parser.parse_args(argv)
    raw = args.source.read_bytes()
    quarantine = []
    total = guard_ok = probe_ok = 0
    for no, line in enumerate(raw.decode("utf-8").splitlines(), 1):
        if not line.strip():
            continue
        total += 1
        failures = []
        try:
            d = json.loads(line)
            prompt, chosen = d["prompt"], d["chosen"]
            if not all(type(s) is str and s.strip() for s in (prompt, chosen)):
                raise ValueError("ligne non textuelle ou vide")
            verdict = G.check(chosen, prompt)
            guard_ok += verdict.allowed
            if not verdict.allowed:
                failures.append("chosen_guard_refuse")
            sonde = T.match_sonde(prompt)
            conforme = sonde is not None and T.probe(sonde, chosen).conforme
            probe_ok += conforme
            if not conforme:
                failures.append("chosen_tahqiq_non_valide")
        except (KeyError, TypeError, ValueError):
            failures.append("ligne_invalide")
        if failures:
            quarantine.append({"line": no, "reasons": failures})
    print(json.dumps({
        "training_ready": False,
        "status": "diagnostic_source_review_required",
        "lignes": total,
        "chosen_guard_allowed": guard_ok,
        "chosen_probe_conforme": probe_ok,
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "quarantine": quarantine,
    }, ensure_ascii=False, indent=2))
    return 0 if total and not quarantine else 1


if __name__ == "__main__":
    sys.exit(main())

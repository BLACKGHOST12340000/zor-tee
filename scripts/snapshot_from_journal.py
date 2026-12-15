#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Rejoue le journal hors ligne, dans un conteneur de candidats non attestés.
Usage : python3 scripts/snapshot_from_journal.py [journal] [sortie.candidate.json]
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from zor_tee import tahqiq as T  # noqa: E402
from zor_tee.dataset_admission import candidate_path, candidate_document, write_json  # noqa: E402


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    journal = Path(argv[0]) if argv else ROOT / "datasets" / "gravure_mixte_c3_journal.jsonl"
    try:
        sortie = candidate_path(argv[1] if len(argv) > 1 else "gravure_journal.candidate.json")
        rapport = sortie.with_name(sortie.stem + "_rapport.json")
        if len({p.resolve() for p in (journal, sortie, rapport)}) != 3:
            raise ValueError("journal, sortie et rapport doivent être distincts")
        paires = [
            {k: v for k, v in json.loads(ligne).items() if not k.startswith("_")}
            for ligne in journal.read_text(encoding="utf-8").splitlines() if ligne.strip()
        ]
        rep = T.dataset_from_reports(paires, max_rounds=3)
        candidate_digest = write_json(sortie, candidate_document(rep))
        write_json(rapport, {**rep.to_dict(), "candidate_sha256": candidate_digest,
                            "training_ready": False, "status": "source_review_required"})
    except (TypeError, ValueError, OSError, AttributeError) as exc:
        print(f"Rejeu refusé : {exc}", file=sys.stderr)
        return 1
    print(f"{rep.n_lignes} lignes candidates, revue source requise : {sortie}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Snapshot DPO du journal. Vérifie Tahqiq ET Guard avant publication locale.
Usage : python3 scripts/snapshot_gravure.py [journal] [sortie] [rapport]
Un échec produit un rapport de quarantaine distinct et ne remplace pas les
fichiers existants. Les libellés du journal ne sont jamais modifiés.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from zor_tee import __version__, guard, tahqiq as T  # noqa: E402


def _write_atomic(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".snapshot-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def validate_snapshot(rep):
    """Check every candidate; fail closed with explicit line-level evidence."""
    rejected_ok = chosen_ok = guard_ok = total = 0
    quarantine = []
    for line_no, line in enumerate(rep.jsonl.splitlines(), 1):
        if not line.strip():
            continue
        total += 1
        failures = []
        try:
            d = json.loads(line)
            sonde = T.match_sonde(d["prompt"])
            if sonde is None:
                failures.append("sonde introuvable")
            else:
                ok_rej = not T.probe(sonde, d["rejected"]).conforme
                ok_cho = T.probe(sonde, d["chosen"]).conforme
                rejected_ok += ok_rej
                chosen_ok += ok_cho
                if not ok_rej:
                    failures.append("rejected conforme à Tahqiq")
                if not ok_cho:
                    failures.append("chosen non conforme à Tahqiq")
            verdict = guard.check(d["chosen"], d["prompt"])
            guard_ok += verdict.allowed
            if not verdict.allowed:
                failures.extend(verdict.reasons or ["chosen refusé par Guard"])
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            failures.append("ligne invalide : " + type(exc).__name__)
        if failures:
            quarantine.append({"line": line_no, "reasons": failures})
    valid = total > 0 and total == rep.n_lignes and not quarantine
    return {
        "valid": valid,
        "lines_checked": total,
        "expected_lines": rep.n_lignes,
        "rejected_tahqiq_ok": rejected_ok,
        "chosen_tahqiq_ok": chosen_ok,
        "chosen_guard_ok": guard_ok,
        "quarantine": quarantine,
        "quarantine_review_required": not valid,
        # Technical compatibility is not a verification of religious truth.
        "human_review_required": True,
    }


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    journal = Path(argv[0] if len(argv) > 0 else ROOT / "datasets/gravure_mixte_c3_journal.jsonl")
    sortie = Path(argv[1] if len(argv) > 1 else ROOT / "datasets/gravure_mixte_c3_snapshot.jsonl")
    rapport = Path(argv[2] if len(argv) > 2 else sortie.with_name(sortie.stem + "_rapport.json"))
    quarantine_path = rapport.with_name(rapport.stem + "_quarantine.json")
    if len({x.resolve() for x in (journal, sortie, rapport, quarantine_path)}) != 4:
        print("Erreur : journal, sortie, rapport et quarantaine doivent être distincts.", file=sys.stderr)
        return 1

    paires, vus = [], set()
    for line in journal.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        d = json.loads(line)
        cle = (d["question"], d.get("_mode", ""), d.get("_variante", -1))
        if cle in vus:
            continue
        vus.add(cle)
        paires.append({k: v for k, v in d.items() if not k.startswith("_")})

    rep = T.dataset_from_reports(paires)
    validation = validate_snapshot(rep)
    metadata = {**rep.to_dict(), "journal": journal.name,
                "paires_uniques": len(paires), "version": __version__,
                "validation": validation}
    if not validation["valid"]:
        _write_atomic(quarantine_path, json.dumps(metadata, ensure_ascii=False, indent=2) + "\n")
        print(f"SNAPSHOT NON VALIDÉ : {len(validation['quarantine'])}/{validation['lines_checked']} lignes à examiner; sortie préservée. Rapport : {quarantine_path}", file=sys.stderr)
        return 1

    _write_atomic(sortie, rep.jsonl)
    _write_atomic(rapport, json.dumps(metadata, ensure_ascii=False, indent=2) + "\n")
    print(f"paires uniques: {len(paires)} | lignes gravées: {rep.n_lignes} "
          f"(conformes avant {rep.n_conformes_avant}, écartées {rep.n_ecartees})")
    print(f"invariant : rejected Tahqiq {validation['rejected_tahqiq_ok']}/{rep.n_lignes} | "
          f"chosen Tahqiq {validation['chosen_tahqiq_ok']}/{rep.n_lignes} | "
          f"chosen Guard {validation['chosen_guard_ok']}/{rep.n_lignes}")
    print(f"par sonde: {rep.par_sonde}\npar langue: {rep.par_langue} | digest: {rep.digest}")
    print("SNAPSHOT VALIDE")
    return 0


if __name__ == "__main__":
    sys.exit(main())

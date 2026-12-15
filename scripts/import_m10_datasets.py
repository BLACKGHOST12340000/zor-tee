# -*- coding: utf-8 -*-
"""Inspect a local third-party grade file without changing M10's trust base.

The file's own grade, its hash and a reference are not source authentication.
This command deliberately emits a quarantine preview only. Independently
qualified host applications can use the existing m10.import_graded_hadiths API
after they have authenticated the edition, grade and rights themselves.
"""
import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
from zor_tee import m10  # noqa: E402

LIVRES = ("abudawud", "ibnmajah", "nasai", "tirmidhi", "malik")
MAX_BYTES = 50 * 1024 * 1024


def _unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate JSON key")
        obj[key] = value
    return obj


def _no_constant(value):
    raise ValueError("non-finite JSON value")


def _load(path):
    with Path(path).open("rb") as f:
        raw = f.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("grade file exceeds 50 MiB")
    text = raw.decode("utf-8")
    m10._check_json_depth(text)
    data = json.loads(text, object_pairs_hook=_unique_object, parse_constant=_no_constant)
    if not isinstance(data, dict):
        raise ValueError("dataset root must be an object")
    return data, hashlib.sha256(raw).hexdigest()


def charger_dataset(path: str) -> dict:
    """Load a bounded third-party file without accepting its claims."""
    return _load(path)[0]


def entrees_pour_livre(data: dict, livre: str):
    """Preserve exact integer references; do not silently map suffixes."""
    if livre not in LIVRES:
        raise ValueError("unsupported collection")
    collection = data.get(livre)
    if collection is None:
        return [], 0
    if type(collection) is not dict or type(collection.get("hadiths")) is not list:
        raise ValueError("invalid collection structure")
    sortis, sautes = [], 0
    for h in collection["hadiths"]:
        if type(h) is not dict:
            sautes += 1
            continue
        num = h.get("hadithnumber")
        if type(num) is float and num.is_integer():
            num = int(num)
        if type(num) is not int or not 1 <= num <= 99999:
            sautes += 1
            continue
        grades = h.get("grades")
        if type(grades) is not list or not grades:
            sautes += 1
            continue
        sortis.append({"textid": f"{livre}:{num}", "grades": grades})
    return sortis, sautes


def preview_file(path, *, min_grade="hasan"):
    """Return candidate metadata with explicit unverified status, no writes."""
    if min_grade not in ("hasan", "sahih", "mutawatir"):
        raise ValueError("min_grade must be hasan, sahih or mutawatir")
    data, digest = _load(path)
    rows = []
    skipped = {}
    rank = {"mawdu": 0, "daif_jiddan": 1, "daif": 2, "hasan": 3, "sahih": 4, "mutawatir": 5}
    for book in LIVRES:
        entries, bad = entrees_pour_livre(data, book)
        skipped[book] = bad
        duplicates = Counter(entry["textid"] for entry in entries)
        for entry in entries:
            normalized = []
            for grade in entry["grades"]:
                raw = grade.get("grade") if type(grade) is dict else grade
                normalized.append(m10.normalize_hadith_grade(raw) if type(raw) is str else "unknown")
            unknown = any(g not in rank for g in normalized)
            strict = None if unknown else min(normalized, key=rank.__getitem__)
            if duplicates[entry["textid"]] > 1:
                reason = "duplicate_reference"
            elif strict is None:
                reason = "unknown_grade"
            elif rank[strict] < rank[min_grade]:
                reason = "below_requested_grade"
            else:
                reason = "independent_source_review_required"
            rows.append({"reference": entry["textid"], "declared_grades_normalized": normalized,
                         "strictest_declared_grade": strict, "status": "quarantine",
                         "reason": reason, "eligible_for_import": False})
    return {"format": "zor-tee:m10-candidate-review:v1",
            "state": "non_verifie", "input_sha256": digest,
            "min_grade": min_grade, "skipped_by_book": skipped, "candidates": rows,
            "imported_count": 0, "persisted": False}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Preview unverified grades; never import them")
    parser.add_argument("path", help="local source JSON")
    parser.add_argument("--min-grade", choices=("hasan", "sahih", "mutawatir"), default="hasan")
    args = parser.parse_args(argv)
    try:
        report = preview_file(args.path, min_grade=args.min_grade)
    except (OSError, ValueError, UnicodeError) as exc:
        parser.exit(2, f"Invalid candidate file: {exc}\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

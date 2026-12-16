"""Offline research benchmark; stdout only; no installation or model calls.

Inputs are frozen human-reviewed fixtures, including deliberately false drafts.
The third arm is a manual-edit replay, not a production correction module.
"""
from __future__ import annotations

import json
import platform
from pathlib import Path
from time import perf_counter

from zor_tee import tahqiq


def replay(case: dict) -> dict:
    """Apply only a prewritten fixture edit; never infer a correction."""
    draft = case["test_draft"]
    annotation = case["annotation"]
    old, new = annotation["wrong"], annotation["suggested_replacement"]
    if old:
        if not case["source"] or not new or draft.count(old) != 1:
            raise ValueError("Invalid reviewed fixture")
        at = draft.index(old)
        text = draft[:at] + new + draft[at + len(old):]
        assert text[:at] == draft[:at]
        assert text[at + len(new):] == draft[at + len(old):]
        status = "manual_edit_replayed"
    else:
        text = draft
        status = "unverified" if annotation["uncertain"] else "reviewed_draft_preserved"
    if annotation["preserve"] and annotation["preserve"] not in text:
        raise ValueError("Fixture lost a reviewed fragment")
    return {"text": text, "status": status, "changed": text != draft,
            "production_verified": False}


def main() -> None:
    root = Path(__file__).resolve().parent
    fixtures = json.loads((root / "fixtures.json").read_text(encoding="utf-8"))
    if fixtures["research_only"] is not True or fixtures["training_ready"] is not False:
        raise ValueError("Expected research-only fixtures")
    cases = fixtures["cases"]
    if len(cases) != 14 or len({c["id"] for c in cases}) != len(cases):
        raise ValueError("Unexpected fixture inventory")
    rows = []
    for case in cases:
        draft = case["test_draft"]
        start = perf_counter()
        try:
            text, reports = tahqiq.mirror_loop(draft, question=case["question"])
            mirror = {"status": "produced", "text": text,
                      "changed": text != draft, "probe": reports[0].probe_id,
                      "tahqiq_conformity": reports[-1].conforme}
        except tahqiq.TahqiqError as exc:
            mirror = {"status": "unavailable", "reason": str(exc), "text": None}
        mirror["duration_ms"] = round((perf_counter() - start) * 1000, 3)
        rows.append({"id": case["id"], "cohort": case["cohort"],
                     "classification": case["classification"],
                     "unchanged": draft, "mirror": mirror,
                     "manual_edit_replay": replay(case)})
    print(json.dumps({
        "research_only": True, "training_ready": False,
        "fixture_baseline_commit": fixtures["baseline_commit"],
        "python_version": platform.python_version(),
        "notice": fixtures["notice"],
        "rows": rows
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

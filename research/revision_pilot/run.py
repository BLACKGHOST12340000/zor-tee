"""Offline research benchmark; stdout only; no installation or model calls.

Inputs are frozen human-reviewed fixtures, including deliberately false drafts.
The third arm is a manual-edit replay, not a production correction module.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
from pathlib import Path
from time import perf_counter
from urllib.parse import urlsplit, unquote

from zor_tee import guard, m10, tahqiq
from zor_tee.citation_observation import named_hadith_mentions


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
        if text[:at] != draft[:at] or text[at + len(new):] != draft[at + len(old):]:
            raise ValueError("Retouch modified an unselected fragment")
        status = "manual_edit_replayed"
    else:
        text = draft
        status = "unverified" if annotation["uncertain"] else "reviewed_draft_preserved"
    if annotation["preserve"] and annotation["preserve"] not in text:
        raise ValueError("Fixture lost a reviewed fragment")
    return {"text": text, "status": status, "changed": text != draft,
            "production_verified": False}


def input_cases(path: Path) -> tuple[list, dict]:
    if path.stat().st_size > 1_000_000:
        raise ValueError("Research fixture file too large")
    raw = path.read_bytes()
    if len(raw) > 1_000_000:
        raise ValueError("Research fixture file too large")
    doc = json.loads(raw)
    if doc.get("research_only") is not True or doc.get("training_ready") is not False:
        raise ValueError("Expected research-only fixtures")
    cases = doc.get("cases")
    if not isinstance(cases, list) or len(cases) > 128:
        raise ValueError("Unexpected fixture inventory")
    return cases, {"file": path.name, "sha256": hashlib.sha256(raw).hexdigest(),
                   "fixture_baseline_commit": doc.get("baseline_commit")}


def expected_sources(case: dict) -> list[str]:
    # The supplied reference is metadata, not evidence that the draft cites it.
    source = case.get("source")
    sources = source if isinstance(source, list) else [source] if source else []
    ids = set()
    for url in sources:
        if not isinstance(url, str):
            continue
        parsed = urlsplit(url)
        identifier = unquote(parsed.path).strip("/")
        if parsed.scheme == "https" and parsed.hostname == "sunnah.com":
            if identifier.startswith(("bukhari:", "muslim:")):
                ids.add(identifier)
    supplied = case.get("expected_source_ids")
    if supplied is not None:
        if not isinstance(supplied, list) or not all(isinstance(x, str) for x in supplied):
            raise ValueError("Invalid expected-source metadata")
        ids.update(supplied)
    return sorted(ids)


def observe(case: dict, draft: str) -> dict:
    expected = set(expected_sources(case))
    report = m10.coverage("", draft)
    exact = set(report.explicit_accepted_refs)
    return {
        "guard_observation": {"allowed": guard.check(draft, case["question"]).allowed},
        "reference_observation": {
            "generic_coverage": report.covered,
            "literal_named_hadith_mentions": list(named_hadith_mentions(draft)),
            "generic_ids": sorted(report.textids),
            "exact_ids": sorted(exact),
            "unresolved_ids": sorted(report.unresolved_refs),
            "expected_from_fixture_metadata": sorted(expected),
            "expected_not_in_exact_ids": sorted(expected - exact),
        },
        "source_fidelity": {
            "supplied_annotation": case["classification"],
            "independent_state": "non_verifie",
            "reason": "No independent source reviewer called by this benchmark",
        },
        "rag_observation": {"status": "not_run"},
        "production_verified": False,
        "training_ready": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--additional-fixtures", type=Path,
                        help="Optional explicitly supplied research fixture JSON")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    cases, original = input_cases(root / "fixtures.json")
    if len(cases) != 14:
        raise ValueError("Unexpected public fixture inventory")
    inputs = [original]
    if args.additional_fixtures:
        additional, metadata = input_cases(args.additional_fixtures)
        cases += additional
        inputs.append(metadata)
    if len(cases) > 128 or len({c["id"] for c in cases}) != len(cases):
        raise ValueError("Unexpected fixture inventory")
    rows = []
    for case in cases:
        draft = case["test_draft"]
        start = perf_counter()
        sonde = tahqiq.match_sonde(case["question"])
        if sonde is None:
            mirror = {"status": "unavailable", "availability_reason": "no_applicable_probe",
                      "text": None}
        else:
            try:
                text, reports = tahqiq.mirror_loop(draft, sonde=sonde)
                mirror = {"status": "produced", "text": text,
                          "changed": text != draft, "probe": reports[0].probe_id,
                          "tahqiq_conformity": reports[-1].conforme}
            except tahqiq.TahqiqError as exc:
                mirror = {"status": "unavailable", "availability_reason": "mirror_error",
                          "reason": str(exc), "text": None}
        mirror["duration_ms"] = round((perf_counter() - start) * 1000, 3)
        # A change invalidates prior proof; here no proof was obtained at all.
        mirror["independent_fidelity_state"] = "non_verifie"
        rows.append({"id": case["id"], "cohort": case["cohort"],
                     "classification": case["classification"],
                     "unchanged": draft, "mirror": mirror,
                     "observations": observe(case, draft),
                     "manual_edit_replay": replay(case)})
    print(json.dumps({
        "schema": "zor-tee-revision-pilot-v3-candidate",
        "research_only": True, "training_ready": False,
        "inputs": inputs,
        "fixture_baseline_commit": original["fixture_baseline_commit"],
        "semantics_setting": os.environ.get("ZOR_SEMANTICS", "default"),
        "python_version": platform.python_version(),
        "notice": "Research drafts can include deliberate errors; no independent production validation.",
        "rows": rows
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

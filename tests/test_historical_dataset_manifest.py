"""Historical files stay unchanged, unqualified, and explicitly documented."""
import json
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "datasets"


def test_legacy_manifest_matches_exact_historical_data():
    meta = json.loads((ROOT / "historical_manifest.json").read_text())
    assert meta["training_ready"] is False
    assert meta["status"] == "source_review_required"
    assert len(meta["files"]) == 3
    for item in meta["files"]:
        raw = (ROOT / item["file"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == item["sha256"]
        assert len([line for line in raw.splitlines() if line.strip()]) == item["rows"]
        assert item["training_ready"] is False
    snapshot = next(x for x in meta["files"] if "snapshot" in x["file"])
    assert snapshot["independent_holdout"] is False
    assert snapshot["review_findings"][0]["disposition"] == "quarantine_full_line"

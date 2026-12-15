"""A third-party file can become candidates but cannot change the trust base."""
import json
import subprocess
import sys
from pathlib import Path

import pytest
from zor_tee import m10

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import import_m10_datasets as importer


def test_preview_is_read_only_and_tracks_uncertainty(tmp_path, monkeypatch):
    path = tmp_path / "input.json"
    path.write_text(json.dumps({"abudawud": {"hadiths": [
        {"hadithnumber": 77777, "grades": [{"grade": "Sahih"}]},
        {"hadithnumber": 77778, "grades": [{"grade": "Sahih"}, {"grade": "unknown"}]},
        {"hadithnumber": 77779, "grades": ["Sahih", "Daif"]},
        {"hadithnumber": 77780, "grades": ["Sahih"]},
        {"hadithnumber": 77780, "grades": ["Hasan"]},
        {"hadithnumber": True, "grades": ["Sahih"]},
        {"hadithnumber": "55a", "grades": ["Sahih"]},
    ]}}))
    before = set(m10._VALID_TEXTIDS), dict(m10._PER_HADITH_GRADES)
    def forbidden(*args, **kwargs):
        pytest.fail("preview must not call importer")
    monkeypatch.setattr(m10, "import_graded_hadiths", forbidden)
    r = importer.preview_file(path, min_grade="sahih")
    assert r["imported_count"] == 0 and r["persisted"] is False
    assert r["skipped_by_book"]["abudawud"] == 2
    assert [row["reason"] for row in r["candidates"]] == [
        "independent_source_review_required", "unknown_grade", "below_requested_grade",
        "duplicate_reference", "duplicate_reference",
    ]
    assert all(row["status"] == "quarantine" and not row["eligible_for_import"] for row in r["candidates"])
    assert before == (set(m10._VALID_TEXTIDS), dict(m10._PER_HADITH_GRADES))


@pytest.mark.parametrize("raw", [
    '{"abudawud": {}, "abudawud": {}}',
    '{"abudawud":{"hadiths":NaN}}',
    '{"abudawud":{"hadiths":{}}}',
    '[]',
])
def test_malformed_candidate_file_refused(tmp_path, raw):
    path = tmp_path / "bad.json"
    path.write_text(raw)
    with pytest.raises(ValueError):
        importer.preview_file(path)


def test_cli_preview_never_persists(tmp_path, monkeypatch):
    path = tmp_path / "input.json"
    path.write_text('{"abudawud":{"hadiths":[{"hadithnumber":77777,"grades":["Sahih"]}]}}')
    store = tmp_path / "store"
    store.mkdir()
    monkeypatch.setenv("ZOR_M10_DATA_DIR", str(store))
    result = subprocess.run([sys.executable, str(ROOT / "scripts/import_m10_datasets.py"), str(path)],
                            check=True, capture_output=True, text=True)
    parsed = json.loads(result.stdout)
    assert parsed["state"] == "non_verifie" and parsed["imported_count"] == 0
    assert not list(store.iterdir())

"""Synchronous storage failures use synthetic IDs and isolated state only."""
import json
import os
from pathlib import Path

import pytest

from zor_tee import m10


@pytest.fixture
def storage(tmp_path, monkeypatch):
    monkeypatch.setenv("ZOR_M10_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("ZOR_HIFZ_SECRET", "fixture-only-" * 3)
    monkeypatch.setattr(m10, "_VALID_TEXTIDS", {"abudawud:888000"})
    monkeypatch.setattr(m10, "_PER_HADITH_GRADES", {"abudawud:888000": "sahih"})
    return (tmp_path / "m10_whitelist_overlay.json", tmp_path / "m10_grades.json")


def apply():
    return m10.import_graded_hadiths(
        {"abudawud:888000": "hasan", "abudawud:888001": "sahih"},
        trusted_source=True,
        persist=True,
    )


@pytest.mark.parametrize("previous_files", [True, False])
def test_replace_failure_preserves_ram_and_disk(storage, previous_files, monkeypatch):
    before = (b"original overlay", b"original grades")
    if previous_files:
        for target, contents in zip(storage, before):
            target.write_bytes(contents)
    replace = os.replace

    def fail_replacement(src, dst):
        # RAM is not visible while the disk transaction runs.
        assert m10._VALID_TEXTIDS == {"abudawud:888000"}
        assert m10._PER_HADITH_GRADES == {"abudawud:888000": "sahih"}
        if Path(dst) == storage[1]:
            raise OSError("simulated write failure")
        replace(src, dst)

    monkeypatch.setattr(m10.os, "replace", fail_replacement)
    result = apply()
    assert not result["persisted"] and result["accepted"] == 0 and result["error"]
    assert not result["disk_rollback_incomplete"]
    assert m10._VALID_TEXTIDS == {"abudawud:888000"}
    assert m10._PER_HADITH_GRADES == {"abudawud:888000": "sahih"}
    if previous_files:
        assert tuple(p.read_bytes() for p in storage) == before
    else:
        assert not any(p.exists() for p in storage)
    assert not list(storage[0].parent.glob(".m10_*"))


def test_reports_rollback_failure_and_preserves_backup(storage, monkeypatch):
    for target in storage:
        target.write_bytes(b"prior content")
    replace = os.replace

    def fail_replacement(src, dst):
        if Path(dst) == storage[1] or Path(src).name.startswith(".m10_backup_"):
            raise OSError("simulated write failure")
        replace(src, dst)

    monkeypatch.setattr(m10.os, "replace", fail_replacement)
    result = apply()
    assert result["disk_rollback_incomplete"] and not result["persisted"]
    assert m10._PER_HADITH_GRADES == {"abudawud:888000": "sahih"}
    assert [b.read_bytes() for b in storage[0].parent.glob(".m10_backup_*")] == [b"prior content"]


def test_success_publishes_both_files_and_ram(storage):
    result = apply()
    assert result["persisted"] and result["accepted"] == 2
    assert m10._PER_HADITH_GRADES == {"abudawud:888000": "hasan", "abudawud:888001": "sahih"}
    assert m10._VALID_TEXTIDS == {"abudawud:888000", "abudawud:888001"}
    overlay, grades = [json.loads(p.read_text()) for p in storage]
    assert set(overlay["textids"]) == m10._VALID_TEXTIDS and "sha256" in overlay
    assert grades["abudawud:888001"] == "sahih" and "signature" in grades
    assert not list(storage[0].parent.glob(".m10_*"))

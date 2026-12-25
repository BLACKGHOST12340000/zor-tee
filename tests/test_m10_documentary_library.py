import json
from pathlib import Path
import pytest
from zor_tee import cli, m10, policy_anchor
from zor_tee.documentary_release import load_release


def test_lot_is_detached_and_never_changes_trust_base():
    before_ids = set(m10._VALID_TEXTIDS)
    before_grades = dict(m10._PER_HADITH_GRADES)
    catalog = m10.documentary_library()
    assert catalog["scope"] == "bibliography_and_evidence_only"
    assert len(catalog["works"]) == 9
    assert sum(len(w["files"]) for w in catalog["works"]) == 36
    assert len(catalog["references"]) == 83
    assert len({w["id"] for w in catalog["works"]}) == 9
    ids = {w["id"]: {f["file"] for f in w["files"]} for w in catalog["works"]}
    for ref, item in catalog["references"].items():
        assert ref == item["reference"]
        assert item["book_id"] in ids
        if "pdf_file" in item:
            assert item["pdf_file"] in ids[item["book_id"]]
        assert "grade" not in item and "trusted_source" not in item
    catalog["references"].clear()
    assert len(m10.documentary_library()["references"]) == 83
    assert m10._VALID_TEXTIDS == before_ids
    assert m10._PER_HADITH_GRADES == before_grades


def test_evidence_is_not_an_admission_or_a_grade():
    for ref in ("abudawud:1573", "abudawud:4403"):
        assert m10.documentary_evidence(ref)["state"] == "disputed_grade_pending_review"
        assert not m10.coverage("référence exacte", ref).covered
    for ref in ("muslim:963a", "muslim:963b"):
        assert m10.documentary_evidence(ref)["state"] == "combined_reference_pending_split"
        assert not m10.coverage("référence exacte", ref).covered
    assert m10.documentary_evidence("bukhari:2856")["state"] == "existing_reference_documented"
    assert m10.documentary_evidence("tirmidhi:3070")["state"] == "existing_reference_grade_disputed"
    assert m10.documentary_evidence("muslim:963") is None
    assert m10.documentary_evidence("muslim:963c") is None
    assert m10.documentary_evidence("muslim:1154a")["state"] == "candidate_alias_pending_print_mapping"
    assert not m10.coverage("référence exacte", "muslim:1154a").covered
    catalog = load_release()
    assert len(catalog) == 1627
    assert sum(c.quarantined for c in catalog.values()) == 48


@pytest.mark.parametrize("damage", ["altered", "missing", "symlink", "duplicate"])
def test_documentary_library_fails_closed(tmp_path, monkeypatch, damage):
    src = Path(m10._DOCUMENTARY_LIBRARY_PATH)
    target = tmp_path / src.name
    if damage == "altered":
        target.write_bytes(src.read_bytes() + b" ")
    elif damage == "symlink":
        target.symlink_to(src)
    elif damage == "duplicate":
        target.write_bytes(src.read_bytes().replace(b'{', b'{"scope":"forged",', 1))
    monkeypatch.setattr(m10, "_DOCUMENTARY_LIBRARY_PATH", str(target))
    with pytest.raises((OSError, ValueError)):
        m10.documentary_library()


def test_anchor_seals_library(monkeypatch):
    snap = policy_anchor.anchor_snapshot()
    assert snap["components"]["m10_documentary_library.json"] == m10._DOCUMENTARY_LIBRARY_SHA256
    monkeypatch.setattr(m10, "_DOCUMENTARY_LIBRARY_SHA256", "0" * 64)
    with pytest.raises(ValueError, match="documentary"):
        policy_anchor.anchor_snapshot()
    assert policy_anchor.verify_anchor(snap["policy_sha256"])[0] is False


@pytest.mark.parametrize("args,code", [
    (["m10-library"], 0),
    (["m10-evidence","abudawud:1573"], 0),
    (["m10-evidence","muslim:999999"], 1),
    (["m10-library","unexpected"], 1),
    (["m10-evidence"], 1),
])
def test_cli(monkeypatch, capsys, args, code):
    monkeypatch.setattr("sys.argv", ["zor-tee", *args])
    assert cli.main() == code
    out = capsys.readouterr().out
    if code == 0:
        obj = json.loads(out)
        assert obj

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
    assert len(catalog["works"]) == 36
    assert sum(len(w["files"]) for w in catalog["works"]) == 279
    assert len(catalog["references"]) == 83
    assert len({w["id"] for w in catalog["works"]}) == 36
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
    assert m10.documentary_evidence("muslim:1154a")["state"] == "candidate_print_mapped_pending_independent_review"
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


def test_lot2_print_evidence_separate_from_active_m10():
    catalog = m10.documentary_library()
    assert catalog["lot"] == 4
    assert len([w for w in catalog["works"] if w.get("lot") == 2]) == 13
    assert sum(len(w["files"]) for w in catalog["works"] if w.get("lot") == 2) == 74
    assert {"arabic-edition-23", "arabic-edition-24"} <= {w["id"] for w in catalog["works"]}
    expected = {
        "muslim:571a": "1272", "muslim:597a": "1352",
        "muslim:755a": "1766", "muslim:798a": "1862",
        "muslim:974a": "2255", "muslim:977a": "2260",
        "muslim:1162b": "2747", "muslim:2564c": "6543",
        "muslim:2594a": "6602", "muslim:2699a": "6853",
        "muslim:2699b": "6854", "muslim:2735a": "6934",
    }
    for ref, entry in expected.items():
        e = m10.documentary_evidence(ref)
        assert e["edition_entry"] == entry
        assert e["pdf_file"] == "05-01.pdf"
        assert e["evidence_level"] == "printed_locator_recorded_pending_independent_review"
        assert ref not in m10._VALID_TEXTIDS
        assert not m10.coverage("référence exacte", ref).covered
    assert m10.documentary_evidence("muslim:2699a")["state"] == "candidate_print_mapped_pending_independent_review"
    assert m10.documentary_evidence("muslim:2699b")["state"] == "candidate_print_variant_difference_pending_review"
    assert m10.documentary_evidence("muslim:977a")["state"] == "candidate_print_variant_difference_pending_review"
    assert m10.documentary_evidence("muslim:963b")["state"] == "combined_reference_pending_split"


def test_lot3_complete_acquired_bibliography_and_print_mappings():
    catalog = m10.documentary_library()
    works = catalog["works"]
    assert catalog["lot"] == 4
    assert len([w for w in works if w.get("lot") == 3]) == 12
    assert sum(len(w["files"]) for w in works if w.get("lot") == 3) == 164
    assert sum(f["pages"] for w in works for f in w["files"]) == 137503
    assert {w["id"] for w in works} == {f"arabic-edition-{n:02d}" for n in range(1, 37)}
    expected = {
        "muslim:30b":"144", "muslim:224a":"535",
        "muslim:233a":"550", "muslim:234a":"553",
        "muslim:251a":"587", "muslim:261a":"604",
        "muslim:262a":"606", "muslim:271a":"620",
        "muslim:1154a":"2714", "muslim:1164a":"2758",
        "muslim:2553a":"6516", "muslim:2586a":"6586",
        "muslim:2618a":"6673", "muslim:2721a":"6904",
        "muslim:2723a":"6907", "muslim:2732a":"6927",
    }
    for ref, entry in expected.items():
        e = m10.documentary_evidence(ref)
        assert e["edition_entry"] == entry
        assert e["pdf_file"] == "05-01.pdf"
        assert e["evidence_level"] == "printed_locator_recorded_pending_independent_review"
        assert ref not in m10._VALID_TEXTIDS
        assert not m10.coverage("référence exacte", ref).covered
    refs = catalog["references"]
    assert sum(r["state"] == "candidate_print_mapped_pending_independent_review" for r in refs.values()) == 25
    assert {ref for ref, e in refs.items() if e["state"] == "candidate_print_variant_difference_pending_review"} == {"muslim:233a", "muslim:977a", "muslim:2699b"}
    assert m10.documentary_evidence("muslim:963a")["state"] == "combined_reference_pending_split"


def test_lot4_closes_bibliography_without_automatic_attestation():
    catalog = m10.documentary_library()
    assert catalog["lot"] == 4
    acquired = {w["id"]: w for w in catalog["works"] if w.get("lot") == 4}
    assert sorted(acquired) == ["arabic-edition-23", "arabic-edition-24"]
    assert len(acquired["arabic-edition-23"]["files"]) == 4
    assert len(acquired["arabic-edition-24"]["files"]) == 1
    assert sum(f["pages"] for w in acquired.values() for f in w["files"]) == 1416
    assert all(w["editorial_evidence"] and w["rights_note"] for w in acquired.values())
    for w in acquired.values():
        assert w["official_current_notice"].startswith("https://foundation.binothaimeen.net/")
    assert len(catalog["references"]) == 83
    assert sum(r["state"] == "candidate_print_mapped_pending_independent_review" for r in catalog["references"].values()) == 25

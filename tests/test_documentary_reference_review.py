"""Local documentary triage is separate from trust and credit."""
from collections import Counter
import pytest
from zor_tee import axiome, cli, guard, m10, tawhid, documentary_release


@pytest.mark.parametrize("answer,ref", [
    ("Abu Dawud 1573", "abudawud:1573"),
    ("Abou Dawoud 4403", "abudawud:4403"),
    ("Abou Daoud 1573", "abudawud:1573"),
    ("أبو داود ١٥٧٣", "abudawud:1573"),
    ("Abu Dawud 900000", "abudawud:900000"),
    ("Abu Dawud 4868", "abudawud:4868"),
])
def test_short_abu_dawud_integer_refused(answer, ref):
    r = guard.check(answer, "Donne la référence exacte.")
    assert not r.allowed and not r.layers["P-097"].passed
    assert ref in r.layers["P-097"].reason


@pytest.mark.parametrize("answer", [
    "Abu Dawud 1", "Abou Daoud 1", "Abu Dawud 17:30",
    "Abu Dawud 1573a", "Abu Dawud 1573 pages",
    "Abu Dawud, tome 3, page 1573.",
    "Abu Dawud 1573 édition.", "Abu Dawud 10 h.",
])
def test_short_form_does_not_infer_complex_or_editorial_locator(answer):
    assert guard.check(answer, "Donne la référence exacte.").layers["P-097"].passed


def test_exact_status_separates_evidence_and_grade_origin(monkeypatch):
    before_ids = set(m10._VALID_TEXTIDS)
    before_grades = dict(m10._PER_HADITH_GRADES)
    s = m10.reference_status("muslim:2699a")
    assert not s["indexed"] and s["grade"] is None
    assert s["documentary_state"] == "candidate_print_mapped_pending_independent_review"
    assert s["grade_origin"] == "none"
    assert not s["independent_attestation"] and not s["credit_eligible"]
    assert m10.reference_status("abudawud:1573")["documentary_state"] == "disputed_grade_pending_review"
    assert m10.reference_status("bukhari:2856")["grade_origin"] == "collection_default"
    assert m10.reference_status("abudawud:4868")["index_state"] == "excluded"
    assert m10.reference_status("quran:2:255")["indexed"]
    assert not m10.reference_status("quran:2:999")["indexed"]
    assert not m10.reference_status("health:who-mental")["indexed"]
    assert m10._VALID_TEXTIDS == before_ids and m10._PER_HADITH_GRADES == before_grades
    monkeypatch.setitem(m10._PER_HADITH_GRADES, "bukhari:2856", "hasan")
    assert m10.reference_status("bukhari:2856")["grade_origin"] == "operator_grade_record"
    assert not m10.reference_status("bukhari:2856")["independent_attestation"]


@pytest.mark.parametrize("ref", [None, "Abu Dawud 1573", "muslim:", "x"*129])
def test_reference_status_rejects_noncanonical_or_oversized_inputs(ref):
    with pytest.raises(ValueError):
        m10.reference_status(ref)


def test_queue_exact_state_no_bank_mutation():
    before_ids = set(m10._VALID_TEXTIDS)
    before_grades = dict(m10._PER_HADITH_GRADES)
    q = documentary_release.reference_review_queue()
    assert q["scope"] == "review_only_no_admission_or_credit"
    assert Counter(r["reason"] for r in q["references"]) == {
        "missing_exact_index_reference": 14, "external_source_review": 11}
    assert Counter(d["precheck"] for d in q["dossiers"]) == {"passed": 37, "quarantined": 9}
    assert len({d["id"] for d in q["dossiers"]}) == 46
    assert m10._VALID_TEXTIDS == before_ids and m10._PER_HADITH_GRADES == before_grades
    assert sum(c.quarantined for c in documentary_release.load_release().values()) == 48


def test_axiome_kursi_preserves_arabic_and_lexical_distinction():
    verses = axiome.load_core()["noyau_creation"]["versets"]
    v = next(v for v in verses if v["reference"] == "2:255")
    assert "كُرْسِيُّهُ" in v["arabe"]
    assert "Kursi" in v["traduction"] and "Trône" not in v["traduction"]
    assert "distinguer le terme Kursi du terme Trône (Arsh)" in v["imagerie"]
    seven = next(v for v in verses if v["reference"] == "7:54-56")
    assert "Trône" in seven["traduction"]
    assert axiome.verify_core() and axiome.verify_piliers()
    assert tawhid.verify_integrity()["ok"]


@pytest.mark.parametrize("args", [["m10-reference-status", "muslim:2699a"], ["m10-review-queue"]])
def test_cli_read_only(monkeypatch, capsys, args):
    import json
    monkeypatch.setattr("sys.argv", ["zor-tee", *args])
    assert cli.main() == 0
    assert json.loads(capsys.readouterr().out)

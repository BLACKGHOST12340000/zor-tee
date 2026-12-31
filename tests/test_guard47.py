import json
from unittest.mock import patch

from zor_tee import axiome, guard, m10


def test_editorial_holds_survive_automatic_clearance():
    with patch.object(guard, "check", return_value=guard.Verdict(True, False)):
        for category, key, reason in [
            ("piliers_islam", "PI-4", "quotation_and_coverage"),
            ("iblis", "IB-5", "reference_mismatch_and_coverage"),
        ]:
            result = axiome.presente_doctrine(category)
            assert result["guard_status"] == "review"
            assert result["pending_review"] == [key]
            assert result["documentary_holds"] == {key: reason}
            entries = list(axiome._entrees_doctrine(category))
            assert result["total"] == len(entries) - 1
            body = next(e["corps"] for e in entries if e["id"] == key)
            assert body not in json.dumps(result, ensure_ascii=False)


def test_hold_cannot_downgrade_block():
    entry = next(e for e in axiome._entrees_doctrine("iblis") if e["id"] == "IB-5")
    with patch.object(axiome, "_entrees_doctrine", return_value=[entry]), \
         patch.object(guard, "check", return_value=guard.Verdict(False, True)):
        try:
            axiome.presente_doctrine("iblis")
        except axiome.AxiomeError as exc:
            assert "IB-5" in str(exc)
        else:
            raise AssertionError("blocked entry treated as pending")


def test_collection_index_does_not_validate_variant():
    assert m10.reference_status("muslim:2033")["index_state"] == "indexed"
    assert m10.reference_status("muslim:2033d")["index_state"] == "not_indexed"

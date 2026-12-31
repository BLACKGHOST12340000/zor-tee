from dataclasses import replace
from unittest.mock import patch
from zor_tee import axiome, guard, m10


def test_exact_locators():
    assert len(m10._EDITION_LOCATORS) == 12
    for key in m10._EDITION_LOCATORS:
        status = m10.reference_status(key)
        lead = status["edition_lead"]
        assert lead["url"].endswith("/"+key) and not lead["local_equivalence_verified"]
        assert not status["independent_attestation"] and not status["credit_eligible"]
        assert not status["indexed"] and status["grade"] is None
        lead["book"] = -1
        assert m10.reference_status(key)["edition_lead"]["book"] > 0
    assert "edition_lead" not in m10.reference_status("muslim:181")
    assert not m10.coverage("Muslim 181a").covered


def test_all_verse_coordinates():
    obj = axiome.Axiome()
    rows = obj.coverage_report()
    assert len(rows) == 15 and sum(len(r["references"]) for r in rows) == 55
    assert all(r["covered"] and not r["translation_verified"] for r in rows)
    first = obj.scenes()[0]
    assert rows[0]["references"] == ["quran:1:"+str(i) for i in range(1, 8)]
    for bad in (replace(first, reference="1:1-8"), replace(first, textid="quran:1:2"),
                replace(first, arabe=first.arabe.replace("﴿٣﴾", "﴿٤﴾"))):
        try:
            axiome._scene_coverage(bad)
        except axiome.AxiomeError:
            continue
        raise AssertionError("invalid range passed")


def test_storyboard_review():
    obj = axiome.Axiome()
    assert len(obj.visual_storyboard()) == 15
    with patch.object(guard, "check", return_value=guard.Verdict(True, False, review=True)):
        assert not obj.visual_storyboard()

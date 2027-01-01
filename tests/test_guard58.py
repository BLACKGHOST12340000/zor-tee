from unittest.mock import patch
from zor_tee import axiome, guard


def test_reading_notes():
    obj = axiome.Axiome()
    scenes = {s.reference:s for s in obj.scenes()}
    assert "soufflent" in scenes["113:1-5"].imagerie
    assert "dénoue" not in scenes["113:1-5"].imagerie
    assert "extrémités" not in scenes["57:3-4"].imagerie
    assert "présence totale" not in scenes["57:3-4"].sujet
    assert "a établi la balance" in scenes["55:1-13"].traduction
    assert not scenes["6:59"].attributs
    assert all(x["plan_kind"] == "editorial_note" for x in obj.visual_storyboard())
    assert axiome.verify_core()


def test_independent_fields():
    obj = axiome.Axiome()
    first = obj.scenes()[0]
    for selected in (first.arabe, first.imagerie, " ".join([first.sujet, *first.attributs])):
        def check(text, query=""):
            return guard.Verdict(True, False, review=text == selected)
        with patch.object(guard, "check", check):
            row = obj.presentation()["scenes"][0]
            assert row["guard_status"] == "review"
            assert not {"arabe","traduction","imagerie","attributs"}.intersection(row)
            assert first.id not in [x["scene"] for x in obj.visual_storyboard()]
            if selected == first.arabe:
                assert not axiome.session_prelude()["ouverture"]["arabe"]
    def conflicting(text, query=""):
        return guard.Verdict(text != first.imagerie, text == first.imagerie,
                             review=text == first.traduction)
    with patch.object(guard, "check", conflicting):
        assert obj.presentation()["scenes"][0]["guard_status"] == "refused"


def test_tawhid_matches_presentation():
    from zor_tee import tawhid
    obj = axiome.Axiome()
    report = tawhid.verify_integrity()
    assert report["ok"] and report["axiome_scene_refs_checked"] == 55
    actual = {(s["scene_id"], row["attribute"]) for row in report["snapshot"]["attributes"]
              for s in row["scenes"]}
    assert actual == {(s.id, a) for s in obj.scenes() for a in s.attributs}
    note = obj.scenes()[0].imagerie
    with patch.object(guard, "check", lambda text, query="": guard.Verdict(True, False, review=text == note)):
        result = tawhid.verify_integrity()
        assert not result["ok"] and "snapshot" not in result
        assert result["guard_reviews"] == ["axiome_scene:1:note"]
        try:
            tawhid.presentation()
        except tawhid.TawhidError:
            pass
        else:
            raise AssertionError("unverified public snapshot")


def test_verified_read():
    with patch.object(axiome, "_load_core_raw", wraps=axiome._load_core_raw) as read:
        assert axiome.core_digest(axiome.load_core()) == axiome.PINNED_CORE_SHA256
        assert read.call_count == 1

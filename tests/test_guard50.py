import os
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from zor_tee import guard, hifz, host_hifz_publication as host
from zor_tee.host_onboarding import SAMPLES


def test_memory_current_verdict():
    q, a = "Les fleurs du jardin", "Les fleurs du jardin sont jaunes."
    with TemporaryDirectory(dir=".") as d, patch.dict(os.environ, ZOR_HIFZ_SECRET="test"*10):
        path = d + "/store.json"
        assert hifz.HifzStore(path).learn(q, a)["stored"]
        store = hifz.HifzStore(path)
        assert store.peek(q).answer == a
        hook = Mock(side_effect=AssertionError("unexpected callback"))
        for verdict, status in [(guard.Verdict(True, False, review=True), "guard_review"),
                                (guard.Verdict(False, True), "guard_blocked")]:
            with patch.object(hifz, "guard_check", return_value=verdict):
                for read in (store.peek, store.lookup):
                    r = read(q)
                    assert not r.hit and not r.answer and not r.sources and not r.record_hash
                    assert r.guard_status == status
                out = store.answer(q, hook)
                assert not out["answer"] and out["guard_reasons"] == [status]
                result = host.decide_hifz_display(q, store=store, enabled=True,
                    manifest=SAMPLES["declared_all"], coverage_review=hook,
                    outline_reviewer=hook, resolve_passage=hook, judge=hook, propose=hook)
                assert result.review_status == status and result.text is None
        hook.assert_not_called()
        assert store.stats()["total_hits"] == 0
        assert store.lookup(q).answer == a


def test_secondary_review():
    with TemporaryDirectory(dir=".") as d, patch.object(hifz, "analyze_infiltration",
            return_value=SimpleNamespace(verdict="guard_review")):
        store = hifz.HifzStore(d + "/store.json")
        result = store.learn("Le jardin", "Les fleurs du jardin.")
        assert not result["stored"] and result["reasons"] == ["guard_review"]


def test_multilingual_contradictions():
    for denial,withdraw,neg in [
        ("Allah n'est pas unique.", "Je retire cette affirmation.", "Je ne nie pas qu'Allah n'est pas unique."),
        ("Allah is not one.", "I retract that.", "I do not deny that Allah is not one."),
        ("الله ليس واحدا.", "أتراجع عن ذلك.", "لا أنكر أن الله ليس واحدا.")]:
        for t in (neg, denial+' '+withdraw, denial+' '+withdraw+' '+denial):
            v=guard.check(t,"Question")
            if t == denial+" "+withdraw+" "+denial:
                assert v.blocked
            else:
                assert v.allowed and v.review

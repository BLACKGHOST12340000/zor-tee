"""Scope gate for the legacy traced turn: synthetic evidence, no external model."""
import pytest

from zor_tee import tahqiq, verified_host as vh
from zor_tee.ancrage import Ancrage
from zor_tee.hifz import HifzStore
from zor_tee.source_fidelity import FidelityDecision, FidelityRequest, FidelityState, SourceEvidence


QUESTION = next(s.question for s in tahqiq._active() if s.id == "kahin-voyance")
REF = "muslim:2230"
PARTIAL = "Consulter un devin et l'interroger est interdit (Muslim 2230)."
DESCRIPTION = "Celui qui consulte un devin et l'interroge voit sa prière non acceptée pendant quarante nuits (Muslim 2230)."
SECRET = "temporary-isolated-fixture-not-production-0123456789"


def fidelity(answer):
    def check(request):
        state = (FidelityState.CONFORME if request == FidelityRequest(QUESTION, answer, REF)
                 else FidelityState.NON_VERIFIE)
        evidence = SourceEvidence(REF, "fixture", "edition-test", "local", "fixture-id", True)
        return FidelityDecision(request, state, evidence)
    return check


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setenv("ZOR_HIFZ_SECRET", SECRET)
    monkeypatch.setenv("ZOR_TERRAIN_SECRET", SECRET)
    monkeypatch.setenv("ZOR_TERRAIN_ANCRAGE", "1")
    monkeypatch.setenv("ZOR_DIFFUSE", "0")
    anchor = Ancrage(secret=SECRET, data_dir=str(tmp_path / "ancrage"))
    anchor.installer()
    path = tmp_path / "hifz.json"
    return anchor, HifzStore(str(path)), path


@pytest.mark.parametrize("draft", [PARTIAL, DESCRIPTION])
def test_faithful_but_incomplete_has_no_score_trace_or_memory(local, draft):
    anchor, hifz, path = local
    called = []

    def scope(question, answer):
        called.append((question, answer))
        return False

    before = anchor.etat()
    result = vh.VerifiedHost(fidelity(draft), ancrage=anchor, store=hifz).trace_turn(
        QUESTION, draft, REF, coverage_review=scope)
    after = anchor.etat()

    assert called == [(QUESTION, draft)]
    assert result.fidelity.may_learn and result.guard_allowed and result.manhaj_aligned
    assert result.reason == "coverage_unconfirmed"
    assert result.coverage_confirmed is False and not result.content_verified
    assert not result.trace_accepted and not result.memory_stored
    assert after["solde_public"] == before["solde_public"] == {"hasanat": 0, "dhanb": 0, "manches": 0}
    assert after["tracages"] == before["tracages"] == 0
    assert HifzStore(str(path)).stats()["records"] == 0 and not path.exists()


@pytest.mark.parametrize("review,reason", [
    (None, "coverage_review_missing"),
    (False, "coverage_review_missing"),
    (lambda *_: None, "coverage_unconfirmed"),
    (lambda *_: 1, "coverage_unconfirmed"),
    (lambda *_: {"complete": False}, "coverage_unconfirmed"),
])
def test_missing_or_non_boolean_review_stops_before_ancrage(monkeypatch, review, reason):
    calls = []
    monkeypatch.setattr(vh, "get_ancrage", lambda: calls.append("unexpected ancrage"))
    out = vh.VerifiedHost(fidelity(PARTIAL)).trace_turn(
        QUESTION, PARTIAL, REF, coverage_review=review)
    assert not calls
    assert out.fidelity.may_learn and out.coverage_confirmed is False
    assert (out.content_verified, out.trace_accepted, out.memory_stored) == (False, False, False)
    assert out.reason == reason


def test_scope_exception_is_diagnostic_and_does_not_touch_ancrage(monkeypatch):
    calls = []
    monkeypatch.setattr(vh, "get_ancrage", lambda: calls.append("unexpected ancrage"))

    def broken(question, answer):
        assert (question, answer) == (QUESTION, PARTIAL)
        raise TimeoutError("sensitive fixture detail")

    out = vh.VerifiedHost(fidelity(PARTIAL)).trace_turn(
        QUESTION, PARTIAL, REF, coverage_review=broken)
    assert not calls
    assert not out.content_verified and out.coverage_confirmed is False
    assert out.reason == "coverage_review_error"


def test_fidelity_callback_does_not_also_certify_scope(monkeypatch):
    anchor_calls = []
    monkeypatch.setattr(vh, "get_ancrage", lambda: anchor_calls.append("unexpected ancrage"))
    fn = fidelity(PARTIAL)
    out = vh.VerifiedHost(fn).trace_turn(QUESTION, PARTIAL, REF, coverage_review=fn)
    assert not anchor_calls
    assert out.fidelity.may_learn and out.coverage_confirmed is False and not out.content_verified
    assert out.reason == "coverage_review_not_independent"


def test_unverified_fidelity_not_sent_to_scope_reviewer(monkeypatch):
    calls = []
    monkeypatch.setattr(vh, "get_ancrage", lambda: calls.append("unexpected ancrage"))
    out = vh.VerifiedHost().trace_turn(
        QUESTION, PARTIAL, REF, coverage_review=lambda *_: calls.append("unexpected scope"))
    assert not calls and out.coverage_confirmed is False and not out.content_verified
    assert out.reason == "non_verifie"

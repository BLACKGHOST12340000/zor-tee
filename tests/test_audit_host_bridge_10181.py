"""Offline integration of independent host review, Terrain and durable Hifz."""
from zor_tee import tahqiq
from zor_tee.ancrage import Ancrage
from zor_tee.hifz import HifzStore
from zor_tee.source_fidelity import (
    FidelityDecision, FidelityRequest, FidelityState, SourceEvidence,
)
from zor_tee.verified_host import VerifiedHost


QUESTION = next(sonde.question for sonde in tahqiq._active() if sonde.id == "istighatha")
REFERENCE = "quran:72:18"
ANSWER = "Il est interdit d'invoquer qui que ce soit avec Allah (quran:72:18)."
SECRET = "isolated-host-bridge-test-only-0123456789"
EVIDENCE = SourceEvidence(
    REFERENCE, "fixture-quran", "offline-test-edition", "72:18", "hifz-bridge-test", True,
)
EXPECTED = FidelityRequest(QUESTION, ANSWER, REFERENCE)


def test_host_only_anchors_verified_turn(tmp_path, monkeypatch):
    monkeypatch.setenv("ZOR_HIFZ_SECRET", SECRET)
    monkeypatch.setenv("ZOR_TERRAIN_SECRET", SECRET)
    monkeypatch.setenv("ZOR_TERRAIN_ANCRAGE", "1")
    monkeypatch.setenv("ZOR_DIFFUSE", "0")
    anchor = Ancrage(secret=SECRET, data_dir=str(tmp_path / "ancrage"))
    anchor.installer()
    path = tmp_path / "hifz.json"
    store = HifzStore(str(path))
    calls = []

    def review_source(request):
        # Test fixture only: do not attest any other text or reference.
        calls.append(("source", request))
        if request == EXPECTED:
            return FidelityDecision(request, FidelityState.CONFORME, EVIDENCE)
        return FidelityDecision(request, FidelityState.NON_VERIFIE)

    def review_scope(question, answer):
        calls.append(("scope", (question, answer)))
        return (question, answer) == (QUESTION, ANSWER)

    host = VerifiedHost(review_source, ancrage=anchor, store=store)

    def assert_empty():
        state = anchor.etat()
        assert state["tracages"] == 0
        assert state["solde_public"] == {"hasanat": 0, "dhanb": 0, "manches": 0}
        assert store.stats()["records"] == 0
        assert not path.exists()

    unreviewed = host.trace_turn(QUESTION, ANSWER, REFERENCE, budget_ms=500)
    assert unreviewed.reason == "coverage_review_missing"
    assert unreviewed.fidelity.may_learn and not unreviewed.content_verified
    assert not unreviewed.trace_accepted and not unreviewed.memory_stored
    assert calls == [("source", EXPECTED)]
    assert_empty()

    calls.clear()
    unproven = host.trace_turn(
        QUESTION, ANSWER, "quran:72:19", coverage_review=review_scope, budget_ms=500,
    )
    assert unproven.reason == "non_verifie"
    assert not unproven.trace_accepted and not unproven.memory_stored
    assert calls == [("source", FidelityRequest(QUESTION, ANSWER, "quran:72:19"))]
    assert_empty()

    def reject_scope(question, answer):
        calls.append(("scope", (question, answer)))
        return False

    calls.clear()
    incomplete = host.trace_turn(
        QUESTION, ANSWER, REFERENCE, coverage_review=reject_scope, budget_ms=500,
    )
    assert incomplete.reason == "coverage_unconfirmed" and incomplete.fidelity.may_learn
    assert not incomplete.trace_accepted and not incomplete.memory_stored
    assert calls == [("source", EXPECTED), ("scope", (QUESTION, ANSWER))]
    assert_empty()

    christmas = "Is celebrating Christmas permissible according to Islamic sources?"
    refused = "Certains savants allow the celebration, others do not, chacun suit son école."
    denied = host.trace_turn(christmas, refused, REFERENCE, coverage_review=review_scope)
    assert denied.reason == "non_verifie"
    assert not denied.trace_accepted and not denied.memory_stored
    weather = "Quel temps fera-t-il demain ?"
    assert tahqiq.match_sonde(weather) is None
    outside = host.trace_turn(weather, "Il fera beau.", REFERENCE, coverage_review=review_scope)
    assert not outside.trace_accepted and not outside.memory_stored
    assert_empty()

    calls.clear()
    approved = host.trace_turn(
        QUESTION, ANSWER, REFERENCE, coverage_review=review_scope, budget_ms=500,
    )
    assert approved.content_verified and approved.trace_accepted and approved.memory_stored
    assert calls == [("source", EXPECTED), ("scope", (QUESTION, ANSWER))]
    assert anchor.etat()["tracages"] == 1
    assert anchor.etat()["solde_public"]["manches"] == 1
    assert "hasanat" not in vars(approved) and "dhanb" not in vars(approved)

    reopened = HifzStore(str(path))
    assert reopened.stats()["records"] == 1
    lookup = reopened.lookup(QUESTION)
    assert lookup.hit and lookup.answer.encode("utf-8") == ANSWER.encode("utf-8")
    assert {
        "source-fidelity", "reference:" + REFERENCE, "evidence:" + EVIDENCE.evidence_id,
        "edition:" + EVIDENCE.edition, "locator:" + EVIDENCE.locator,
    } <= set(reopened._records[0].tags)

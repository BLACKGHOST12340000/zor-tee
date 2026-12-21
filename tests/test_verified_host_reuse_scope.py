"""Reusable output coverage: synthetic evidence, real host gates, no network/model."""
import pytest

from zor_tee import verified_host as vh
from test_audit_verified_host_10181 import Q, REF, answer, new, validator_for

QUESTION = "Qu’enseigne la sourate Al-Ikhlâs sur Allah ?"
GOOD = "Allah est Unique. Coran 112:1-4."
BAD = "Allah a un égal dans la divinité (Coran 112:1-4)."
OPTS = dict(chosen_reference="quran:112:1", rejected_reference="quran:112:1",
            chosen_source_ids=["quran:112:1"])


def broken(*_):
    raise TimeoutError("sensitive error")


@pytest.mark.parametrize("required,review", [
    (True, None), (False, False), (True, lambda *_: False),
    (False, lambda *_: False), (False, lambda *_: 1), (True, lambda *_: None),
    (False, broken),
])
def test_refused_scope_no_journal_or_pair(monkeypatch, required, review):
    journal, builds = [], []
    monkeypatch.setattr(vh, "build_dpo_pair", lambda *args: builds.append(args))
    host = vh.VerifiedHost(validator_for(GOOD, BAD))
    opts = dict(require_coverage=required, coverage_review=review)
    gated = host.cognitive_callback(lambda _: GOOD, lambda *_: OPTS["chosen_reference"],
                                    record_evidence=journal.append, **opts)
    with pytest.raises(vh.UnverifiedCognitiveResponse):
        gated(QUESTION)
    assert host.preference(QUESTION, GOOD, BAD, **OPTS, **opts) is None
    assert not journal and not builds


@pytest.mark.parametrize("options", [{}, {"require_coverage": False}])
def test_full_scope_exact_text_both_paths(options):
    events = []
    def scope(question, text):
        events.append(("scope", question, text))
        return (question, text) == (QUESTION, GOOD)

    host = vh.VerifiedHost(validator_for(GOOD, BAD))
    opts = dict(options, coverage_review=scope)
    gated = host.cognitive_callback(lambda _: GOOD, lambda *_: OPTS["chosen_reference"],
                                    record_evidence=lambda d: events.append(("record", d.request.question, d.request.answer)),
                                    **opts)
    assert gated(QUESTION) == GOOD
    assert events == [("scope", QUESTION, GOOD), ("record", QUESTION, GOOD)]
    pair = host.preference(QUESTION, GOOD, BAD, **OPTS, **opts)
    assert pair and pair.coverage_confirmed is True
    assert events[2:] == [("scope", QUESTION, GOOD)]
    assert host.preference(QUESTION, GOOD, BAD, **OPTS, require_coverage=False).coverage_confirmed is None


def test_reviewer_cannot_be_the_validator_or_model_including_bound_methods():
    class Callbacks:
        def model(self, question, *extra):
            return True if extra else GOOD
        def validator(self, request, *extra):
            return True if extra else validator_for(GOOD, BAD)(request)

    callbacks = Callbacks()
    host = vh.VerifiedHost(callbacks.validator)
    journal = []
    for reviewer in [callbacks.model, callbacks.validator]:
        gated = host.cognitive_callback(callbacks.model, lambda *_: OPTS["chosen_reference"],
                                        record_evidence=journal.append, coverage_review=reviewer)
        with pytest.raises(vh.UnverifiedCognitiveResponse):
            gated(QUESTION)
    assert not journal
    assert host.preference(QUESTION, GOOD, BAD, **OPTS, coverage_review=callbacks.validator) is None


@pytest.mark.parametrize("value", [None, 0, 1, "false"])
def test_invalid_coverage_configuration(value):
    host = vh.VerifiedHost(validator_for(GOOD, BAD))
    with pytest.raises(ValueError, match="require_coverage"):
        host.preference(QUESTION, GOOD, BAD, **OPTS, require_coverage=value)
    with pytest.raises(ValueError, match="require_coverage"):
        host.cognitive_callback(lambda _: GOOD, lambda *_: REF,
                                record_evidence=lambda _: True, require_coverage=value)


def test_incomplete_cognitive_output_not_scored(tmp_path, monkeypatch):
    anchor, store = new(tmp_path, monkeypatch)
    anchor.installer()
    text = answer()
    terrain = anchor.terrain_actif()
    journal = []
    terrain.cognitif = vh.VerifiedHost(validator_for(text)).cognitive_callback(
        lambda _: text, lambda *_: REF, record_evidence=journal.append,
        coverage_review=lambda *_: False)
    result = terrain.une_manche(question=Q)
    assert result.erreur_technique and result.hasanat == result.dhanb == 0
    assert not terrain.ledger.entries and not journal
    assert store.stats()["records"] == 0


def test_missing_reviewer_default_refuses_without_model_validator_journal_or_pair():
    calls = []
    def unexpected(*_):
        calls.append("unexpected callback")
        raise AssertionError("unreachable")
    host = vh.VerifiedHost(unexpected)
    gated = host.cognitive_callback(unexpected, unexpected, record_evidence=unexpected)
    with pytest.raises(vh.UnverifiedCognitiveResponse, match="coverage_review_missing"):
        gated(QUESTION)
    assert host.preference(QUESTION, GOOD, BAD, **OPTS) is None
    assert calls == []


def test_cognitive_legacy_requires_explicit_opt_out():
    journal = []
    host = vh.VerifiedHost(validator_for(GOOD, BAD))
    gated = host.cognitive_callback(lambda _: GOOD, lambda *_: OPTS["chosen_reference"],
                                   record_evidence=journal.append, require_coverage=False)
    assert gated(QUESTION) == GOOD and len(journal) == 1

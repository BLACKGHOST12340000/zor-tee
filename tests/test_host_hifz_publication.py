"""A Hifz hit is a draft, never a source for publication."""

from dataclasses import replace
from pathlib import Path

import pytest

from zor_tee import host_observation as obs
from zor_tee.claim_review import ClaimFinding, ClaimSpan
from zor_tee.hifz import HifzStore, LookupResult
from zor_tee.host_hifz_publication import decide_hifz_display
from zor_tee.host_onboarding import SAMPLES
from zor_tee.local_quran import open_tanzil
from zor_tee.source_fidelity import FidelityState as S, SourceEvidence
from zor_tee.targeted_revision import ReviewedOutline

FR_WITH = "Le formulaire est-il accepté avec un badge ?"
FR_WITHOUT = "Le formulaire est-il accepté sans un badge ?"
FR_ANSWER = "Le formulaire est accepté avec un badge."
EN_WITH = "Can I enter the museum with a badge?"
EN_WITHOUT = "Can I enter the museum without a badge?"
EN_ANSWER = "You can enter the museum with a badge."
Q = "Quel est le code du catalogue fictif Atlas ?"
OLD = "Le code du catalogue fictif Atlas est AZ-101."
NEW = "Le code du catalogue fictif Atlas est AZ-202."
REF = "fixture:museum:policy"
PASSAGE = obs.Passage(
    "Fixture: the form is accepted and entry is allowed with a badge only. Atlas: AZ-202.",
    SourceEvidence(REF, "controllable local fixture", "v2", "section 1", "fixture-only", True),
)


@pytest.fixture(autouse=True)
def fixture_secret(monkeypatch):
    monkeypatch.setenv("ZOR_HIFZ_SECRET", "fixture-local-not-production-for-tests-only")


def forbidden(*_):
    pytest.fail("unexpected fallback, mutation or review")


def memory(tmp_path, question, answer):
    path = tmp_path / "hifz.json"
    store = HifzStore(str(path))
    assert store.learn(question, answer)["stored"]
    return store, path


def run(store, question, /, **kwargs):
    options = dict(
        enabled=True, store=store, manifest=SAMPLES["declared_all"],
        coverage_review=lambda _q, _text: True,
        outline_reviewer=lambda draft: ReviewedOutline(
            draft, (ClaimSpan(0, len(draft.answer), REF),), True),
        resolve_passage=lambda key: PASSAGE if key == REF else None,
        judge=lambda request, p: ClaimFinding(request, S.CONFORME, p.evidence),
        propose=forbidden,
    )
    options.update(kwargs)
    return decide_hifz_display(question, **options)


@pytest.mark.parametrize(("language", "with_question", "without_question", "answer"), [
    ("fr", FR_WITH, FR_WITHOUT, FR_ANSWER),
    ("en", EN_WITH, EN_WITHOUT, EN_ANSWER),
])
def test_score_one_is_not_coverage(tmp_path, language, with_question, without_question, answer):
    store, path = memory(tmp_path, with_question, answer)
    assert store.peek(without_question).hit and store.peek(without_question).score == 1.0
    disk = path.read_bytes()
    seen = []

    def check_coverage(q, final):
        seen.append((q, final))
        return q == with_question and final == answer

    kept = run(store, with_question, language=language, coverage_review=check_coverage)
    refused = run(store, without_question, language=language, coverage_review=check_coverage)
    assert (kept.action, kept.review_status, kept.text) == ("kept", "unchanged", answer)
    assert (refused.action, refused.review_status) == ("withheld", "coverage_unconfirmed")
    assert refused.text != answer
    assert seen == [(with_question, answer), (without_question, answer)]
    assert path.read_bytes() == disk and store.stats()["total_hits"] == 0


def test_read_only_even_past_normal_lookup_flush_threshold(tmp_path, monkeypatch):
    store, path = memory(tmp_path, FR_WITH, FR_ANSWER)
    disk = path.read_bytes()
    saved = [r.to_dict() for r in store._records]
    for name in ("_save", "learn", "lookup", "answer"):
        monkeypatch.setattr(store, name, forbidden)
    for _ in range(28):
        assert run(store, FR_WITH).text == FR_ANSWER
    assert [r.to_dict() for r in store._records] == saved
    assert store._unsaved_hits == 0 and path.read_bytes() == disk


def test_peek_sources_are_detached_metadata(tmp_path):
    question = "Que dit le Coran 22:7 au sujet des tombes ?"
    store, _ = memory(tmp_path, question, "Le Coran 22:7 affirme qu’Allah ressuscite ceux qui sont dans les tombes.")
    first = store.peek(question)
    assert first.hit and first.sources
    original = first.sources[0].copy()
    first.sources[0]["textid"] = "fixture:local:other"
    assert store.peek(question).sources[0] == original


@pytest.mark.parametrize("wrong", [None, replace(PASSAGE, evidence=replace(PASSAGE.evidence, reference="fixture:other"))])
def test_missing_and_wrong_source_exclude_memory_hit(tmp_path, wrong):
    store, _ = memory(tmp_path, FR_WITH, FR_ANSWER)
    assert store.peek(FR_WITH).score == 1.0
    out = run(store, FR_WITH, resolve_passage=lambda _: wrong, judge=forbidden, coverage_review=forbidden)
    assert (out.action, out.review_status) == ("withheld", "source_unverified")
    assert out.text != FR_ANSWER


def test_bound_exact_passage_validates_memory_candidate(tmp_path):
    question = "Que dit le Coran 22:7 au sujet des tombes ?"
    answer = "Le Coran 22:7 affirme qu’Allah ressuscite ceux qui sont dans les tombes."
    reference = "quran:22:7"
    store, _ = memory(tmp_path, question, answer)
    source = open_tanzil(Path(__file__).parents[1] / "resources/tanzil/tanzil-uthmani-v1.1-original.txt").get(reference)
    assert source is not None and "يَبْعَثُ" in source.text and "ٱلْقُبُورِ" in source.text
    passage = obs.Passage(source.text, SourceEvidence(
        reference, source.source_url, source.edition, source.locator, source.source_sha256, True))
    seen = []

    def judge(r, p):
        seen.append((r.question, r.answer, r.span.reference, p))
        assert (r.question, r.excerpt, p) == (question, answer, passage)
        return ClaimFinding(r, S.CONFORME, p.evidence)

    out = run(store, question,
              outline_reviewer=lambda d: ReviewedOutline(d, (ClaimSpan(0, len(d.answer), reference),), True),
              resolve_passage=lambda ref: passage if ref == reference else None, judge=judge,
              coverage_review=lambda q, final: (q, final) == (question, answer))
    assert (out.action, out.review_status, out.text) == ("kept", "unchanged", answer)
    assert seen == [(question, answer, reference, passage)]


@pytest.mark.parametrize(("coverage_ok", "action", "status"), [
    (True, "corrected", "suggestion_reviewed"),
    (False, "withheld", "coverage_unconfirmed"),
])
def test_corrected_memory_rechecks_final_scope_and_is_not_stored(tmp_path, coverage_ok, action, status):
    store, path = memory(tmp_path, Q, OLD)
    disk = path.read_bytes()
    checks = []

    def judge(request, p):
        assert request.question == Q and p == PASSAGE
        checks.append(("fidelity", request.excerpt))
        return ClaimFinding(request, S.CONTRADICTOIRE if request.excerpt == OLD else S.CONFORME, p.evidence)

    def coverage(question, final):
        assert question == Q
        checks.append(("scope", final))
        return coverage_ok

    out = run(store, Q, judge=judge, propose=lambda _: NEW, coverage_review=coverage)
    assert (out.action, out.review_status) == (action, status)
    if coverage_ok:
        assert out.text == NEW
    else:
        assert out.text not in (OLD, NEW)
    assert checks == [("fidelity", OLD), ("fidelity", NEW), ("scope", NEW)]
    assert store.peek(Q).answer == OLD and path.read_bytes() == disk and store.stats()["total_hits"] == 0


@pytest.mark.parametrize(("options", "question", "action", "status"), [
    ({"enabled": False}, Q, "disabled", "disabled"),
    ({"enabled": 1}, Q, "disabled", "disabled"),
    ({}, "", "withheld", "invalid_input"),
    ({}, "\ud800", "withheld", "invalid_input"),
    ({}, ["a question"], "withheld", "invalid_input"),
    ({}, "a" * (obs.MAX_TURN + 1), "withheld", "invalid_input"),
    ({"store": object()}, Q, "withheld", "invalid_input"),
    ({"coverage_review": None}, Q, "withheld", "coverage_review_missing"),
    ({"judge": None}, Q, "withheld", "hooks_missing"),
    ({"manifest": SAMPLES["chat"]}, Q, "withheld", "integration_gaps"),
    ({"normalize_hadith_labels": 1}, Q, "withheld", "reference_config_invalid"),
])
def test_readiness_and_bad_input_return_no_candidate_before_peek(tmp_path, monkeypatch, options, question, action, status):
    store = HifzStore(str(tmp_path / "hifz.json"))
    monkeypatch.setattr(store, "peek", forbidden)
    out = run(store, question, **options)
    assert (out.action, out.review_status, out.text) == (action, status, None)


def test_empty_memory_returns_no_candidate(tmp_path):
    store = HifzStore(str(tmp_path / "hifz.json"))
    out = run(store, Q, outline_reviewer=forbidden)
    assert (out.action, out.review_status, out.text) == ("withheld", "hifz_miss", None)


def test_conflicting_memories_return_no_candidate(tmp_path):
    store, path = memory(tmp_path, Q, OLD)
    assert store.learn(Q, NEW)["stored"]
    assert store.peek(Q).conflict
    disk = path.read_bytes()
    out = run(store, Q, outline_reviewer=forbidden)
    assert (out.action, out.review_status, out.text) == ("withheld", "hifz_conflict", None)
    assert path.read_bytes() == disk and store.stats()["total_hits"] == 0


@pytest.mark.parametrize("found", [
    object(),
    LookupResult(hit=1, score=1.0, answer=OLD),
    LookupResult(hit=True, score=1.0, answer=""),
    LookupResult(hit=True, score=1.0, answer="\ud800"),
])
def test_malformed_read_returns_no_candidate(tmp_path, monkeypatch, found):
    store = HifzStore(str(tmp_path / "hifz.json"))
    monkeypatch.setattr(store, "peek", lambda _: found)
    out = run(store, Q, outline_reviewer=forbidden)
    assert (out.action, out.review_status, out.text) == ("withheld", "hifz_candidate_invalid", None)


def test_read_error_returns_no_exception_or_candidate(tmp_path, monkeypatch):
    store, _ = memory(tmp_path, Q, OLD)

    def unavailable(_):
        raise OSError("private store details")

    monkeypatch.setattr(store, "peek", unavailable)
    out = run(store, Q, outline_reviewer=forbidden)
    assert (out.action, out.review_status, out.text) == ("withheld", "hifz_read_error", None)


def test_hifz_language_review_of_remembered_text(tmp_path):
    store,path=memory(tmp_path,FR_WITH,FR_ANSWER)
    disk=path.read_bytes()
    seen=[]
    def review(q,a,loc):
        seen.append((q,a,loc))
        return q==FR_WITH
    assert run(store,FR_WITH,language_review=review).text==FR_ANSWER
    out=run(store,FR_WITHOUT,language_review=review,coverage_review=forbidden)
    assert (out.action,out.review_status)==("withheld","language_unverified")
    assert seen==[(FR_WITH,FR_ANSWER,"fr"),(FR_WITHOUT,FR_ANSWER,"fr")]
    assert FR_ANSWER not in out.text and disk==path.read_bytes()


@pytest.mark.parametrize("opts,status",[
    ({"language_review":None},"language_review_missing"),
    ({"language_review":7},"language_review_missing"),
    ({"language":"zz","language_review":lambda *_:True},"language_invalid"),
])
def test_hifz_configuration_error_precedes_peek(tmp_path,monkeypatch,opts,status):
    store,_=memory(tmp_path,FR_WITH,FR_ANSWER)
    monkeypatch.setattr(store,"peek",forbidden)
    out=run(store,FR_WITH,**opts)
    assert (out.action,out.text,out.review_status)==("withheld",None,status)

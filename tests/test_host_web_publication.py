import pytest

from zor_tee import host_observation, host_publication, web_fallback
from zor_tee.claim_review import ClaimFinding, ClaimSpan
from zor_tee.host_onboarding import SAMPLES
from zor_tee.source_fidelity import FidelityState, SourceEvidence
from zor_tee.targeted_revision import ReviewedOutline

QUESTION = "Quels sont les horaires des bibliothèques Atlas et Horizon ?"
SINGLE = "Quels sont les horaires de la bibliothèque Atlas ?"
CLAIMS = {
    "agenda:atlas": "La bibliothèque Atlas ouvre le mardi.",
    "agenda:horizon": "La bibliothèque Horizon ouvre le jeudi.",
}
URLS = {ref: "https://ville.example/" + ref.split(":")[1] for ref in CLAIMS}
WRONG = "La bibliothèque Atlas ouvre le mercredi."
PASSAGES = {
    ref: host_observation.Passage(
        text, SourceEvidence(ref, "Agenda municipal fictif", "fixture", ref, URLS[ref], True)
    )
    for ref, text in CLAIMS.items()
}


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    monkeypatch.setenv("ZOR_IKHTILAF", "0")
    monkeypatch.setattr(web_fallback, "_WEB_SEARCH_BACKENDS", [])


def forbidden(*_):
    pytest.fail("callback called unexpectedly")


def make_case(order=tuple(CLAIMS), *, question=QUESTION, wrong=False, hits=None):
    calls = {"search": [], "resolve": [], "coverage": []}
    correct = " ".join(CLAIMS[ref] for ref in order)
    draft = correct.replace(CLAIMS["agenda:atlas"], WRONG) if wrong else correct
    if hits is None:
        hits = [{"url": URLS[ref], "content": CLAIMS[ref], "lang": "fr"} for ref in order]

    def provider(query):
        calls["search"].append(query)
        assert query == question
        return hits

    def outline(request):
        offset = 0
        spans = []
        for ref in order:
            claim = WRONG if ref == "agenda:atlas" and WRONG in request.answer else CLAIMS[ref]
            end = offset + len(claim)
            assert request.answer[offset:end] == claim
            spans.append(ClaimSpan(offset, end, ref))
            offset = end + 1
        return ReviewedOutline(request, tuple(spans), True)

    def resolve_web(ref, leads):
        assert type(leads) is tuple
        assert all(type(lead) is host_publication.WebLead for lead in leads)
        calls["resolve"].append((ref, leads))
        # Attest against the independent fixture, never against the excerpt.
        if any(lead.url == URLS[ref] for lead in leads):
            return PASSAGES[ref]

    def judge(request, passage):
        assert passage == PASSAGES[request.span.reference]
        state = FidelityState.CONFORME if request.excerpt == passage.text else FidelityState.CONTRADICTOIRE
        return ClaimFinding(request, state, passage.evidence)

    def coverage(query, text):
        calls["coverage"].append((query, text))
        refs = tuple(CLAIMS) if query == QUESTION else ("agenda:atlas",)
        return all(CLAIMS[ref] in text for ref in refs)

    def run(**overrides):
        options = dict(manifest=SAMPLES["declared_all"], enabled=True, outline_reviewer=outline,
                       resolve_web_passage=resolve_web, search_fn=provider, judge=judge,
                       propose=(lambda _: CLAIMS["agenda:atlas"]) if wrong else forbidden,
                       coverage_review=coverage)
        options.update(overrides)
        return host_publication.decide_web_display(question, draft, **options)

    return run, draft, correct, calls


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("wrong", [False, True])
def test_review_of_all_points_is_independent_of_web_result_order(reverse, wrong):
    refs = tuple(reversed(CLAIMS)) if reverse else tuple(CLAIMS)
    hits = [{"url": URLS[ref], "content": CLAIMS[ref], "lang": "fr"} for ref in refs]
    run, draft, correct, calls = make_case(wrong=wrong, hits=[hits[0], hits[0], hits[1]])
    decision = run()
    assert (decision.action, decision.review_status) == (
        ("corrected", "suggestion_reviewed") if wrong else ("kept", "unchanged")
    )
    assert decision.text == correct and WRONG not in decision.text
    assert calls["search"] == [QUESTION]
    assert calls["coverage"] == [(QUESTION, correct)]
    assert [ref for ref, _ in calls["resolve"]] == list(CLAIMS)
    for _, leads in calls["resolve"]:
        assert [lead.url for lead in leads] == [URLS[ref] for ref in refs]


@pytest.mark.parametrize("wrong", [False, True])
def test_faithful_or_corrected_partial_draft_is_withheld(wrong):
    run, draft, correct, calls = make_case(("agenda:atlas",), wrong=wrong)
    result = run()
    assert (result.action, result.review_status) == ("withheld", "coverage_unconfirmed")
    assert draft not in result.text and correct not in result.text
    assert calls["coverage"] == [(QUESTION, correct)]


def test_one_requested_source_is_enough_and_local_proof_needs_no_search():
    run, draft, _, calls = make_case(("agenda:atlas",), question=SINGLE)
    decision = run(resolve_passage=PASSAGES.get, search_fn=forbidden, resolve_web_passage=forbidden)
    assert (decision.action, decision.text, decision.review_status) == ("kept", draft, "unchanged")
    assert calls["coverage"] == [(SINGLE, draft)]


def test_absent_passage_never_becomes_proof_from_a_snippet():
    run, draft, _, calls = make_case()
    decision = run(resolve_web_passage=lambda *_: None, judge=forbidden, coverage_review=forbidden)
    assert (decision.action, decision.review_status) == ("withheld", "source_unverified")
    assert all(claim not in decision.text for claim in CLAIMS.values())
    assert calls["search"] == [QUESTION]


def test_hybrid_local_and_web_requires_both_passages():
    run, draft, _, calls = make_case()
    decision = run(resolve_passage=lambda ref: PASSAGES[ref] if ref == "agenda:atlas" else None)
    assert (decision.action, decision.text) == ("kept", draft)
    assert calls["search"] == [QUESTION]
    assert [ref for ref, _ in calls["resolve"]] == ["agenda:horizon"]


@pytest.mark.parametrize("option, expected", [
    ({"enabled": False}, ("disabled", "disabled")),
    ({"coverage_review": None}, ("withheld", "coverage_review_missing")),
    ({"resolve_web_passage": None}, ("withheld", "documentary_resolver_missing")),
])
def test_disabled_or_misconfigured_does_not_start_document_retrieval(option, expected):
    run, draft, _, calls = make_case()
    decision = run(search_fn=forbidden, resolve_passage=forbidden, **option)
    assert (decision.action, decision.review_status) == expected
    assert draft != decision.text and not calls["resolve"]


def test_ikhtilaf_conflict_is_reported_without_search(monkeypatch):
    monkeypatch.setenv("ZOR_IKHTILAF", "1")
    run, draft, _, calls = make_case()
    decision = run(search_fn=forbidden, resolve_web_passage=forbidden,
                   judge=forbidden, coverage_review=forbidden)
    assert (decision.action, decision.review_status) == (
        "withheld", "configuration_documentaire_incompatible"
    )
    assert "Atlas" not in decision.text and "Horizon" not in decision.text


def test_empty_discovery_is_searched_only_once_for_both_missing_passages():
    run, draft, _, calls = make_case(hits=[])
    decision = run(resolve_web_passage=forbidden, judge=forbidden, coverage_review=forbidden)
    assert (decision.action, decision.review_status) == ("withheld", "source_unverified")
    assert calls["search"] == [QUESTION] and draft not in decision.text


def test_leads_are_not_reused_between_turns():
    run, draft, _, calls = make_case()
    assert run().action == "kept"
    assert run(search_fn=lambda _: [], resolve_web_passage=forbidden).action == "withheld"
    assert run().text == draft and calls["search"] == [QUESTION, QUESTION]


def test_malformed_coverage_result_cannot_approve_a_partial_answer():
    run, draft, _, _ = make_case(("agenda:atlas",))
    decision = run(coverage_review=lambda *_: "complete")
    assert (decision.action, decision.review_status) == ("withheld", "coverage_unconfirmed")
    assert draft not in decision.text


def test_web_language_review_on_corrected_final():
    run,_,correct,calls=make_case(wrong=True)
    carried=[]
    def language(q,a,loc):
        carried.append((q,a,loc))
        return False
    out=run(language_review=language)
    assert (out.action,out.review_status)==("withheld","language_unverified")
    assert carried==[(QUESTION,correct,"fr")] and calls["coverage"]==[]
    assert run(language_review=lambda q,a,loc:(q,a,loc)==(QUESTION,correct,"fr")).text==correct

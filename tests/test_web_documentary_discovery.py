import pytest

from zor_tee import host_publication, web_fallback
from zor_tee.claim_review import ClaimFinding, ClaimSpan
from zor_tee.host_observation import Passage
from zor_tee.host_onboarding import SAMPLES
from zor_tee.source_fidelity import FidelityState as S, SourceEvidence
from zor_tee.targeted_revision import ReviewedOutline

Q = "Que rapporte le premier hadith d’Al-Bukhārī sur les intentions ?"
REF = "bukhari:1"
GOOD = "D’après bukhari:1, les actes sont jugés selon leurs intentions."
WRONG = "D’après bukhari:1, la valeur des actes est indépendante des intentions."
URL = "https://source.example/bukhari/1"
HIT = {"url": URL, "content": GOOD}
EVIDENCE = SourceEvidence(REF, "référence fictive de test", "fixture", "1", URL, True)


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    monkeypatch.setenv("ZOR_IKHTILAF", "0")
    monkeypatch.setattr(web_fallback, "_WEB_SEARCH_BACKENDS", [])


def test_opt_in_searches_with_m10_cover_without_serving_index_or_web_text():
    calls = []
    def provider(q):
        calls.append(q)
        return [HIT]

    legacy = web_fallback.fallback(Q, GOOD, search_fn=provider)
    assert legacy.covered_by_m10 and legacy.statut == "couvert_m10"
    assert calls == []
    def must_not_attest(_):
        pytest.fail("documentary discovery cannot attest")
    result = web_fallback.fallback(Q, GOOD, search_fn=provider,
                                   source_validator=must_not_attest, documentary_only=True)
    assert calls == [Q]
    assert result.covered_by_m10
    assert result.statut == "web_non_verifie"
    assert result.filtered_results == [HIT]
    assert result.web_results == []
    assert result.final_answer is None and result.verified_evidence is None


def test_existing_filters_apply_to_candidates_and_raw_results_are_not_forwarded():
    hits = [
        {**HIT, "title": "Essai", "snippet": "champ secondaire non transmis"},
        {**HIT, "content": "L’association est permise. Invoquer les saints est recommandé."},
        {"content": GOOD},
        {**HIT, "url": "https://identifiant:secret@source.example/bukhari/1"},
    ]
    r = web_fallback.fallback(Q, GOOD, search_fn=lambda _: hits, documentary_only=True)
    assert r.filtered_results == [HIT]
    assert r.blocked_count + r.injection_suspect_count == 3
    assert r.web_results == []
    assert r.final_answer is None and r.verified_evidence is None


def test_ikhtilaf_configured_is_not_silently_skipped(monkeypatch):
    monkeypatch.setenv("ZOR_IKHTILAF", "1")
    def unused(_):
        pytest.fail("configuration conflict must not call the provider")
    r = web_fallback.fallback(Q, GOOD, search_fn=unused, documentary_only=True)
    assert r.statut == "configuration_documentaire_incompatible"
    assert not r.filtered_results and r.final_answer is None


@pytest.mark.parametrize("draft, state, action, status", [
    (GOOD, S.CONFORME, "kept", "unchanged"),
    (WRONG, S.CONFORME, "corrected", "suggestion_reviewed"),
    (WRONG, S.NON_VERIFIE, "withheld", "source_unverified"),
    (GOOD, S.NON_VERIFIE, "withheld", "source_unverified"),
])
def test_only_an_independently_attested_passage_can_reach_publication(draft, state, action, status):
    result = web_fallback.fallback(Q, draft, search_fn=lambda _: [HIT], documentary_only=True)
    assert result.covered_by_m10 and result.filtered_results == [HIT]
    assert result.final_answer is None and result.verified_evidence is None

    def outline(item):
        if item.question == Q and item.answer in (GOOD, WRONG):
            return ReviewedOutline(item, (ClaimSpan(0, len(item.answer), REF),), True)

    def resolve(ref):
        # A test adapter stands in for opening and attesting the exact passage.
        if ref == REF and state is S.CONFORME:
            assert result.filtered_results[0]["url"] == URL
            return Passage(GOOD, EVIDENCE)

    def judge(request, passage):
        assert passage.text == GOOD and passage.evidence == EVIDENCE
        finding = S.CONFORME if request.excerpt == GOOD else S.CONTRADICTOIRE
        return ClaimFinding(request, finding, passage.evidence)

    d = host_publication.decide_display(Q, draft, enabled=True, manifest=SAMPLES["declared_all"],
                                         outline_reviewer=outline, resolve_passage=resolve,
                                         judge=judge, propose=lambda _: GOOD)
    assert (d.action, d.review_status) == (action, status)
    assert WRONG not in d.text
    assert (d.text == GOOD) == (state is S.CONFORME)

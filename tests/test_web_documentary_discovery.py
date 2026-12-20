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
                                         judge=judge, propose=lambda _: GOOD,
                                         coverage_review=lambda q, text: (q, text) == (Q, GOOD))
    assert (d.action, d.review_status) == (action, status)
    assert WRONG not in d.text
    assert (d.text == GOOD) == (state is S.CONFORME)


@pytest.mark.parametrize("field", ["lang", "language"])
@pytest.mark.parametrize("code", ["fr", "EN", "ar", "pt", "zh"])
@pytest.mark.parametrize("documentary", [True, False])
def test_short_language_tags_are_not_text_claims(field, code, documentary):
    question = "Quels sont les horaires de la bibliothèque de quartier ?"
    hit = {"url": "https://ville.example/bibliotheque",
           "content": "La bibliothèque du quartier ouvre du mardi au samedi."}
    record = {**hit, field: code}
    result = web_fallback.fallback(question, search_fn=lambda _: [record],
                                   documentary_only=documentary)
    assert result.statut == "web_non_verifie"
    assert result.injection_suspect_count == result.blocked_count == 0
    assert result.filtered_results == ([hit] if documentary else [{**record, "_backend": "default"}])
    assert result.final_answer is None and result.verified_evidence is None
    assert record == {**hit, field: code}


@pytest.mark.parametrize("order", [(0, 1), (1, 0)])
def test_short_registered_name_does_not_drop_either_documentary_lead(order):
    hits = [
        {"url": "https://ville.example/atlas", "content": "La bibliothèque Atlas ouvre le mardi."},
        {"url": "https://ville.example/horizon", "content": "La bibliothèque Horizon ouvre le jeudi."},
    ]
    names = ["fr", "local"]
    records = [{**hits[0], "lang": "fr", "_backend": "untrusted"}, {**hits[1], "lang": "fr-FR"}]
    for i in order:
        web_fallback.register_backend(names[i], lambda _, i=i: [records[i]])
    result = web_fallback.fallback("Quels sont les horaires des deux bibliothèques ?",
                                   documentary_only=True)
    assert result.filtered_results == [hits[i] for i in order]
    assert not result.web_results
    assert result.injection_suspect_count == result.blocked_count == 0
    assert result.final_answer is None and result.verified_evidence is None


@pytest.mark.parametrize("field, value", [("lang", "zz"), ("language", "00"),
                                         ("provider", "fr"), ("id", "ar")])
def test_unrecognized_short_metadata_still_gets_filtered(field, value):
    result = web_fallback.fallback(Q, search_fn=lambda _: [{**HIT, field: value}],
                                   documentary_only=True)
    assert result.statut == "aucun_resultat"
    assert result.injection_suspect_count == 1
    assert not result.filtered_results


def test_short_language_tag_does_not_relax_the_minimum_excerpt_length():
    result = web_fallback.fallback(Q, search_fn=lambda _: [{**HIT, "lang": "fr", "content": "ar"}],
                                   documentary_only=True)
    assert not result.filtered_results
    assert result.blocked_count == 1 and result.injection_suspect_count == 0
    assert "P-091" in result.guard_layers_triggered


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("complete", [False, True])
def test_documentary_leads_do_not_replace_question_coverage(reverse, complete):
    question = "Quels sont les horaires des bibliothèques Atlas et Horizon ?"
    claims = {
        "agenda:atlas": "La bibliothèque Atlas ouvre le mardi.",
        "agenda:horizon": "La bibliothèque Horizon ouvre le jeudi.",
    }
    urls = {ref: f"https://ville.example/{ref.split(':')[1]}" for ref in claims}
    hits = [{"url": urls[ref], "content": text, "lang": tag}
            for (ref, text), tag in zip(claims.items(), ("fr", "fr-FR"))]
    if reverse:
        hits.reverse()
    result = web_fallback.fallback(question, search_fn=lambda _: hits, documentary_only=True)
    assert [hit["url"] for hit in result.filtered_results] == [hit["url"] for hit in hits]
    assert result.final_answer is None and result.verified_evidence is None

    refs = tuple(reversed(claims)) if reverse else tuple(claims)
    if not complete:
        refs = refs[:1]
    draft = " ".join(claims[ref] for ref in refs)
    evidence = {ref: SourceEvidence(ref, "Agenda municipal fictif", "fixture",
                                    ref, urls[ref], True) for ref in claims}

    def outline(request):
        spans = []
        offset = 0
        for ref in refs:
            end = offset + len(claims[ref])
            spans.append(ClaimSpan(offset, end, ref))
            offset = end + 1
        return ReviewedOutline(request, tuple(spans), True)

    def resolve(ref):
        # Fixture du registre indépendant : la piste indique où chercher.
        # La preuve ci-dessous provient du registre, pas de l'extrait Web.
        if any(hit["url"] == urls[ref] for hit in result.filtered_results):
            return Passage(claims[ref], evidence[ref])

    def judge(request, passage):
        assert passage.text == request.excerpt
        return ClaimFinding(request, S.CONFORME, passage.evidence)

    def coverage(query, text):
        assert query == question
        return all(claim in text for claim in claims.values())

    def propose(_):
        pytest.fail("a faithful draft does not need correction")

    decision = host_publication.decide_display(
        question, draft, enabled=True, manifest=SAMPLES["declared_all"],
        outline_reviewer=outline, resolve_passage=resolve, judge=judge,
        propose=propose, require_coverage=True, coverage_review=coverage,
    )
    if complete:
        assert (decision.action, decision.review_status) == ("kept", "unchanged")
        assert decision.text == draft
    else:
        assert (decision.action, decision.review_status) == ("withheld", "coverage_unconfirmed")
        assert draft not in decision.text

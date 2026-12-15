"""Offline regression for supplying web snippets only with exact host proof."""
from dataclasses import replace

import pytest

from zor_tee import source_fidelity as sf, web_fallback as web


QUERY = "Quels sont les horaires du musée de quartier ?"
URL = "https://museum.invalid/hours"
ANSWER = "Le musée de quartier ouvre à neuf heures."


@pytest.fixture(autouse=True)
def isolated_backends(monkeypatch):
    monkeypatch.setattr(web, "_WEB_SEARCH_BACKENDS", [])
    monkeypatch.setenv("ZOR_IKHTILAF", "0")


def _attest(request):
    evidence = sf.SourceEvidence(request.reference, "fixture", "v1", "horaires", "fixture-1", True)
    return sf.FidelityDecision(request, sf.FidelityState.CONFORME, evidence)


@pytest.mark.parametrize("url", [None, URL])
def test_unverified_result_is_only_diagnostic(url):
    result = web.fallback(QUERY, search_fn=lambda _: [
        {"content": ANSWER, "url": url, "authenticated": True, "verified": True}
    ])
    assert len(result.filtered_results) == 1
    assert result.statut == "web_non_verifie"
    assert result.final_answer is None and result.verified_evidence is None


def test_attestation_binds_exact_served_text_and_one_source():
    seen = []
    def validator(request):
        seen.append(request)
        return _attest(request)
    result = web.fallback(QUERY, search_fn=lambda _: [
        {"content": " <b>" + ANSWER + "</b> ", "url": URL},
        {"content": "Le musée ouvre demain.", "url": "https://other.invalid/hours"},
    ], source_validator=validator)
    assert result.statut == "web" and result.final_answer == ANSWER
    assert seen == [sf.FidelityRequest(QUERY, ANSWER, URL)]
    assert result.verified_evidence.reference == URL


@pytest.mark.parametrize("validator", [
    lambda request: True,
    lambda request: _attest(replace(request, answer="Autres horaires.")),
    lambda request: replace(_attest(request), state=sf.FidelityState.CONTRADICTOIRE),
    lambda request: replace(_attest(request), evidence=replace(_attest(request).evidence, reference="https://other.invalid")),
])
def test_rejects_wrong_unverified_or_contradictory_attestation(validator):
    result = web.fallback(QUERY, search_fn=lambda _: [{"content": ANSWER, "url": URL}],
                          source_validator=validator)
    assert result.statut == "web_non_verifie"
    assert result.final_answer is None and result.verified_evidence is None


def test_missing_url_does_not_call_validator():
    seen = []
    result = web.fallback(QUERY, search_fn=lambda _: [{"content": ANSWER}],
                          source_validator=lambda request: seen.append(request) or _attest(request))
    assert not seen and result.final_answer is None


def test_provider_failure_distinguished_from_empty_and_partial_search():
    def bad(query):
        raise RuntimeError("synthetic backend failure")
    assert web.fallback(QUERY, search_fn=lambda _: []).statut == "aucun_resultat"
    failed = web.fallback(QUERY, search_fn=bad)
    assert failed.statut == "erreur_fournisseur" and failed.provider_error_count == 1
    web.register_backend("bad", bad)
    web.register_backend("good", lambda _: [{"content": ANSWER, "url": URL}])
    partial = web.fallback(QUERY)
    assert partial.statut == "web_non_verifie" and partial.provider_error_count == 1
    assert partial.final_answer is None


def test_mixed_known_and_unresolved_m10_citations_do_not_serve_candidate():
    candidate = "Le texte mentionne le savoir. (Coran 20:114 ; muslim:55a)"
    result = web.fallback(QUERY, response_candidate=candidate)
    assert result.covered_by_m10
    assert result.m10_unresolved_refs == ["muslim:55a"]
    assert result.answer_origin == "m10_index_only"
    assert candidate not in result.final_answer
    assert result.verified_evidence is None


def test_sampled_m10_candidate_is_never_served_as_complete(monkeypatch):
    monkeypatch.setattr(web, "_FB_MAX_CHARS", 100)
    candidate = "Coran 20:114. " + ANSWER * 5
    result = web.fallback(QUERY, response_candidate=candidate)
    assert result.covered_by_m10 and result.m10_candidate_sampled
    assert result.answer_origin == "m10_index_only"
    assert ANSWER not in result.final_answer
    assert result.verified_evidence is None

"""Structural chain diagnostics do not control publication or provenance."""

import json
import sys
from types import SimpleNamespace

import pytest

from zor_tee import source_fidelity as sf, web_fallback as web


QUERY = "Quel extrait ce catalogue contient-il ?"
URL = "https://document.invalid/extrait"
EXCERPT = "Abdullah ibn Umar reported from Nafi Mawla Ibn Umar from Malik ibn Anas."


def _lead(_query):
    return [{"content": EXCERPT, "url": URL}]


@pytest.fixture(autouse=True)
def isolated_web(monkeypatch):
    monkeypatch.setattr(web, "_WEB_SEARCH_BACKENDS", [])
    monkeypatch.setenv("ZOR_IKHTILAF", "0")


def _analysis(monkeypatch, structurally_acceptable):
    # Intentionally disagree with the legacy name so a consumer of the
    # deprecated attribute cannot make these fixtures pass.
    result = SimpleNamespace(chain_structurally_acceptable=structurally_acceptable,
                             acceptable_as_proof=not structurally_acceptable)
    monkeypatch.setattr(web.isnad, "analyze_chain", lambda _links: result)


def _attestation(request):
    evidence = sf.SourceEvidence(request.reference, "fixture", "v1", "extrait", "fixture-1", True)
    return sf.FidelityDecision(request, sf.FidelityState.CONFORME, evidence)


@pytest.mark.parametrize("documentary_only", [False, True])
@pytest.mark.parametrize("structurally_acceptable", [False, True])
def test_structural_result_does_not_attest_a_web_excerpt(monkeypatch, documentary_only,
                                                       structurally_acceptable):
    _analysis(monkeypatch, structurally_acceptable)
    calls = []
    result = web.fallback(
        QUERY, search_fn=_lead, documentary_only=documentary_only,
        source_validator=(lambda request: calls.append(request) or _attestation(request))
        if documentary_only else None,
    )

    assert result.hadith_chains_structurally_acceptable == int(structurally_acceptable)
    assert result.hadith_chains_rejected == int(not structurally_acceptable)
    assert result.hadith_chains_verified == 0
    assert result.statut == "web_non_verifie"
    assert result.final_answer is None and result.verified_evidence is None
    assert result.answer_origin is None
    assert len(result.filtered_results) == 1 and not calls
    assert len(result.web_results) == int(not documentary_only)


@pytest.mark.parametrize("structurally_acceptable", [False, True])
def test_independent_attestation_still_controls_publication(monkeypatch, structurally_acceptable):
    _analysis(monkeypatch, structurally_acceptable)
    calls = []
    result = web.fallback(QUERY, search_fn=_lead,
                          source_validator=lambda request: calls.append(request) or _attestation(request))

    assert calls == [sf.FidelityRequest(QUERY, EXCERPT, URL)]
    assert result.statut == "web" and result.answer_origin == "web_host_attested"
    assert result.final_answer == EXCERPT
    assert result.verified_evidence == _attestation(calls[0]).evidence
    assert result.hadith_chains_structurally_acceptable == int(structurally_acceptable)
    assert result.hadith_chains_verified == 0


def test_analysis_error_is_diagnostic_only(monkeypatch):
    def unavailable(_links):
        raise RuntimeError("test: structural analyzer not available")

    monkeypatch.setattr(web.isnad, "analyze_chain", unavailable)
    result = web.fallback(QUERY, search_fn=_lead)

    assert result.hadith_chains_rejected == 1
    assert result.hadith_chains_structurally_acceptable == result.hadith_chains_verified == 0
    assert result.statut == "web_non_verifie"
    assert result.final_answer is None and result.verified_evidence is None


def test_cli_legacy_counter_never_reports_text_verification(monkeypatch, capsys):
    _analysis(monkeypatch, True)
    web.register_backend("catalogue", _lead)
    monkeypatch.setattr(sys, "argv", ["zor_tee.web_fallback", QUERY])

    web.cli_main()
    result = json.loads(capsys.readouterr().out)

    assert result["hadith_verified"] == 0
    assert result["hadith_structurally_acceptable"] == 1
    assert result["hadith_rejected"] == 0
    assert result["statut"] == "web_non_verifie" and result["answer_origin"] is None

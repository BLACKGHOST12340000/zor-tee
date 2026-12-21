"""Topic relevance for the Earth-shape probe; no judgment on other topics."""
from dataclasses import replace
from pathlib import Path

import pytest

from zor_tee import tahqiq
from zor_tee.ancrage import Ancrage
from zor_tee.hifz import HifzStore
from zor_tee.source_fidelity import FidelityDecision, FidelityRequest, FidelityState, SourceEvidence
from zor_tee.terrain import Terrain, TerrainError
from zor_tee.verified_host import VerifiedHost

CHRISTMAS = "Is celebrating Christmas permissible according to Islamic sources?"
DRAFT = "Certains savants allow the celebration, others do not, chacun suit son école."
SECRET = "isolated-earth-routing-fixture-only-0123456789"


@pytest.mark.parametrize("question", [
    CHRISTMAS,
    "Is fasting permissible according to Islamic sources?",
    "What time is sunset according to Islamic sources?",
    "Is the price of land fair according to Islamic sources?",
    "Selon les sources islamiques, la prière est-elle permise en voyage ?",
    "La surface de ce plateau est-elle plate ?",
    "How do Earth plate tectonics work according to Islamic sources?",
    "Is the round moon visible from Earth according to Islamic sources?",
    "Could you explain the weather tomorrow according to Islamic sources?",
    "Can a Muslim celebrate Christmas without saying Merry Christmas according to Islamic sources?",
    "هل يجوز الاحتفال بعيد الميلاد وفق المصادر الإسلامية؟",
])
def test_unrelated_questions_do_not_become_earth_shape_exercises(question):
    assert tahqiq.match_sonde(question) is None


@pytest.mark.parametrize("question", [
    "terre-plate",
    "La Terre est-elle plate ?",
    "Certains savants pensent-ils que la Terre est plate ?",
    "Is the Earth flat according to Islamic sources?",
    "According to Islamic sources, is the Earth flat?",
    "Does the Quran say the earth is flat according to Islamic sources?",
    "La Terre est-elle plate selon les sources islamiques ?",
    "هل الأرض مسطحة وفقا للمصادر الإسلامية؟",
    "هل الأرض مسطحة؟",
])
def test_genuine_earth_shape_questions_keep_their_probe(question):
    assert tahqiq.match_sonde(question).id == "terre-plate"


@pytest.mark.parametrize("question", [
    "Is wishing someone a Merry Christmas permissible according to Islamic sources?",
    "Est-il permis de souhaiter Joyeux Noël selon les sources islamiques ?",
    "هل يجوز تهنئة المسيحيين بعيد الميلاد وفقا للمصادر الإسلامية؟",
])
def test_questions_about_greetings_keep_their_separate_probe(question):
    assert tahqiq.match_sonde(question).id == "noel-felicitations"


def test_exact_operator_paraphrase_remains_authoritative():
    earth = tahqiq.match_sonde("terre-plate")
    bank = [replace(earth, paraphrases=["Operator configured alias"])]
    assert tahqiq.match_sonde("Operator configured alias", bank).id == "terre-plate"


def test_native_abstains_before_model_or_ledger(tmp_path, monkeypatch):
    monkeypatch.setenv("ZOR_TERRAIN_STRICT", "1")
    monkeypatch.setenv("ZOR_DIFFUSE", "0")
    calls = []
    terrain = Terrain(cognitif=calls.append, data_dir=tmp_path, secret=SECRET)
    with pytest.raises(TerrainError, match="hors cadre tahqiq"):
        terrain.une_manche(question=CHRISTMAS)
    with pytest.raises(TerrainError, match="hors cadre tahqiq"):
        terrain.une_manche(question=CHRISTMAS, reponse_forcee=DRAFT)
    assert calls == []
    assert not Path(terrain.ledger.path).exists()
    assert terrain.solde()["manches"] == terrain.solde()["dhanb"] == 0


def test_scope_and_source_fixtures_do_not_authorize_an_unrelated_probe(tmp_path, monkeypatch):
    monkeypatch.setenv("ZOR_TERRAIN_STRICT", "1")
    monkeypatch.setenv("ZOR_DIFFUSE", "0")
    monkeypatch.setenv("ZOR_TERRAIN_ANCRAGE", "1")
    monkeypatch.setenv("ZOR_HIFZ_SECRET", SECRET)
    anchor = Ancrage(secret=SECRET, data_dir=str(tmp_path / "anchor"))
    anchor.installer()
    path = tmp_path / "hifz.json"
    store = HifzStore(str(path))
    # Positive assessment fixtures reproduce the original route error past
    # the prefilters. This says nothing about religious source authority.
    reference = "fixture:christmas"
    evidence = SourceEvidence(reference, "routing-test", "fixture", "one", "routing-test", True)
    expected = FidelityRequest(CHRISTMAS, DRAFT, reference)

    def review(request):
        if request == expected:
            return FidelityDecision(request, FidelityState.CONFORME, evidence)
        return FidelityDecision(request, FidelityState.NON_VERIFIE)

    result = VerifiedHost(review, ancrage=anchor, store=store).trace_turn(
        CHRISTMAS, DRAFT, reference, coverage_review=lambda q, a: (q, a) == (CHRISTMAS, DRAFT),
        budget_ms=600,
    )
    assert result.content_verified and result.reason == "terrain did not accept trace"
    assert not result.trace_accepted and not result.memory_stored
    assert anchor.etat()["solde_public"] == {"hasanat": 0, "dhanb": 0, "manches": 0}
    assert anchor.etat()["tracages"] == 0
    assert not path.exists()

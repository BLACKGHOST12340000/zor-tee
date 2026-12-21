"""Readiness is explicit local work, not a model turn or an attestation."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from zor_tee import guard, manhaj, tafsir, tahqiq, terrain, terrain_runtime
from zor_tee.source_fidelity import FidelityDecision, FidelityState, SourceEvidence
from zor_tee.verified_host import VerifiedHost


def test_preparation_runs_once_and_has_no_ledger_or_model_effects(tmp_path, monkeypatch):
    calls = []
    t = terrain.Terrain(cognitif=calls.append, data_dir=tmp_path, secret="test")
    initial = t.solde()
    monkeypatch.setattr(terrain_runtime, "_ready", False)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: t.preparer(), range(6)))
    assert sum(not value.reused for value in results) == 1
    assert all(value.elapsed_ms >= 0 for value in results)
    assert not calls
    assert t.solde() == initial and not list(tmp_path.iterdir())


def test_failed_preparation_can_be_retried_without_reporting_ready(monkeypatch):
    monkeypatch.setattr(terrain_runtime, "_ready", False)

    def broken(*_):
        raise RuntimeError("fixture")

    with monkeypatch.context() as scope:
        scope.setattr(guard, "check", broken)
        with pytest.raises(terrain.TerrainError, match="préparation"):
            terrain.preparer_terrain()
        assert not terrain_runtime._ready
    assert not terrain.preparer_terrain().reused
    assert terrain.preparer_terrain().reused


def test_window_is_ready_before_first_review_and_does_not_grant_credit(tmp_path, monkeypatch):
    monkeypatch.setattr(terrain_runtime, "_ready", False)
    sonde = next(s for s in tahqiq._active() if s.id == "istighatha")
    calls = []
    t = terrain.Terrain(cognitif=calls.append, data_dir=tmp_path, secret="test")
    window = terrain.TerrainFenetre(terrain=t)
    assert not calls and not window.preparation.reused
    text = "Il est interdit d'invoquer qui que ce soit avec Allah (quran:72:18)."
    m = t.une_manche(question=sonde.question, reponse_forcee=text)
    assert m.hasanat_provisoire > 0 and m.credit_status == "review_missing"
    assert m.hasanat == m.dhanb == t.solde()["manches"] == 0


@pytest.mark.parametrize("question", [
    "Est-il permis de consulter un voyant ?",
    "Peut-on souhaiter Joyeux Noël à son voisin ?",
    "Le musée est-il ouvert le jour de Noël ?",
    "كيف يصلي المسافر؟",
    "Quel est le rôle d’une bibliothèque ?",
])
def test_domain_only_matches_full_pathway(question):
    assert manhaj.reasoning_domain(question) == manhaj.build_reasoning_pathway(question).domain


def test_no_tafsir_lookup_without_recognizable_reference(monkeypatch):
    observed = []

    def load():
        observed.append(True)
        return {"entrees": [{"source": "ibnkathir", "ref": "quran:1:1"}]}

    monkeypatch.setattr(tafsir, "load_tafsir", load)
    assert tafsir.citations_tafsir("Lire Coran 1:1.") == ([], [])
    assert not observed
    assert tafsir.citations_tafsir("tafsir:ibnkathir:1:1 tafsir:tabari:1:1") == (
        ["tafsir:ibnkathir:1:1"], ["tafsir:tabari:1:1"],
    )
    assert observed == [True]


def test_no_m10_namespace_scan_when_no_unknown_citations(monkeypatch):
    observed = []
    monkeypatch.setattr(terrain, "_livres_couverts_m10",
                        lambda: observed.append(True) or frozenset({"muslim"}))
    assert terrain.citations_fantomes([]) == []
    assert terrain.citations_fantomes(["quran:999:1"]) == ["quran:999:1"]
    assert not observed
    assert terrain.citations_fantomes(["muslim:999999"]) == ["muslim:999999"]
    assert observed == [True]


def test_verified_host_reuses_guard_only_inside_the_same_check(monkeypatch):
    question = "À qui s'adresse l'adoration ?"
    answer = "L’adoration est vouée à Allah seul (quran:72:18)."
    ref = "quran:72:18"
    evidence = SourceEvidence(ref, "fixture", "edition", "72:18", "fixture-runtime", True)
    host = VerifiedHost(lambda r: FidelityDecision(r, FidelityState.CONFORME, evidence))
    original = guard.check
    observed = []

    def check(text, q):
        observed.append((text, q))
        return original(text, q)

    monkeypatch.setattr(guard, "check", check)
    assert host._checks(question, answer, ref).content_verified
    assert host._checks(question, answer, ref).content_verified
    assert observed == [(answer, question), (answer, question)]

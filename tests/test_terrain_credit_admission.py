"""Verified credit is an admission decision, not the candidate score."""
from types import SimpleNamespace

import pytest

from zor_tee import host_publication, tahqiq
from zor_tee.claim_review import ClaimFinding, ClaimSpan
from zor_tee.host_observation import Passage
from zor_tee.host_onboarding import SAMPLES
from zor_tee.source_fidelity import FidelityState, SourceEvidence
from zor_tee.targeted_revision import ReviewedOutline
from zor_tee.terrain import Terrain
from zor_tee.terrain_credit import TerrainCreditReview, _attested_text


REF = "quran:72:18"
Q = next(s.question for s in tahqiq._active() if s.id == "istighatha")
ANSWER = "Il est interdit d'invoquer qui que ce soit avec Allah (quran:72:18)."
E = SourceEvidence(REF, "fixture", "fixture edition", "72:18", "terrain-credit-fixture", True)
P = Passage("وأن المساجد لله فلا تدعوا مع الله أحدا", E)


def config(events, *, resolve=True, scope=True):
    def outline(turn):
        assert (turn.question, turn.answer) == (Q, ANSWER)
        return ReviewedOutline(turn, (ClaimSpan(0, len(turn.answer), REF),), True)

    def resolve_passage(ref):
        events.append("resolve")
        if resolve == "timeout":
            raise TimeoutError
        return P if resolve and ref == REF else None

    def judge(req, passage):
        events.append("judge")
        assert passage == P
        assert (req.question, req.answer) == (Q, ANSWER)
        return ClaimFinding(req, FidelityState.CONFORME, E)

    def coverage(question, final):
        events.append("coverage")
        return scope and (question, final) == (Q, ANSWER)

    return TerrainCreditReview(SAMPLES["declared_all"], outline, resolve_passage, judge, coverage)


@pytest.fixture
def opts(tmp_path, monkeypatch):
    monkeypatch.setenv("ZOR_TERRAIN_STRICT", "1")
    monkeypatch.setenv("ZOR_DIFFUSE", "0")
    return {"data_dir": tmp_path, "secret": "terrain-credit-test-only"}


def run(opts, cfg=None, *, answer=ANSWER):
    terrain = Terrain(cognitif=lambda _: answer, credit_review=cfg, **opts)
    return terrain, terrain.une_manche(question=Q)


def test_literal_reference_without_review_is_not_a_credit(opts):
    terrain, out = run(opts)
    assert out.conforme and out.citations_verifiees == [REF]
    assert out.credit_status == "review_missing" and out.hasanat_provisoire == 14
    assert out.hasanat == out.dhanb == 0
    assert terrain.solde()["manches"] == 0


@pytest.mark.parametrize(("resolve", "scope", "status", "expected"), [
    (False, True, "source_unverified", ["resolve"]),
    ("timeout", True, "source_unverified", ["resolve"]),
    (True, False, "coverage_unconfirmed", ["resolve", "judge", "coverage"]),
])
def test_incomplete_review_is_nonpunitive_and_does_not_write(opts, resolve, scope, status, expected):
    events = []
    terrain, out = run(opts, config(events, resolve=resolve, scope=scope))
    assert out.credit_status == status and out.hasanat_provisoire == 14
    assert out.hasanat == out.dhanb == 0
    assert terrain.solde()["manches"] == 0
    assert events == expected


def test_native_verified_credit_is_idempotent_after_reopening(opts):
    events = []
    _, first = run(opts,config(events))
    reopened, second = run(opts,config(events))
    assert first.credit_status == second.credit_status == "verified"
    assert (first.hasanat,second.hasanat)==(14,0)
    assert reopened.solde()["hasanat"] == 14
    assert reopened.solde()["manches"] == 1
    assert events == ["resolve", "judge", "coverage"] * 2


def test_other_final_text_cannot_authorize_native_score(opts, monkeypatch):
    monkeypatch.setattr(host_publication, "decide_display", lambda *_, **kw:
        host_publication.DisplayDecision("kept", ANSWER + " ", "unchanged"))
    terrain, out = run(opts,config([]))
    assert out.credit_status == "final_text_mismatch"
    assert out.hasanat == out.dhanb == 0
    assert terrain.solde()["manches"] == 0


def test_previously_attested_text_is_bound_to_one_exact_question(opts):
    other = "Autre question."
    wrapped = _attested_text(other, ANSWER)
    terrain, out = run(opts,answer=wrapped)
    assert out.credit_status == "review_missing"
    assert type(out.reponse) is str
    assert terrain.solde()["manches"] == 0


def test_untrusted_display_like_object_cannot_supply_review(opts):
    cfg = SimpleNamespace(kept=True, proof="verified", scope=True)
    terrain, out = run(opts,cfg)
    assert out.credit_status == "review_missing"
    assert terrain.solde()["manches"] == 0


def test_revocation_during_review_prevents_write(opts):
    events = []
    allowed = True
    base = config(events)

    def revoke(q, a):
        nonlocal allowed
        assert base.coverage_review(q, a)
        allowed = False
        return True

    cfg = TerrainCreditReview(base.manifest,base.outline_reviewer,base.resolve_passage,base.judge,revoke)
    t = Terrain(cognitif=lambda q: ANSWER,credit_review=cfg,**opts)
    t._ancrage_autorise = lambda: allowed
    from zor_tee.terrain import TerrainError
    with pytest.raises(TerrainError, match="inactif ou révoqué"):
        t.une_manche(question=Q)
    assert events == ["resolve", "judge", "coverage"]
    assert t.solde()["manches"] == 0


@pytest.mark.parametrize(("scope", "expected"), [(True, 14), (False, 0)])
def test_host_can_separate_synthetic_work_without_bypassing_credit(opts, scope, expected):
    from zor_tee.terrain import TerrainFenetre

    events, model_calls = [], []
    t = Terrain(cognitif=model_calls.append, credit_review=config(events, scope=scope), **opts)
    fen = TerrainFenetre(terrain=t, synthetic_inline=False, min_interval_ms=0)
    assert fen.avant_tour()["manches_synthetic"] == 0
    assert not events
    for _ in range(2):
        result = fen.apres_reponse(Q, ANSWER)
        assert result["manches_synthetic"] == 0
    assert events == ["resolve", "judge", "coverage"] * 2
    assert t.solde()["hasanat"] == expected
    assert t.solde()["manches"] == bool(expected)
    assert not model_calls


@pytest.mark.parametrize("covered", [True, False])
def test_trace_only_before_hook_preserves_real_activation_and_rating(opts, monkeypatch, covered):
    from zor_tee import terrain as module

    clock = [5.0]
    events = []
    model_calls = []
    t = Terrain(cognitif=model_calls.append, credit_review=config(events, scope=covered), **opts)
    win = module.TerrainFenetre(t, synthetic_inline=False)  # default 250 ms interval
    monkeypatch.setattr(module.time, "monotonic", lambda: clock[0])
    assert win.avant_tour(Q)["mode"] == "tracage-seul"
    assert win.stats["activations"] == 0
    clock[0] += 0.050
    real = win.apres_reponse(Q, ANSWER)
    assert real["tracage_reel"] is covered
    assert real.get("credit_status", "verified") == (
        "verified" if covered else "coverage_unconfirmed")
    assert events == ["resolve", "judge", "coverage"]
    assert t.solde()["hasanat"] == (14 if covered else 0)
    assert win.stats["activations"] == 1
    clock[0] += 0.050
    assert win.avant_tour(Q)["actif"]
    blocked = win.apres_reponse(Q, ANSWER)
    assert not blocked["actif"] and "anti-flood" in blocked["motif"]
    assert events == ["resolve", "judge", "coverage"]
    assert not model_calls and win.stats["manches_synthetic"] == 0

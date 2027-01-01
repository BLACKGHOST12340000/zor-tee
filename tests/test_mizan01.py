"""MIZAN-01: fail-closed configuration and authenticated checked activation."""
import hashlib
import json
from copy import deepcopy
from dataclasses import replace

import pytest
from test_mizan import E, A, B, TRAIN, TEST, fixture_review
from zor_tee import mizan as m


@pytest.mark.parametrize("changes,remove,expected", [
    ({}, "manifest", "review_config_invalid"),
    ({"manifest": {}}, None, "integration_gaps"),
    ({"manifest": {"contract": 1}}, None, "integration_gaps"),
    ({}, "outline_reviewer", "hooks_missing"),
    ({}, "resolve_passage", "hooks_missing"),
    ({}, "judge", "hooks_missing"),
    ({}, "propose", "hooks_missing"),
    ({"coverage_review": None}, None, "review_required"),
    ({"language_review": None}, None, "review_required"),
    ({"language": "xx"}, None, "language_invalid"),
    ({"mode": "invalid"}, None, "mode_invalid"),
    ({"mode": "doctrinal"}, None, "doctrinal_scope_unconfirmed"),
    ({"require_coverage": False}, None, "coverage_required"),
    ({"normalize_hadith_labels": 1}, None, "reference_config_invalid"),
    ({"require_proposition_review": True}, None, "proposition_review_missing"),
    ({"require_independent_quorum": True}, None, "quorum_hooks_missing"),
    ({"require_reviewed_graph": "true"}, None, "proposition_config_invalid"),
    ({"proof_catalogue": object()}, None, "proposition_graph_config_invalid"),
    ({"unexpected": True}, None, "review_config_invalid"),
    ({"enabled": True}, None, "review_required"),
])
def test_invalid_preflight_never_generates(monkeypatch, changes, remove, expected):
    options = fixture_review(**changes)
    if remove:
        del options[remove]
    def forbidden(*args, **kwargs):
        pytest.fail("generation or preparation before preflight")
    monkeypatch.setattr(m, "prepare", forbidden)
    result = m.respond(E, A, "Question ordinaire.", count_tokens=forbidden,
                       generate=forbidden, review=options, enabled=True)
    assert result == m.Result("withheld", None, expected)


def test_review_preflight_is_static():
    options = fixture_review()
    original = deepcopy(options)
    assert m.host_publication.review_preflight("Question", options) is None
    assert options == original


@pytest.mark.parametrize("extra,expected", [
    ({"repair_reported": True}, "repair_store_required"),
    ({"repair_proposer": bool}, "repair_store_required"),
    ({"evolution_store": object()}, "repair_store_required"),
    ({"improvement_store": object()}, "repair_config_invalid")
])
def test_repair_config_before_generate(extra, expected):
    def forbidden(*a, **kw):
        pytest.fail("unexpected generation")
    result = m.respond(E, A, "Question", count_tokens=forbidden,
                       generate=forbidden, review=fixture_review(), enabled=True, **extra)
    assert result == m.Result("withheld", None, expected)


@pytest.fixture
def checked(tmp_path, monkeypatch):
    key = b"test-key"*8
    def score(p, q, j):
        return m.Assessment((100,)*7, False, 100 if p == A else 50)
    score.engine = E
    with monkeypatch.context() as patch:
        patch.setattr(m, "evaluator", lambda *a, **kw: score)
        trial = m.calibrate_checked(E, (A, B), TRAIN, TEST, count_tokens=bool,
                      invoke=str, observe=int, assess=repr, review={}, token_budget=50000)
    receipt = m.save_checked(tmp_path, E, trial, key=key)
    return key, receipt, trial


def test_receipt_provenance(tmp_path, checked):
    key, receipt, trial = checked
    legacy = m.save(tmp_path, E, B, key=key)
    assert legacy != receipt
    assert m.restore(tmp_path, E, legacy, key=key) == B
    assert m.restore_checked(tmp_path, E, receipt, key=key) == B
    body, mac = json.loads((tmp_path/(receipt+".json")).read_bytes())
    assert body["format"] == 2 and body["qualification"] == {
        "trial_sha256": trial.consistency, "dataset_sha256": trial.dataset,
        "rule": trial.rule, "evaluations": trial.evaluations}
    with pytest.raises(m.Refusal, match="checked_profile_required"):
        m.restore_checked(tmp_path, E, legacy, key=key)
    with pytest.raises(m.Refusal, match="identity_or_key"):
        m.restore_checked(tmp_path, E, receipt, key=b"wrong"*8)
    with pytest.raises(m.Refusal, match="identity_or_key"):
        m.restore_checked(tmp_path, replace(E, context=65536), receipt, key=key)
    body["qualification"]["evaluations"] += 1
    altered = m._json([body, mac])
    digest = hashlib.sha256(altered).hexdigest()
    (tmp_path/(digest+".json")).write_bytes(altered)
    with pytest.raises(m.Refusal, match="identity_or_key"):
        m.restore_checked(tmp_path, E, digest, key=key)


@pytest.mark.parametrize("mode", ["valid", "legacy", "disabled", "wrong_key", "bad_readback", "no_review"])
def test_checked_turn(tmp_path, checked, mode):
    from test_host_publication import Q, DRAFT, EXPECTED, TRUE, PASSAGES, SAMPLES, outline, judge
    key, receipt, _ = checked
    if mode == "legacy":
        receipt = m.save(tmp_path, E, B, key=key)
    traces = []
    state = {}
    review = dict(manifest=SAMPLES["declared_all"], outline_reviewer=outline,
                   resolve_passage=PASSAGES.get, judge=judge, propose=lambda _: TRUE,
                   coverage_review=lambda q,a: (q,a)==(Q,EXPECTED),
                   language_review=lambda q,a,lang: lang=="fr")
    if mode == "no_review":
        review.pop("manifest")
    def count(*_):
        traces.append("count")
        return 500
    def invoke(req, role, params):
        traces.append("invoke")
        assert params == {"options": E.options(B), "stream": False}
        state["observation"] = m.Observation(E,req.request_id,role,req.system,req.user,
              req.prompt_tokens,params,mode=="bad_readback")
        return m.Completion(DRAFT,90,"stop",req.request_id)
    def observe(request_id):
        traces.append("observe")
        assert request_id == state["observation"].request_id
        return state["observation"]
    result = m.respond_checked(tmp_path,E,receipt,Q,key=b"wrong"*8 if mode=="wrong_key" else key,
                            count_tokens=count,invoke=invoke,observe=observe,review=review,
                            enabled=mode!="disabled")
    if mode == "valid":
        assert result.action=="corrected" and result.text==EXPECTED and traces==["count","invoke","observe"]
    else:
        assert result.text is None and result.action in ("disabled","withheld")
        assert traces==(["count","invoke","observe"] if mode=="bad_readback" else [])

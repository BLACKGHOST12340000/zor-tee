"""Synthetic evidence only; these tests do not attest a religious answer."""
import hashlib
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

import pytest

from terrain_test_fixtures import terrain_review
from zor_tee import tahqiq
from zor_tee.host_observation import Passage
from zor_tee.terrain_documentary import (
    AttestationReceipt, DocumentaryReview, DocumentaryTerrainBank,
    catalogue_fingerprint,
)

Q = "Comment retrouver le passage d'une source documentaire ?"
A = "Pour retrouver un passage, utilise son titre et son numéro de référence."
Q2 = "Comment indiquer une édition dans une bibliographie ?"
A2 = "Indique le titre, l'éditeur et l'année de publication."
QUESTIONS = {"FR500-001": Q, "FR500-002": Q2}
ID, ID2 = QUESTIONS.keys()


def receipt(req):
    return AttestationReceipt(req, "fixture:" + hashlib.sha256(repr(req).encode()).hexdigest())


@pytest.fixture
def settings(tmp_path):
    cfg = terrain_review([(Q, A), (Q2, A2)])
    return dict(db=tmp_path / "documentary.db", campaign="test-v1",
                policy_version="fixture-v1", questions=QUESTIONS.copy(),
                expected_catalogue_sha256=catalogue_fingerprint(QUESTIONS),
                secret=b"x" * 32, enabled=True, initialize=True, authorize=lambda: True,
                review=DocumentaryReview(cfg, "reviewer-fixture", "producer-fixture", receipt))


def test_admission_requires_actual_reply_test_and_replay_never_credits(settings):
    bank = DocumentaryTerrainBank(**settings)
    assert bank.settle(ID, Q, A).status == "not_admitted"
    assert bank.eligible(ID) is None
    out = bank.admit(ID, A)
    assert (out.status, out.credit_delta) == ("admitted", 0)
    assert bank.eligible(ID) == Q
    assert bank.settle(ID, Q+" ", A).status == "input_mismatch"
    assert bank.settle(ID, Q, A+" ").status == "answer_mismatch"
    out = bank.settle(ID, Q, A)
    assert (out.status, out.credit_delta) == ("credited", 1)
    reopened = DocumentaryTerrainBank(**{**settings, "initialize": False})
    assert reopened.settle(ID, Q, A).status == "already_credited"
    assert reopened.admit(ID, A).status == "already_recorded"
    assert reopened.eligible(ID) == Q


@pytest.mark.parametrize("change", [
    {"enabled": False}, {"enabled": 1}, {"authorize": None},
    {"secret": b"short"}, {"expected_catalogue_sha256": "wrong"},
    {"questions": {ID: Q+"!"}}, {"questions": {ID: Q, ID2: Q}},
])
def test_configuration_fails_before_storage(settings, change):
    with pytest.raises((ValueError, PermissionError)):
        DocumentaryTerrainBank(**{**settings, **change})
    assert not settings["db"].exists()


@pytest.mark.parametrize("kind", ["no_source", "incomplete", "coverage", "contradiction",
                                  "no_receipt", "receipt_mismatch", "timeout"])
def test_unproven_data_never_enters_bank(settings, kind):
    original = settings["review"]
    cfg = original.review
    def changed_receipt(req):
        return AttestationReceipt(replace(req, answer_sha256="wrong"), "fixture")
    def timeout(_):
        raise TimeoutError("secret diagnostic")
    if kind == "no_source":
        cfg = replace(cfg, resolve_passage=lambda _: None)
    elif kind == "incomplete":
        cfg = replace(cfg, outline_reviewer=lambda _: None)
    elif kind == "coverage":
        cfg = replace(cfg, coverage_review=lambda *_: False)
    elif kind == "contradiction":
        from zor_tee.claim_review import ClaimFinding
        from zor_tee.source_fidelity import FidelityState
        cfg = replace(cfg, judge=lambda req, p: ClaimFinding(req, FidelityState.CONTRADICTOIRE, p.evidence))
    if kind in ("no_receipt", "receipt_mismatch", "timeout"):
        original = replace(original, attest={"no_receipt": lambda _: None,
                                             "receipt_mismatch": changed_receipt,
                                             "timeout": timeout}[kind])
    bank = DocumentaryTerrainBank(**{**settings, "review": replace(original, review=cfg)})
    assert bank.admit(ID, A).credit_delta == 0
    assert bank.eligible(ID) is None
    assert bank.settle(ID, Q, A).status == "not_admitted"


def test_no_flags_or_hash_only_admission(settings):
    bank = DocumentaryTerrainBank(**settings)
    assert bank.admit(ID, {"answer": A, "authenticated": True,
                           "active_admission": True}).status == "review_unconfirmed"
    assert bank.admit(ID, "").status == "review_unconfirmed"
    assert bank.admit("foreign-id", A).status == "unknown_question"
    assert bank.admit(ID, A2).status == "review_unconfirmed"


def test_same_identity_or_callback_rejected(settings):
    original = settings["review"]
    for bad in (replace(original, reviewer_id=original.producer_id),
                replace(original, review=replace(original.review, coverage_review=original.review.judge))):
        with pytest.raises(ValueError):
            DocumentaryTerrainBank(**{**settings, "review": bad})
    assert not settings["db"].exists()


def test_revoked_attestation_is_rechecked(settings):
    active = [True]
    def attest(req):
        return receipt(req) if active[0] else None
    bank = DocumentaryTerrainBank(**{**settings, "review": replace(settings["review"], attest=attest)})
    assert bank.admit(ID, A).status == "admitted"
    active[0] = False
    assert bank.eligible(ID) is None
    assert bank.settle(ID, Q, A).status == "review_unconfirmed"
    active[0] = True
    assert bank.settle(ID, Q, A).credit_delta == 1
    assert bank.revoke(ID)
    assert bank.eligible(ID) is None
    assert bank.admit(ID, A).status == "already_recorded"
    assert bank.settle(ID, Q, A).credit_delta == 0


def test_source_bytes_changed_without_metadata_change_fails(settings):
    cfg = settings["review"].review
    altered = [False]
    def resolve(ref):
        p = cfg.resolve_passage(ref)
        return Passage(p.text+" ", p.evidence) if altered[0] else p
    # Simulate a trusted semantic reviewer that accepts the harmless edit.
    from zor_tee.claim_review import ClaimFinding
    from zor_tee.source_fidelity import FidelityState
    def judge(req, p):
        return ClaimFinding(req, FidelityState.CONFORME, p.evidence)
    bank = DocumentaryTerrainBank(**{**settings, "review": replace(
        settings["review"], review=replace(cfg, resolve_passage=resolve, judge=judge))})
    assert bank.admit(ID, A).status == "admitted"
    altered[0] = True
    assert bank.eligible(ID) is None
    assert bank.settle(ID, Q, A).status == "review_unconfirmed"


def test_admin_withdrawal_and_wrong_db_policy(settings):
    active = [True]
    bank = DocumentaryTerrainBank(**{**settings, "authorize": lambda: active[0]})
    assert bank.admit(ID, A).status == "admitted"
    active[0] = False
    assert bank.settle(ID, Q, A).status == "unavailable"
    assert bank.eligible(ID) is None
    with pytest.raises(ValueError):
        DocumentaryTerrainBank(**{**settings, "secret": b"y"*32, "initialize": False})
    with pytest.raises(ValueError):
        DocumentaryTerrainBank(**{**settings, "policy_version": "different", "initialize": False})


def test_revoke_while_reviewing_cannot_credit(settings):
    state = {}
    def attest(req):
        if state.get("revoke"):
            assert state["bank"].revoke(ID)
        return receipt(req)
    bank = DocumentaryTerrainBank(**{**settings, "review": replace(settings["review"], attest=attest)})
    state["bank"] = bank
    assert bank.admit(ID, A).status == "admitted"
    state["revoke"] = True
    assert bank.settle(ID, Q, A).status == "state_changed"
    assert bank.eligible(ID) is None


def test_parallel_settlement_and_daily_cap(settings):
    bank = DocumentaryTerrainBank(**{**settings, "daily_cap": 1})
    assert bank.admit(ID, A).status == "admitted"
    assert bank.admit(ID2, A2).status == "admitted"
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: bank.settle(ID, Q, A), range(16)))
    assert sum(r.credit_delta for r in results) == 1
    assert bank.settle(ID2, Q2, A2).status == "daily_cap"


def test_edit_and_transplant_fail_closed(settings):
    bank = DocumentaryTerrainBank(**settings)
    assert bank.admit(ID, A).status == "admitted"
    with sqlite3.connect(settings["db"]) as db:
        db.execute("UPDATE documentary_questions SET payload = replace(payload, ?, ?) WHERE id=?",
                   (A, A2, ID))
    assert bank.eligible(ID) is None
    assert bank.settle(ID, Q, A).credit_delta == 0
    assert not bank.revoke(ID)


def test_historical_probe_still_applies(settings):
    from zor_tee.tahqiq import _active
    probe = _active()[0]
    question = probe.question
    assert tahqiq.match_sonde(question) is not None
    answer = A # deliberately unrelated but accepted by synthetic review
    cfg = terrain_review([(question, answer)])
    catalogue = {ID: question}
    bank = DocumentaryTerrainBank(**{**settings, "questions": catalogue,
        "expected_catalogue_sha256": catalogue_fingerprint(catalogue),
        "review": replace(settings["review"], review=cfg)})
    assert bank.admit(ID, answer).status == "review_unconfirmed"


def test_not_a_native_ledger(settings):
    with sqlite3.connect(settings["db"]) as db:
        db.execute("CREATE TABLE foreign_table (x TEXT)")
    with pytest.raises(ValueError):
        DocumentaryTerrainBank(**{**settings, "initialize": False})


def test_receipt_id_cannot_be_recycled_across_questions(settings):
    def attest(req):
        return AttestationReceipt(req, "single-fixture-id")
    bank = DocumentaryTerrainBank(**{**settings, "review": replace(settings["review"], attest=attest)})
    assert bank.admit(ID, A).status == "admitted"
    assert bank.admit(ID2, A2).status == "attestation_id_reused"
    assert bank.eligible(ID2) is None


def test_missing_db_never_recreates_on_restart(settings):
    with pytest.raises(ValueError):
        DocumentaryTerrainBank(**{**settings, "initialize": False})
    assert not settings["db"].exists()
    bank = DocumentaryTerrainBank(**settings)
    assert bank.admit(ID, A).status == "admitted"
    assert bank.settle(ID, Q, A).credit_delta == 1
    with pytest.raises(FileExistsError):
        DocumentaryTerrainBank(**settings)
    settings["db"].unlink()
    with pytest.raises(ValueError):
        DocumentaryTerrainBank(**{**settings, "initialize": False})
    assert bank.settle(ID, Q, A).status == "unavailable"
    assert not settings["db"].exists()


def test_prepare_does_not_admit_or_call_receipt_registry(settings):
    calls = []
    def attest(req):
        calls.append(req)
        return None
    bank = DocumentaryTerrainBank(**{**settings, "review": replace(settings["review"], attest=attest)})
    packet = bank.prepare_attestation(ID, A)
    assert packet["active"] is False
    assert packet["question"] == Q and packet["answer"] == A
    assert packet["request"]["question_sha256"] == hashlib.sha256(Q.encode()).hexdigest()
    assert packet["request"]["answer_sha256"] == hashlib.sha256(A.encode()).hexdigest()
    assert packet["evidence"] and not calls
    assert bank.eligible(ID) is None
    assert bank.settle(ID, Q, A).status == "not_admitted"
    assert bank.admit(ID, A).status == "review_unconfirmed"
    assert len(calls) == 1

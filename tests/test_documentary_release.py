"""Release data is inactive; synthetic fixtures exercise the host gate."""
import hashlib
import json
from pathlib import Path
from types import MappingProxyType
from dataclasses import replace

import pytest

from zor_tee import documentary_release as release
from zor_tee.terrain_documentary import AttestationReceipt, DocumentaryReview, catalogue_fingerprint
from terrain_test_fixtures import terrain_review

Q = "Comment retrouver le passage d'une source documentaire ?"
A = "Pour retrouver un passage, utilise son titre et son numéro de référence."
Q2 = "Comment indiquer une édition dans une bibliographie ?"
A2 = "Indique le titre, l'éditeur et l'année de publication."
ID, ID2 = "FR500-001", "FR500-002"


def test_shipped_release_exact_and_inactive():
    candidates = release.load_release()
    assert len(candidates) == 1627
    assert sum(c.quarantined for c in candidates.values()) == 48
    assert sum(not c.quarantined for c in candidates.values()) == 1579
    assert all(c.question and c.answer and c.references for c in candidates.values())
    assert all(not hasattr(c, "attestation_id") for c in candidates.values())
    with pytest.raises(TypeError):
        candidates["new"] = candidates[ID]


def test_manifest_and_part_tampering_fails(tmp_path):
    source = Path(release.__file__).parent
    manifest = source / "documentary_1627_manifest.json"
    target = tmp_path / manifest.name
    target.write_bytes(manifest.read_bytes() + b" ")
    with pytest.raises(ValueError, match="manifest mismatch"):
        release._load_release(tmp_path, release.MANIFEST_SHA256)
    target.write_bytes(manifest.read_bytes())
    first = "documentary_1627_01.json"
    (tmp_path / first).write_bytes((source / first).read_bytes() + b" ")
    with pytest.raises(ValueError, match="candidate file mismatch"):
        release._load_release(tmp_path, release.MANIFEST_SHA256)


@pytest.fixture
def host(tmp_path, monkeypatch):
    rows = MappingProxyType({
        ID: release.ReleaseCandidate(ID, Q, A, ("fixture",), False),
        ID2: release.ReleaseCandidate(ID2, Q2, A2, ("fixture",), True),
    })
    monkeypatch.setattr(release, "_load_release", lambda *_: (
        rows, catalogue_fingerprint({k: c.question for k, c in rows.items()})))
    state = {"attestation": False}
    def attest(req):
        if state["attestation"]:
            return AttestationReceipt(req, "fixture:" + hashlib.sha256(repr(req).encode()).hexdigest())
        return None
    cfg = terrain_review([(Q, A), (Q2, A2)])
    kwargs = dict(db=tmp_path / "campaign.db", campaign="fixture-release",
                  policy_version="fixture-v1", secret=b"x"*32,
                  review=DocumentaryReview(cfg, "reviewer", "producer", attest),
                  authorize=lambda: True, initialize=True, enabled=True)
    return state, kwargs


def test_no_automatic_activation_or_credit(host):
    state, kwargs = host
    with pytest.raises(ValueError, match="explicit host activation"):
        release.DocumentaryReleaseTerrain(**{**kwargs, "enabled": False})
    assert not kwargs["db"].exists()
    terrain = release.DocumentaryReleaseTerrain(**kwargs)
    assert terrain.settle_test(ID, Q, A).status == "not_admitted"
    assert terrain.admit_reviewed(ID).status == "review_unconfirmed"
    state["attestation"] = True
    assert terrain.admit_reviewed(ID2).status == "quarantined"
    assert terrain.settle_test(ID2, Q2, A2).credit_delta == 0
    assert terrain.eligible(ID2) is None
    assert terrain.admit_reviewed(ID).credit_delta == 0
    assert terrain.eligible(ID) == Q
    assert terrain.settle_test(ID, Q, A+"!").status == "answer_mismatch"
    state["attestation"] = False
    assert terrain.settle_test(ID, Q, A).status == "review_unconfirmed"
    state["attestation"] = True
    assert terrain.settle_test(ID, Q, A).credit_delta == 1
    assert terrain.settle_test(ID, Q, A).status == "already_credited"
    assert terrain.revoke(ID)
    assert terrain.settle_test(ID, Q, A).credit_delta == 0
    assert terrain.admit_reviewed("foreign").status == "unknown_question"
    assert terrain.admit_reviewed({"id": ID}).status == "unknown_question"

ALT = "Le titre de l'ouvrage et le numéro du passage permettent de le retrouver."
ALT2 = "Mentionne l'année de parution, l'éditeur et le titre de l'ouvrage."


@pytest.fixture
def reviewed_variant_host(host):
    state, kwargs = host
    # Synthetic finite fixtures only: separate exact per-response attestations
    # configured by the test, never used to attest the shipped religious drafts.
    state["allowed"] = set()
    state["forced"] = {}
    state["on_attest"] = None

    def digest(value):
        return hashlib.sha256(value.encode()).hexdigest()

    def attest(req):
        if state["on_attest"]:
            state["on_attest"](req)
        if req.answer_sha256 not in state["allowed"]:
            return None
        forced = state["forced"].get(req.answer_sha256)
        if callable(forced):
            return forced(req)
        return AttestationReceipt(req, forced or "fixture:" + hashlib.sha256(repr(req).encode()).hexdigest())

    cfg = terrain_review([(Q, A), (Q, ALT), (Q2, A2), (Q2, ALT2)])
    kwargs["review"] = DocumentaryReview(cfg, "reviewer", "producer", attest)
    return state, kwargs, digest


def test_default_credit_for_independently_reviewed_variant(reviewed_variant_host):
    state, kwargs, digest = reviewed_variant_host
    terrain = release.DocumentaryReleaseTerrain(**kwargs)
    assert terrain.prepare_test_attestation(ID, Q, ALT) is None
    assert terrain.settle_test(ID, Q, ALT).status == "not_admitted"
    state["allowed"].add(digest(A))
    assert terrain.admit_reviewed(ID).status == "admitted"
    assert terrain.prepare_test_attestation(ID, Q+"!", ALT) is None
    assert terrain.prepare_test_attestation(ID2, Q2, ALT2) is None
    assert terrain.prepare_test_attestation(ID, Q, "une réponse sans rapport") is None
    packet = terrain.prepare_test_attestation(ID, Q, ALT)
    assert packet and packet["active"] is False
    assert packet["question"] == Q and packet["answer"] == ALT
    assert packet["request"]["answer_sha256"] == digest(ALT)
    assert terrain.settle_test(ID, Q, ALT).status == "answer_mismatch"
    state["allowed"].add(digest(ALT))
    assert terrain.settle_test(ID2, Q2, ALT2).status == "quarantined"
    assert terrain.settle_test(ID, Q+"!", ALT).status == "input_mismatch"
    assert terrain.settle_test(ID, Q, ALT+"!").status == "answer_mismatch"
    # Original v1 low-level API remains exact-only.
    assert terrain._bank.settle(ID, Q, ALT).status == "answer_mismatch"
    assert terrain.settle_test(ID, Q, ALT).credit_delta == 1
    assert terrain.settle_test(ID, Q, A).status == "already_credited"
    assert terrain.settle_test(ID, Q, ALT).credit_delta == 0
    assert terrain.prepare_test_attestation(ID, Q, ALT) is None
    reopened = release.DocumentaryReleaseTerrain(**{**kwargs, "initialize": False})
    assert reopened.settle_test(ID, Q, ALT).status == "already_credited"
    import sqlite3
    with sqlite3.connect(kwargs["db"]) as c:
        row = json.loads(c.execute("SELECT payload FROM documentary_questions WHERE id=?", (ID,)).fetchone()[0])
    assert row["record"]["answer"] == A
    assert row["test_record"]["answer"] == ALT
    assert row["record"]["attestation_id"] != row["test_record"]["attestation_id"]


def test_variant_cannot_reuse_approval_or_bypass_revocation(reviewed_variant_host):
    state, kwargs, digest = reviewed_variant_host
    state["allowed"].update([digest(A), digest(ALT)])
    state["forced"][digest(A)] = "same-receipt"
    state["forced"][digest(ALT)] = "same-receipt"
    terrain = release.DocumentaryReleaseTerrain(**kwargs)
    assert terrain.admit_reviewed(ID).status == "admitted"
    assert terrain.settle_test(ID, Q, ALT).status == "attestation_id_reused"
    state["forced"][digest(ALT)] = lambda req: AttestationReceipt(replace(req, answer_sha256=digest(A)), "invalid")
    assert terrain.settle_test(ID, Q, ALT).status == "answer_mismatch"
    state["forced"].pop(digest(ALT))
    state["allowed"].remove(digest(A))
    assert terrain.prepare_test_attestation(ID, Q, ALT) is None
    assert terrain.settle_test(ID, Q, ALT).status == "review_unconfirmed"
    state["allowed"].add(digest(A))
    state["allowed"].remove(digest(ALT))
    assert terrain.settle_test(ID, Q, ALT).credit_delta == 0
    state["allowed"].add(digest(ALT))
    def revoke_during_review(req):
        if req.answer_sha256 == digest(ALT):
            assert terrain.revoke(ID)
    state["on_attest"] = revoke_during_review
    assert terrain.settle_test(ID, Q, ALT).status == "state_changed"
    assert terrain.settle_test(ID, Q, A).status == "not_admitted"


def test_variants_do_not_override_daily_cap_or_question_replay(reviewed_variant_host, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    state, kwargs, digest = reviewed_variant_host
    # Two admitted non-quarantined fixture questions for this concurrency test.
    rows = MappingProxyType({
        ID: release.ReleaseCandidate(ID, Q, A, ("fixture",), False),
        ID2: release.ReleaseCandidate(ID2, Q2, A2, ("fixture",), False),
    })
    monkeypatch.setattr(release, "_load_release", lambda *_: (
        rows, catalogue_fingerprint({k: c.question for k, c in rows.items()})))
    state["allowed"].update(map(digest, [A, ALT, A2, ALT2]))
    terrain = release.DocumentaryReleaseTerrain(**kwargs, daily_cap=1)
    assert terrain.admit_reviewed(ID).status == "admitted"
    assert terrain.admit_reviewed(ID2).status == "admitted"
    attempts = [A, ALT]*8
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda a: terrain.settle_test(ID, Q, a), attempts))
    assert sum(x.credit_delta for x in results) == 1
    assert terrain.settle_test(ID2, Q2, ALT2).status == "daily_cap"
    assert terrain.settle_test(ID2, Q2, A2).status == "daily_cap"


def test_variant_receipt_id_reserved_for_future_admissions(reviewed_variant_host, monkeypatch):
    state, kwargs, digest = reviewed_variant_host
    rows = MappingProxyType({
        ID: release.ReleaseCandidate(ID, Q, A, ("fixture",), False),
        ID2: release.ReleaseCandidate(ID2, Q2, A2, ("fixture",), False),
    })
    monkeypatch.setattr(release, "_load_release", lambda *_: (
        rows, catalogue_fingerprint({k: c.question for k, c in rows.items()})))
    state["allowed"].update(map(digest, [A, ALT, A2]))
    state["forced"][digest(ALT)] = "variant-receipt-bound-to-id1"
    state["forced"][digest(A2)] = "variant-receipt-bound-to-id1"
    terrain = release.DocumentaryReleaseTerrain(**kwargs)
    assert terrain.admit_reviewed(ID).status == "admitted"
    assert terrain.settle_test(ID, Q, ALT).credit_delta == 1
    assert terrain.revoke(ID)
    assert terrain.admit_reviewed(ID2).status == "attestation_id_reused"


def test_variant_rechecks_reference_receipt_withdrawal_mid_review(reviewed_variant_host):
    state, kwargs, digest = reviewed_variant_host
    state["allowed"].update(map(digest, [A, ALT]))
    terrain = release.DocumentaryReleaseTerrain(**kwargs)
    assert terrain.admit_reviewed(ID).status == "admitted"
    def withdraw_anchor(req):
        if req.answer_sha256 == digest(ALT):
            state["allowed"].discard(digest(A))
    state["on_attest"] = withdraw_anchor
    assert terrain.settle_test(ID, Q, ALT).status == "review_unconfirmed"
    assert terrain.eligible(ID) is None
    state["on_attest"] = None
    state["allowed"].add(digest(A))
    assert terrain.settle_test(ID, Q, ALT).credit_delta == 1


@pytest.mark.parametrize("failure", ["source", "coverage", "contradiction"])
def test_variant_requires_evidence_and_full_coverage(reviewed_variant_host, failure):
    from zor_tee.claim_review import ClaimFinding
    from zor_tee.source_fidelity import FidelityState
    state, kwargs, digest = reviewed_variant_host
    state["allowed"].update(map(digest, [A, ALT]))
    orig = kwargs["review"]
    cfg = orig.review
    # Preserve all checks on the reference; reject only the alternative.
    if failure == "source":
        outline = cfg.outline_reviewer
        alt_ref = outline(type("Draft", (), {"question": Q, "answer": ALT})()).spans[0].reference
        resolve = cfg.resolve_passage
        cfg = replace(cfg, resolve_passage=lambda r: None if r == alt_ref else resolve(r))
    elif failure == "coverage":
        coverage = cfg.coverage_review
        cfg = replace(cfg, coverage_review=lambda q,a: a != ALT and coverage(q,a))
    else:
        judge = cfg.judge
        cfg = replace(cfg, judge=lambda req,p: ClaimFinding(req, FidelityState.CONTRADICTOIRE, p.evidence) if req.answer == ALT else judge(req,p))
    kwargs["review"] = replace(orig, review=cfg)
    terrain = release.DocumentaryReleaseTerrain(**kwargs)
    assert terrain.admit_reviewed(ID).status == "admitted"
    assert terrain.prepare_test_attestation(ID, Q, ALT) is None
    assert terrain.settle_test(ID, Q, ALT).credit_delta == 0
    assert terrain.settle_test(ID, Q, A).credit_delta == 1


def test_oversized_variant_never_credits_or_poisoned_ledger(reviewed_variant_host, monkeypatch):
    from zor_tee import terrain_documentary
    import sqlite3
    state, kwargs, digest = reviewed_variant_host
    state["allowed"].update(map(digest, [A, ALT]))
    terrain = release.DocumentaryReleaseTerrain(**kwargs)
    assert terrain.admit_reviewed(ID).status == "admitted"
    with sqlite3.connect(kwargs["db"]) as c:
        previous = c.execute("SELECT payload FROM documentary_questions WHERE id=?", (ID,)).fetchone()[0]
    # Keep the reference readable and a normal exact settlement possible,
    # but do not permit a larger second review record.
    monkeypatch.setattr(terrain_documentary, "_MAX_ROW", len(previous) + 32)
    assert terrain.settle_test(ID, Q, ALT).status == "unavailable"
    with sqlite3.connect(kwargs["db"]) as c:
        assert c.execute("SELECT payload FROM documentary_questions WHERE id=?", (ID,)).fetchone()[0] == previous
    assert terrain.eligible(ID) == Q
    assert terrain.settle_test(ID, Q, A).credit_delta == 1

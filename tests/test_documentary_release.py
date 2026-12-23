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

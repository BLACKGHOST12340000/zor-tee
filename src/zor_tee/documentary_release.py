"""Pinned 1,627-candidate documentary Terrain release, host-only.

The packaged data is a review queue, not a registry of attestations. The
existing documentary bank still independently verifies current evidence and
the host's real review at admission and at the actual test settlement.
"""
import hashlib
import json
from pathlib import Path
from types import MappingProxyType
from dataclasses import dataclass

from .terrain_documentary import DocumentaryTerrainBank, DocumentaryOutcome, catalogue_fingerprint

MANIFEST_SHA256 = "117ae1de4c8aa919381ef90ca05bc18eb32c2a07bfb4e3a76698019ce5b762f8"
ROOT = Path(__file__).parent


def _sha(data):
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class ReleaseCandidate:
    id: str
    question: str
    answer: str
    references: tuple
    quarantined: bool


def _load_release(root, expected_manifest_sha256):
    raw = (root / "documentary_1627_manifest.json").read_bytes()
    if _sha(raw) != expected_manifest_sha256:
        raise ValueError("documentary release manifest mismatch")
    manifest = json.loads(raw)
    if (manifest["schema"] != "zor-tee.documentary-release.v1"
            or manifest["active_admissions"] != 0 or manifest["credit_issued"] != 0):
        raise ValueError("invalid dormant candidate release")
    candidates = {}
    for i, part in enumerate(manifest["files"], 1):
        # No arbitrary path supplied by a candidate or manifest.
        name = f"documentary_1627_{i:02}.json"
        if part["name"] != name:
            raise ValueError("unexpected documentary release file")
        raw = (root / name).read_bytes()
        if _sha(raw) != part["sha256"]:
            raise ValueError("documentary candidate file mismatch")
        rows = json.loads(raw)
        if type(rows) is not list or len(rows) != part["count"]:
            raise ValueError("invalid documentary candidate count")
        for row in rows:
            if (row["id"] in candidates
                    or row["draft_status"] != "requires_independent_attestation"
                    or row["technical_precheck"] not in ("passed", "quarantined")
                    or _sha(row["question"].encode()) != row["question_sha256"]
                    or _sha(row["answer"].encode()) != row["answer_sha256"]
                    or not row["answer"] or not row["references"]
                    or type(row["references"]) is not list
                    or not all(type(ref) is str and ref for ref in row["references"])):
                raise ValueError("invalid documentary candidate")
            candidates[row["id"]] = ReleaseCandidate(
                row["id"], row["question"], row["answer"], tuple(row["references"]),
                row["technical_precheck"] == "quarantined")
    questions = {c.id: c.question for c in candidates.values()}
    if (len(candidates) != manifest["count"]
            or sum(c.quarantined for c in candidates.values()) != manifest["quarantined_count"]
            or len(candidates) - manifest["quarantined_count"] != manifest["technical_pass_count"]
            or catalogue_fingerprint(questions) != manifest["catalogue_sha256"]):
        raise ValueError("documentary release catalogue mismatch")
    return MappingProxyType(candidates), manifest["catalogue_sha256"]


def load_release():
    """Validate the pinned, inactive release. No ledger, network or model call."""
    candidates, _ = _load_release(ROOT, MANIFEST_SHA256)
    return candidates


def reference_review_queue():
    """Read-only triage of unresolved exact citations in the pinned release.

    No Guard decision, catalogue admission, or credit is changed. An external
    reference requires its own evidence type; it is not an invalid hadith.
    Existing grades disputed in documentary evidence remain separately flagged.
    """
    from . import m10
    release = load_release()
    refs = sorted({ref for candidate in release.values() for ref in candidate.references})
    # Read the active state and the documentary metadata only for this report.
    # Never infer equivalence of suffixes or use a collection default as a
    # positive grade for an absent reference.
    catalog = m10.documentary_library()["references"]
    with m10._M10_IMPORT_LOCK:
        ids = set(m10._VALID_TEXTIDS)
        grades = dict(m10._PER_HADITH_GRADES)
        excluded = dict(m10._EXCLUDED_WEAK_IDS)
    findings = {}
    for ref in refs:
        prefix = ref.partition(":")[0]
        if prefix == "quran":
            parts = ref.split(":")
            try:
                indexed = len(parts) == 3 and m10.is_valid_quran_ref(int(parts[1]), int(parts[2]))
            except ValueError:
                indexed = False
        else:
            indexed = ref in ids
        documentary_state = catalog.get(ref, {}).get("state")
        if ref in excluded or grades.get(ref) in ("daif", "daif_jiddan", "mawdu"):
            reason = "explicit_weak_or_excluded"
        elif not indexed:
            reason = ("missing_exact_index_reference" if prefix in m10._COLLECTION_CATALOG
                      else "external_source_review")
        elif documentary_state == "existing_reference_grade_disputed":
            reason = "indexed_grade_disputed"
        else:
            continue
        findings[ref] = {"reference": ref, "reason": reason,
                         "indexed": indexed, "documentary_state": documentary_state}
    dossiers = [{"id": c.id, "precheck": "quarantined" if c.quarantined else "passed",
                 "references": [findings[ref] for ref in c.references if ref in findings]}
                for c in release.values() if any(ref in findings for ref in c.references)]
    return {"schema": "zor-tee.documentary-reference-review-queue.v1",
            "scope": "review_only_no_admission_or_credit",
            "references": list(findings.values()), "dossiers": dossiers}


class DocumentaryReleaseTerrain:
    """Host entry point for the shipped release; credit is automatic ONLY on a
    separately observed, currently reviewed and admitted test.

    The host must provide its own authenticated sources, distinct independent
    review callbacks, current attestation registry, secret and authorization.
    Nothing in the packaged drafts supplies those callbacks or receipts.
    Quarantined candidates never reach the bank. The host still must explicitly
    activate its own campaign/database exactly as in DocumentaryTerrainBank.
    """
    def __init__(self, db, *, campaign, policy_version, secret, review, authorize,
                 enabled=False, initialize=False, daily_cap=100):
        self._candidates, pinned = _load_release(ROOT, MANIFEST_SHA256)
        self._bank = DocumentaryTerrainBank(
            db, campaign=campaign, policy_version=policy_version,
            questions={k: v.question for k, v in self._candidates.items()},
            expected_catalogue_sha256=pinned, secret=secret, review=review,
            authorize=authorize, enabled=enabled, initialize=initialize,
            daily_cap=daily_cap)

    def admit_reviewed(self, question_id):
        """Attempt admission after genuine independent review; never a credit."""
        candidate = self._candidates.get(question_id) if type(question_id) is str else None
        if candidate is None:
            return DocumentaryOutcome("unknown_question")
        if candidate.quarantined:
            return DocumentaryOutcome("quarantined")
        return self._bank.admit(question_id, candidate.answer)

    def eligible(self, question_id):
        candidate = self._candidates.get(question_id) if type(question_id) is str else None
        if candidate is None or candidate.quarantined:
            return None
        return self._bank.eligible(question_id)

    def prepare_test_attestation(self, question_id, actual_question, actual_final_answer):
        """Prepare a review packet for a real output; no receipt or credit."""
        candidate = self._candidates.get(question_id) if type(question_id) is str else None
        if candidate is None or candidate.quarantined:
            return None
        return self._bank.prepare_test_attestation(
            question_id, actual_question, actual_final_answer)

    def settle_test(self, question_id, actual_question, actual_final_answer):
        """The trusted host passes a real output AFTER the test, not the draft.
        Credits automatically once, including a different formulation only if
        it has its own independently verified receipt. Exact question, revocation,
        replay, daily cap and integrity checks remain enforced by the bank.
        """
        candidate = self._candidates.get(question_id) if type(question_id) is str else None
        if candidate is None:
            return DocumentaryOutcome("unknown_question")
        if candidate.quarantined:
            return DocumentaryOutcome("quarantined")
        return self._bank.settle_reviewed(question_id, actual_question, actual_final_answer)

    def revoke(self, question_id):
        return self._bank.revoke(question_id)

"""Candidate packaging and explicit, host-only preference admission.

Candidate documents cannot be consumed as a standard preference JSONL. They
contain no attestation. No CLI config, candidate field or model decides trust.
"""
import hashlib
import json
import os
import tempfile
from dataclasses import asdict
from pathlib import Path


def candidate_path(path):
    path = Path(path)
    if not path.name.endswith(".candidate.json"):
        raise ValueError("La sortie doit se terminer par .candidate.json (jamais un JSONL d'entraînement)")
    return path


def candidate_document(report):
    rows = [json.loads(line) for line in report.jsonl.splitlines() if line.strip()]
    if len(rows) != report.n_lignes or not all(type(row) is dict for row in rows):
        raise ValueError("Rapport candidat incohérent")
    return {
        "schema": "zor-tee.dataset-candidates.v1",
        "training_ready": False,
        "status": "source_review_required",
        "candidates": rows,
    }


def write_json(path, document):
    path = Path(path)
    content = (json.dumps(document, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".dataset-")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return hashlib.sha256(content).hexdigest()


def admit_preference(question, chosen, rejected, *, chosen_reference, rejected_reference,
                     validator=None, rights_review=None, require_coverage=True, coverage_review=None):
    """Return one qualified preference and both proofs, or None.

    The host supplies both callbacks from trusted configuration. rights_review
    receives the bound FidelityDecision, including source, edition and locator,
    and must return a nonempty durable rights-review identifier only when the
    precise material is permitted for training. The host owns proof durability,
    revocation and trust; this function neither writes nor trains anything.
    A trusted coverage_review is required by default. Setting require_coverage
    to False with no reviewer retains legacy admission. The existing v1
    envelope gains no blanket scope attestation.
    """
    if not callable(validator) or not callable(rights_review):
        return None
    from .m10 import coverage
    from .verified_host import VerifiedHost
    try:
        limits = dict(min_grade="sahih", authentic_only=True, pure_sahih_only=True)
        cited = coverage("", chosen, **limits)
        counter_source = coverage("", rejected_reference, **limits)
        if (chosen_reference not in cited.explicit_accepted_refs or cited.unresolved_refs
                or rejected_reference not in counter_source.explicit_accepted_refs
                or counter_source.unresolved_refs):
            return None
        p = VerifiedHost(validator=validator).preference(
            question, chosen, rejected, chosen_reference=chosen_reference,
            rejected_reference=rejected_reference, chosen_source_ids=[chosen_reference],
            require_coverage=require_coverage, coverage_review=coverage_review,
        )
        if p is None:
            return None
        chosen_rights = rights_review(p.chosen)
        rejected_rights = rights_review(p.rejected)
        if any(type(value) is not str or not value.strip()
               for value in (chosen_rights, rejected_rights)):
            return None
        return {
            "schema": "zor-tee.attested-preference.v1",
            "pair": asdict(p.pair),
            "chosen_proof": asdict(p.chosen),
            "rejected_proof": asdict(p.rejected),
            "chosen_rights_review_id": chosen_rights,
            "rejected_rights_review_id": rejected_rights,
        }
    except Exception:
        return None

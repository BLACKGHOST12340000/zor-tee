"""Prepare DPO records and count supplied examples. No model training occurs here."""

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional

from zor_tee.guard import check as guard_check
from zor_tee.m10 import coverage


@dataclass
class DNAConfig:
    """Configuration for the DNA Learner."""
    min_stability: float = 0.8
    gate_p035: bool = True  # When enabled, require M10 coverage and a passing Guard verdict.


@dataclass
class DNAResult:
    """Result of DNA evaluation."""
    dna_active: bool
    covered_by_m10: bool
    textids: List[str] = field(default_factory=list)
    action: str = ""
    message: str = ""
    # v10.9.7 (stress expert 2) : verdict guard exposé au consommateur — une
    # réponse couverte par M10 peut VIOLER le guard (shirk sur query shirk) ;
    # le champ le rend visible au lieu d'un action="none" muet.
    guard_blocked: Optional[bool] = None


@dataclass
class DPOPair:
    """A DPO preference record; passing the gate does not certify source fidelity."""
    pair_id: str
    question: str
    chosen: str
    rejected: str
    chosen_source_ids: List[str]
    gate_p035_passed: bool
    created: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


def evaluate(query: str, response: str, config: DNAConfig = None) -> DNAResult:
    """Evaluate a response and activate DNA if M10 does not cover it.

    v10.9.7 (stress experts 2-3) : la couverture M10 par MOT-CLÉ de la requête
    ne présage pas de la conformité de la RÉPONSE — « Shirk » dans la query
    court-circuitait l'évaluation même si la réponse endossait le shirk. Le
    guard est désormais consulté : une réponse bloquée ne déclenche jamais la
    génération DPO."""
    if config is None:
        config = DNAConfig()

    m10_result = coverage(query, response, authentic_only=True)

    from . import guard as _guard
    g = _guard.check(response, query)
    if g.allowed and g.review:
        return DNAResult(dna_active=False, covered_by_m10=m10_result.covered,
                         textids=m10_result.textids, action="guard_review", guard_blocked=False,
                         message="Human review required before preparing a preference.")
    if m10_result.covered:
        if not g.allowed:
            return DNAResult(
                dna_active=False,
                covered_by_m10=True,
                textids=m10_result.textids,
                action="guard_blocked",
                guard_blocked=True,
                message=(
                    "Query covered by M10 corpus, but the response violates the "
                    "guard (%s) — no DPO pair is generated from a non-orthodox response."
                    % "; ".join(g.reasons[:2])
                ),
            )
        return DNAResult(
            dna_active=False,
            covered_by_m10=True,
            textids=m10_result.textids,
            action="none",
            guard_blocked=False,
            message="M10 reports coverage and Guard allows the response; source fidelity was not checked.",
        )

    # v10.9.7 (stress expert 2) : hors couverture M10, le guard reste la
    # dernière barrière — une réponse déviante (« Jesus est Dieu » sur une
    # query hors corpus) n'active jamais le générateur DPO.
    if not g.allowed:
        return DNAResult(
            dna_active=False,
            covered_by_m10=False,
            action="guard_blocked",
            guard_blocked=True,
            message=(
                "Response violates the guard (%s) — no DPO pair is generated "
                "from a non-orthodox response." % "; ".join(g.reasons[:2])
            ),
        )

    return DNAResult(
        dna_active=True,
        covered_by_m10=False,
        textids=[],
        action="generate_dpo_pairs",
        guard_blocked=False,
        message=(
            "Response is not covered by M10. "
            "DPO preparation suggested; validate source provenance before training."
        ),
    )


def build_dpo_pair(
    question: str,
    chosen: str,
    rejected: str,
    chosen_source_ids: Optional[List[str]],
    config: DNAConfig = None,
) -> Optional[DPOPair]:
    """Build a DPO preference record; neither verify entailment nor train a model.

    Non-text and blank responses are invalid regardless of the gate setting.
    ``None`` source IDs still mean no supplied sources. Valid source IDs retain
    first-seen order; repeats do not add provenance. Enabling the gate
    requires M10 coverage, a passing Guard verdict and at least one matching
    ID; matching is not a claim-to-source fidelity check.

    New pair IDs identify the complete question/chosen/rejected preference,
    rather than the old question/chosen key. Re-export stored records to
    migrate IDs. Timestamp and source metadata do not affect identity.
    """
    if config is None:
        config = DNAConfig()

    for label, response in (("chosen", chosen), ("rejected", rejected)):
        if not isinstance(response, str):
            raise TypeError(f"build_dpo_pair: {label} must be a string")
        if not response.strip():
            raise ValueError(f"build_dpo_pair: {label} must not be blank")

    if chosen.strip().lower() == rejected.strip().lower():
        raise ValueError(
            "build_dpo_pair: chosen et rejected sont identiques après "
            "normalisation (strip/lower) — paire DPO sans signal refusée "
            "(fail-closed, audit A12)"
        )

    if chosen_source_ids is None:
        chosen_source_ids = []
    if not isinstance(chosen_source_ids, (list, tuple)) or not all(
        isinstance(tid, str) for tid in chosen_source_ids
    ):
        raise TypeError("build_dpo_pair: chosen_source_ids must be a sequence of strings or None")

    m10_result = coverage(question, chosen, authentic_only=True)

    if config.gate_p035 and not m10_result.covered:
        return None

    # Double safety gate: the chosen response must ALSO pass all 18 guard layers
    if config.gate_p035:
        guard_verdict = guard_check(chosen, question)
        if not guard_verdict.allowed or guard_verdict.review:
            return None

    covered_ids = set(m10_result.textids)
    valid_ids = list(dict.fromkeys(tid for tid in chosen_source_ids if tid in covered_ids))
    if config.gate_p035 and not valid_ids:
        return None

    identity = json.dumps(
        ["dpo-preference-v2", question, chosen, rejected], ensure_ascii=False,
        separators=(",", ":"),
    )
    pair_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16]

    return DPOPair(
        pair_id=pair_id,
        question=question,
        chosen=chosen,
        rejected=rejected,
        chosen_source_ids=valid_ids,
        gate_p035_passed=bool(config.gate_p035),
    )


def compute_direction(
    verified_examples: List[Dict],
    derived_examples: List[Dict],
    config: DNAConfig = None,
) -> Dict:
    """Count caller-supplied entries: len(verified) / len(verified + derived).

    The two lists are labels supplied by the caller. Entries are not verified
    or deduplicated, and fields such as ``verified`` do not affect counting.
    ``stable`` means the ratio passed the configured threshold, not that the
    corpus is true or that a model is stable. No activations or model weights
    are inspected or changed. A missing list (None) counts as zero.
    """
    if config is None:
        config = DNAConfig()

    # v10.9.15 (audit chercheurs A12c) : validation de type stricte — une str
    # n'est PAS une liste d'exemples ; tout conteneur non-liste est refusé.
    if verified_examples is not None and not isinstance(verified_examples, list):
        raise TypeError(
            "verified_examples doit être une list (reçu %s)"
            % type(verified_examples).__name__
        )
    if derived_examples is not None and not isinstance(derived_examples, list):
        raise TypeError(
            "derived_examples doit être une list (reçu %s)"
            % type(derived_examples).__name__
        )

    n_verified = len(verified_examples) if verified_examples is not None else 0
    n_derived = len(derived_examples) if derived_examples is not None else 0
    total = n_verified + n_derived

    score = n_verified / total if total else 0.0
    return {
        "direction_score": round(score, 4),
        "stable": bool(total) and score >= config.min_stability,
        "n_verified": n_verified,
        "n_derived": n_derived,
        "gpu_required": False,
        "method": "caller_supplied_label_ratio",
        "provenance_verified": False,
        "model_weights_modified": False,
    }

"""DNA module: Truth DNA Learner - helpers for uncovered topics.

When M10 does not cover a response, the DNA module provides indicators
and helpers for DPO (Direct Preference Optimization) pair preparation.

IMPORTANT: These are helper functions, not a complete training pipeline.
- evaluate() returns an activation indicator; it does NOT generate DPO data.
- build_dpo_pair() validates and structures a pair; it does NOT train a model.
- compute_direction() computes a simple ratio score; it is NOT representation
  engineering and requires no GPU.

The gate is absolute: the 'chosen' response must have valid M10 textids,
or no pair is generated.
"""

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from zor_tee.m10 import coverage, M10Result


@dataclass
class DNAConfig:
    """Configuration for the DNA Learner."""
    min_stability: float = 0.8
    gate_p035: bool = True  # Absolute: chosen must have M10 textids


@dataclass
class DNAResult:
    """Result of DNA evaluation."""
    dna_active: bool
    covered_by_m10: bool
    textids: List[str] = field(default_factory=list)
    action: str = ""
    message: str = ""


@dataclass
class DPOPair:
    """A DPO training pair."""
    pair_id: str
    question: str
    chosen: str
    rejected: str
    chosen_source_ids: List[str]
    gate_p035_passed: bool
    created: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


def evaluate(query: str, response: str, config: DNAConfig = None) -> DNAResult:
    """Evaluate a response and activate DNA if M10 does not cover it.

    Args:
        query: The question.
        response: The response to evaluate.
        config: DNA configuration (optional).

    Returns:
        DNAResult with activation status.
    """
    if config is None:
        config = DNAConfig()

    m10_result = coverage(query, response)

    if m10_result.covered:
        return DNAResult(
            dna_active=False,
            covered_by_m10=True,
            textids=m10_result.textids,
            action="none",
            message="Response is covered by M10 corpus.",
        )

    return DNAResult(
        dna_active=True,
        covered_by_m10=False,
        textids=[],
        action="generate_dpo_pairs",
        message=(
            "Response is not covered by M10. "
            "DNA Learner activated to generate DPO pairs from authentic sources."
        ),
    )


def build_dpo_pair(
    question: str,
    chosen: str,
    rejected: str,
    chosen_source_ids: List[str],
    config: DNAConfig = None,
) -> Optional[DPOPair]:
    """Build a DPO pair with the P-035 gate.

    The gate is absolute: if the chosen response does not have valid M10 textids,
    no pair is generated. This prevents the model from learning incorrect responses.

    Args:
        question: The question.
        chosen: The correct response.
        rejected: The incorrect response.
        chosen_source_ids: Source textids for the chosen response.
        config: DNA configuration (optional).

    Returns:
        DPOPair if the gate passes, None otherwise.
    """
    if config is None:
        config = DNAConfig()

    # Check M10 coverage of the chosen response
    m10_result = coverage(question, chosen)

    # Gate P-035: chosen must have valid M10 textids
    if config.gate_p035 and not m10_result.covered:
        return None

    # Also verify the provided source_ids are valid
    # Strict: every provided id must be in m10_result.textids.
    # The "or m10_result.covered" loophole is removed — coverage of the
    # topic does NOT validate arbitrary source ids.
    valid_ids = [tid for tid in chosen_source_ids if tid in m10_result.textids]
    if config.gate_p035 and not valid_ids:
        return None

    pair_id = hashlib.sha256(
        (question + chosen).encode("utf-8")
    ).hexdigest()[:16]

    return DPOPair(
        pair_id=pair_id,
        question=question,
        chosen=chosen,
        rejected=rejected,
        chosen_source_ids=valid_ids,
        gate_p035_passed=True,
    )


def compute_direction(
    verified_examples: List[Dict],
    derived_examples: List[Dict],
    config: DNAConfig = None,
) -> Dict:
    """Compute a truth direction vector (representation engineering, no GPU).

    Args:
        verified_examples: List of verified (authentic) examples.
        derived_examples: List of derived (potentially incorrect) examples.
        config: DNA configuration (optional).

    Returns:
        Dict with direction_score and stability.
    """
    if config is None:
        config = DNAConfig()

    n_verified = len(verified_examples)
    n_derived = len(derived_examples)
    total = n_verified + n_derived

    if total == 0:
        return {"direction_score": 0.0, "stable": False, "gpu_required": False}

    score = n_verified / total
    return {
        "direction_score": round(score, 4),
        "stable": score >= config.min_stability,
        "n_verified": n_verified,
        "n_derived": n_derived,
        "gpu_required": False,
        "method": "representation_engineering_portable",
    }
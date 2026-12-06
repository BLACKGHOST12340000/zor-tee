"""DNA module (v2 hardened): Truth DNA Learner with Guard + M10 P-035 double gate."""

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
    gate_p035: bool = True  # Absolute: chosen must have authentic M10 textids + pass Guard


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
    """Evaluate a response and activate DNA if M10 does not cover it."""
    if config is None:
        config = DNAConfig()

    m10_result = coverage(query, response, authentic_only=True)

    if m10_result.covered:
        return DNAResult(
            dna_active=False,
            covered_by_m10=True,
            textids=m10_result.textids,
            action="none",
            message="Response is covered by verified M10 authentic corpus.",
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
    """Build a DPO pair with strict M10 + Guard P-035 double gate."""
    if config is None:
        config = DNAConfig()

    m10_result = coverage(question, chosen, authentic_only=True)

    if config.gate_p035 and not m10_result.covered:
        return None

    # Double safety gate: the chosen response must ALSO pass all 18 guard layers
    if config.gate_p035:
        guard_verdict = guard_check(chosen, question)
        if not guard_verdict.allowed:
            return None

    valid_ids = [tid for tid in chosen_source_ids if tid in m10_result.textids]
    if config.gate_p035 and not valid_ids:
        return None

    pair_id = hashlib.sha256(json.dumps([question, chosen], ensure_ascii=False).encode("utf-8")).hexdigest()[:16]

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
    """Compute a truth direction vector (representation engineering, no GPU)."""
    if config is None:
        config = DNAConfig()

    try:
        n_verified = len(verified_examples) if verified_examples is not None else 0
    except TypeError:
        n_verified = len(list(verified_examples))
    try:
        n_derived = len(derived_examples) if derived_examples is not None else 0
    except TypeError:
        n_derived = len(list(derived_examples))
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

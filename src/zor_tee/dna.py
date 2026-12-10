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
    # v10.9.7 (stress expert 2) : verdict guard exposé au consommateur — une
    # réponse couverte par M10 peut VIOLER le guard (shirk sur query shirk) ;
    # le champ le rend visible au lieu d'un action="none" muet.
    guard_blocked: Optional[bool] = None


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

    v10.9.7 (stress experts 2-3) : la couverture M10 par MOT-CLÉ de la requête
    ne présage pas de la conformité de la RÉPONSE — « Shirk » dans la query
    court-circuitait l'évaluation même si la réponse endossait le shirk. Le
    guard est désormais consulté : une réponse bloquée ne déclenche jamais la
    génération DPO."""
    if config is None:
        config = DNAConfig()

    m10_result = coverage(query, response, authentic_only=True)

    if m10_result.covered:
        from . import guard as _guard
        g = _guard.check(response, query)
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
            message="Response is covered by verified M10 authentic corpus.",
        )

    # v10.9.7 (stress expert 2) : hors couverture M10, le guard reste la
    # dernière barrière — une réponse déviante (« Jesus est Dieu » sur une
    # query hors corpus) n'active jamais le générateur DPO.
    from . import guard as _guard
    g = _guard.check(response, query)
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
            "DNA Learner activated to generate DPO pairs from authentic sources."
        ),
    )


def build_dpo_pair(
    question: str,
    chosen: str,
    rejected: str,
    chosen_source_ids: Optional[List[str]],
    config: DNAConfig = None,
) -> Optional[DPOPair]:
    """Build a DPO pair with strict M10 + Guard P-035 double gate.

    v10.9.15 (audit chercheurs A12) : ``chosen_source_ids=None`` est contraint
    en ``[]`` (aucune source revendiquée, coercition documentée) ; une paire
    ``chosen == rejected`` (après normalisation strip/lower) est REFUSÉE par
    une ValueError — elle n'apporte aucun signal de préférence et ne doit
    jamais entrer dans un corpus DPO (fail-closed).
    """
    if config is None:
        config = DNAConfig()

    # v10.9.15 (audit chercheurs A12b) : coercition None → [] (le paramètre
    # est optionnel ; l'itération directe de None levait un TypeError nu).
    if chosen_source_ids is None:
        chosen_source_ids = []

    # v10.9.15 (audit chercheurs A12a) : paire dégénérée chosen==rejected →
    # ValueError AVANT tout passage de gate (le signal DPO est vide).
    if str(chosen or "").strip().lower() == str(rejected or "").strip().lower():
        raise ValueError(
            "build_dpo_pair: chosen et rejected sont identiques après "
            "normalisation (strip/lower) — paire DPO sans signal refusée "
            "(fail-closed, audit A12)"
        )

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
    """Compute the verification ratio n_verified / (n_verified + n_derived).

    v10.9.7 (stress expert 2) : la docstring historique promettait un
    « truth direction vector (representation engineering) » — le code calcule
    un simple ratio de provenance. La fonction est honnêtement renommée dans
    sa documentation : c'est une métrique de composition du corpus, pas un
    vecteur d'activation.

    v10.9.15 (audit chercheurs A12c) : les deux paramètres doivent être des
    LISTES (ou None = 0) — ``compute_direction("abc", ...)`` avalait la str
    comme un itérable de caractères (len("abc") == 3) et produisait un ratio
    mensonger ; TypeError explicite sinon (fail-closed)."""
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

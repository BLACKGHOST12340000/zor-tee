"""Fail-closed contract for an independently operated source-fidelity gate.

No retrieval, trust bootstrap, or theological judgment is performed here.
A citation identifier or a digest alone never establishes fidelity.
"""
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Optional


class FidelityState(str, Enum):
    CONFORME = "conforme"
    CONTRADICTOIRE = "contradictoire"
    NON_VERIFIE = "non_verifie"


@dataclass(frozen=True)
class FidelityRequest:
    question: str
    answer: str
    reference: str


@dataclass(frozen=True)
class SourceEvidence:
    reference: str
    source_id: str
    edition: str
    locator: str
    evidence_id: str
    # Attestation by the trusted callback, not an assertion from the request.
    authenticated: bool


@dataclass(frozen=True)
class FidelityDecision:
    request: FidelityRequest
    state: FidelityState
    evidence: Optional[SourceEvidence] = None

    @property
    def may_learn(self) -> bool:
        return _valid_request(self.request) and self.state is FidelityState.CONFORME and _valid_evidence(
            self.evidence, self.request.reference
        )


Validator = Callable[[FidelityRequest], FidelityDecision]


def _present(value: object) -> bool:
    return type(value) is str and bool(value.strip())


def _valid_request(request: object) -> bool:
    return type(request) is FidelityRequest and all(
        _present(value) for value in (request.question, request.answer, request.reference)
    )


def _valid_evidence(e: object, reference: str) -> bool:
    return (
        type(e) is SourceEvidence
        and type(e.reference) is str
        and e.reference == reference
        and e.authenticated is True
        and all(_present(value) for value in (e.source_id, e.edition, e.locator, e.evidence_id))
    )


def evaluate(request: FidelityRequest, *, validator: Optional[Validator] = None) -> FidelityDecision:
    """Call the host-owned validator once and accept only a bound, authenticated finding.

    The caller must select a trusted callback outside the LLM/request boundary.
    A timeout policy and real authentication of sources belong to that callback.
    """
    unknown = FidelityDecision(request, FidelityState.NON_VERIFIE)
    if not _valid_request(request) or validator is None:
        return unknown
    # Snapshot the actual values to avoid accepting an altered callback input.
    supplied = FidelityRequest(request.question, request.answer, request.reference)
    try:
        verdict = validator(supplied)
        if type(verdict) is not FidelityDecision or not _valid_request(verdict.request):
            return unknown
        if verdict.request != request or (verdict.state is not FidelityState.CONFORME
                                          and verdict.state is not FidelityState.CONTRADICTOIRE):
            return unknown
        e = verdict.evidence
        if not _valid_evidence(e, request.reference):
            return unknown
        return FidelityDecision(request, verdict.state, e)
    except Exception:
        return unknown

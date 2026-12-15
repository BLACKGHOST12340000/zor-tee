"""Opt-in LLM host integration with explicit source-fidelity gate.

This path is deliberately separate from low-level Guard/Terrain/Hifz/DPO APIs.
It does not retrieve sources, certify theology, call a model or train weights.
The host owns the independent validator and any durable evidence store. The
model's text must never supply the validator or modify its trust configuration.
"""
from dataclasses import dataclass
from typing import Callable, Optional

from . import guard, manhaj
from .ancrage import Ancrage, get_ancrage
from .dna import DPOPair, build_dpo_pair
from .hifz import HifzStore
from .source_fidelity import (
    FidelityDecision, FidelityRequest, FidelityState, Validator, evaluate,
)


@dataclass(frozen=True)
class TurnResult:
    fidelity: FidelityDecision
    guard_allowed: bool = False
    manhaj_aligned: bool = False
    trace_accepted: bool = False
    memory_stored: bool = False
    reason: str = ""

    @property
    def content_verified(self) -> bool:
        """All application checks passed; not a universal religious certificate."""
        return self.fidelity.may_learn and self.guard_allowed and self.manhaj_aligned


@dataclass(frozen=True)
class VerifiedPreference:
    pair: DPOPair
    chosen: FidelityDecision
    rejected: FidelityDecision


class UnverifiedCognitiveResponse(Exception):
    """The independent validation could not certify a synthetic answer."""


class VerifiedHost:
    """Attach to an existing installed Ancrage; never silently install one.

    `validator` is a trusted application callback, never an LLM assertion or
    an input accepted from a chat request. A Hifz store is optional. Existing
    low-level callers remain available for QA, but they must not promote
    their generated labels to verified knowledge without this kind of gate.
    """
    def __init__(self, validator: Optional[Validator] = None, *,
                 ancrage: Optional[Ancrage] = None,
                 store: Optional[HifzStore] = None):
        self._validator = validator
        self._ancrage = ancrage
        self._store = store

    def _checks(self, question: str, answer: str, reference: str) -> TurnResult:
        decision = evaluate(FidelityRequest(question, answer, reference), validator=self._validator)
        if not decision.may_learn:
            return TurnResult(decision, reason=decision.state.value)
        try:
            g = guard.check(answer, question)
            if not g.allowed:
                return TurnResult(decision, reason="guard refused")
            m = manhaj.analyze_infiltration(answer, question)
            if not m.orthodox_aligned:
                return TurnResult(decision, guard_allowed=True, reason="manhaj refused")
        except Exception:
            return TurnResult(decision, reason="verification error")
        return TurnResult(decision, guard_allowed=True, manhaj_aligned=True)

    def trace_turn(self, question: str, answer: str, reference: str, *,
                   budget_ms: int = 120) -> TurnResult:
        """Validate the exact full response before any positive trace or memory.

        A missing, contradictory or unverified source produces no write here.
        Pass the complete result back to the host's evidence journal, not to
        the model as a reward signal. Terrain retains its independent contract.
        """
        checked = self._checks(question, answer, reference)
        if not checked.content_verified:
            return checked
        # Ancrage checks state again inside the bridge transaction; this is
        # not a replacement for its lock/consent/revocation enforcement.
        try:
            a = self._ancrage if self._ancrage is not None else get_ancrage()
            if a.etat().get("ancrage") != "actif":
                return TurnResult(checked.fidelity, True, True, reason="ancrage not active")
            trace = a.pont_tracage(question, answer, budget_ms=budget_ms)
        except Exception:
            return TurnResult(checked.fidelity, True, True, reason="ancrage unavailable")
        if trace.get("conforme_public") is not True or trace.get("tracage_reel") is not True:
            return TurnResult(checked.fidelity, True, True, reason="terrain did not accept trace")
        if self._store is None:
            return TurnResult(checked.fidelity, True, True, True, reason="trace accepted; no memory configured")
        # Bind provenance to the memory entry. Hifz bounds each tag to 200
        # characters; refuse oversize instead of silently truncating evidence.
        e = checked.fidelity.evidence
        tags = ["source-fidelity", "evidence:" + e.evidence_id, "source:" + e.source_id,
                "edition:" + e.edition, "locator:" + e.locator, "reference:" + e.reference]
        if any(len(t) > 200 for t in tags):
            return TurnResult(checked.fidelity, True, True, True, reason="evidence tags exceed memory bounds")
        try:
            # Serialize this memory write with the installation/revocation state.
            # No external model or independent validator is called under the lock.
            with a.transaction_active():
                learned = self._store.learn(question, answer, tags=tags)
            return TurnResult(checked.fidelity, True, True, True,
                              bool(learned.get("stored")), "trace accepted")
        except Exception:
            return TurnResult(checked.fidelity, True, True, True, reason="memory write failed")

    def preference(self, question: str, chosen: str, rejected: str, *,
                   chosen_reference: str, rejected_reference: str,
                   chosen_source_ids: list) -> Optional[VerifiedPreference]:
        """Build a preference only for independently supported/contradicted texts.

        This creates data, not an optimizer step. Store both attestations with
        the pair. Do not call raw DPO export to bypass this host gate.
        """
        good = self._checks(question, chosen, chosen_reference)
        if not good.content_verified:
            return None
        bad = evaluate(FidelityRequest(question, rejected, rejected_reference), validator=self._validator)
        if bad.state is not FidelityState.CONTRADICTOIRE:
            return None
        try:
            pair = build_dpo_pair(question, chosen, rejected, chosen_source_ids)
        except (ValueError, TypeError):
            return None
        if pair is None or not pair.gate_p035_passed:
            return None
        return VerifiedPreference(pair, good.fidelity, bad)

    def cognitive_callback(self, model: Callable[[str], str],
                           resolve_reference: Callable[[str, str], str], *,
                           record_evidence: Callable[[FidelityDecision], None]) -> Callable[[str], str]:
        """Wrap a host-owned model for the optional background Terrain daemon.

        Source resolution, model deadlines, evidence persistence and source
        authentication belong to the host. A validation failure is a non-
        evaluated attempt, never a doctrinal penalty or positive example.
        The evidence sink must durably record the finding before returning.
        No raw reward or score is provided to the model. This wrapper neither
        starts a daemon nor installs Ancrage.
        """
        def gated(question: str) -> str:
            try:
                answer = model(question)
                reference = resolve_reference(question, answer)
                checked = self._checks(question, answer, reference)
                if not checked.content_verified:
                    raise UnverifiedCognitiveResponse("response not independently verified")
                record_evidence(checked.fidelity)
                return answer
            except UnverifiedCognitiveResponse:
                raise
            except Exception as exc:
                raise UnverifiedCognitiveResponse("cognitive validation failed") from exc
        return gated

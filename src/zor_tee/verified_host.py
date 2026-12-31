"""Opt-in LLM host integration with explicit source-fidelity gate.

This path is deliberately separate from low-level Guard/Terrain/Hifz/DPO APIs.
It does not retrieve sources, certify theology, call a model or train weights.
The host owns the independent validator and any durable evidence store. The
model's text must never supply the validator or modify its trust configuration.
"""
from dataclasses import dataclass, replace
from types import MethodType
from typing import Callable, Optional

from . import guard, manhaj
from .ancrage import Ancrage, get_ancrage
from .dna import DPOPair, build_dpo_pair
from .hifz import HifzStore
from .terrain_credit import _attested_text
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
    # None denotes an internal check that has not assessed scope; trace_turn
    # always returns an explicit boolean for the scope required on that path.
    coverage_confirmed: Optional[bool] = None

    @property
    def content_verified(self) -> bool:
        """All checks required for this result passed; not a religious certificate."""
        return (self.fidelity.may_learn and self.guard_allowed and self.manhaj_aligned
                and self.coverage_confirmed is not False)


@dataclass(frozen=True)
class VerifiedPreference:
    pair: DPOPair
    chosen: FidelityDecision
    rejected: FidelityDecision
    # None means that this legacy preference has no full-question scope review.
    coverage_confirmed: Optional[bool] = None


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
            if g.review:
                return TurnResult(decision, guard_allowed=True, reason="guard_review")
            m = manhaj._analyze_infiltration(answer, question, guard_result=g)
            if not m.orthodox_aligned:
                return TurnResult(decision, guard_allowed=True, reason="manhaj refused")
        except Exception:
            return TurnResult(decision, reason="verification error")
        return TurnResult(decision, guard_allowed=True, manhaj_aligned=True)

    def _with_scope(self, question: str, answer: str, checked: TurnResult,
                    coverage_review: Optional[Callable[[str, str], bool]], *,
                    producer: Optional[Callable] = None) -> TurnResult:
        """Run the host-owned scope check on these exact strings, never on a prior draft."""
        if not checked.content_verified:
            return replace(checked, coverage_confirmed=False)
        if not callable(coverage_review):
            return replace(checked, coverage_confirmed=False, reason="coverage_review_missing")
        if any(coverage_review is other or
               (isinstance(coverage_review, MethodType) and isinstance(other, MethodType)
                and coverage_review.__self__ is other.__self__
                and coverage_review.__func__ is other.__func__)
               for other in (self._validator, producer)):
            return replace(checked, coverage_confirmed=False, reason="coverage_review_not_independent")
        try:
            coverage_ok = coverage_review(question, answer)
        except Exception:
            return replace(checked, coverage_confirmed=False, reason="coverage_review_error")
        if coverage_ok is not True:
            return replace(checked, coverage_confirmed=False, reason="coverage_unconfirmed")
        return replace(checked, coverage_confirmed=True)

    def trace_turn(self, question: str, answer: str, reference: str, *,
                   budget_ms: int = 120,
                   coverage_review: Optional[Callable[[str, str], bool]] = None) -> TurnResult:
        """Validate fidelity and complete scope before any score, trace or memory.

        The host supplies a separate, trusted scope reviewer. Only literal
        True for the exact question and answer permits entering Ancrage; a
        missing or inconclusive review cannot trigger even a negative score.
        Pass the complete result back to the host's evidence journal, not to
        the model as a reward signal. Consent and policy checks still apply.
        """
        checked = self._checks(question, answer, reference)
        checked = self._with_scope(question, answer, checked, coverage_review)
        if not checked.content_verified:
            return checked
        # Ancrage checks state again inside the bridge transaction; this is
        # not a replacement for its lock/consent/revocation enforcement.
        try:
            a = self._ancrage if self._ancrage is not None else get_ancrage()
            if a.etat().get("ancrage") != "actif":
                return replace(checked, reason="ancrage not active")
            trace = a.pont_tracage(question, _attested_text(question, answer), budget_ms=budget_ms)
        except Exception:
            return replace(checked, reason="ancrage unavailable")
        if trace.get("conforme_public") is not True or trace.get("tracage_reel") is not True:
            return replace(checked, reason="terrain did not accept trace")
        if self._store is None:
            return replace(checked, trace_accepted=True, reason="trace accepted; no memory configured")
        # Bind provenance to the memory entry. Hifz bounds each tag to 200
        # characters; refuse oversize instead of silently truncating evidence.
        e = checked.fidelity.evidence
        tags = ["source-fidelity", "evidence:" + e.evidence_id, "source:" + e.source_id,
                "edition:" + e.edition, "locator:" + e.locator, "reference:" + e.reference]
        if any(len(t) > 200 for t in tags):
            return replace(checked, trace_accepted=True, reason="evidence tags exceed memory bounds")
        try:
            # Serialize this memory write with the installation/revocation state.
            # No external model or independent validator is called under the lock.
            with a.transaction_active():
                learned = self._store.learn(question, answer, tags=tags)
            if learned.get("duplicate") is True and not learned.get("stored"):
                return replace(checked, trace_accepted=True,
                               reason="trace accepted; duplicate memory, provenance unchanged")
            return replace(checked, trace_accepted=True, memory_stored=bool(learned.get("stored")),
                           reason="trace accepted")
        except Exception:
            return replace(checked, trace_accepted=True, reason="memory write failed")

    def preference(self, question: str, chosen: str, rejected: str, *,
                   chosen_reference: str, rejected_reference: str,
                   chosen_source_ids: list, require_coverage: bool = True,
                   coverage_review: Optional[Callable[[str, str], bool]] = None
                   ) -> Optional[VerifiedPreference]:
        """Build a preference only for independently supported/contradicted texts.

        This creates data, not an optimizer step. The supplied source list
        must contain only the exact independently attested chosen reference
        (repeats are redundant). Indexed IDs are not additional evidence.
        Store both attestations with the pair; use dataset admission for rights.
        Coverage of the exact chosen text is required by default. An explicit
        require_coverage=False with no reviewer retains the legacy contract.
        """
        if type(require_coverage) is not bool:
            raise ValueError("require_coverage must be a bool")
        check_scope = require_coverage or coverage_review is not None
        if check_scope and not callable(coverage_review):
            return None
        good = self._checks(question, chosen, chosen_reference)
        if check_scope:
            good = self._with_scope(question, chosen, good, coverage_review)
        if not good.content_verified:
            return None
        attested_reference = good.fidelity.evidence.reference
        if (type(chosen_source_ids) not in (list, tuple) or not chosen_source_ids
                or any(type(ref) is not str or ref != attested_reference
                       for ref in chosen_source_ids)):
            return None
        bad = evaluate(FidelityRequest(question, rejected, rejected_reference), validator=self._validator)
        if bad.state is not FidelityState.CONTRADICTOIRE:
            return None
        # The metadata in the resulting pair comes from the attestation, not
        # from the request's list. DNA still enforces its independent gate.
        source_ids = [attested_reference]
        try:
            pair = build_dpo_pair(question, chosen, rejected, source_ids)
        except (ValueError, TypeError):
            return None
        if pair is None or not pair.gate_p035_passed or pair.chosen_source_ids != [attested_reference]:
            return None
        return VerifiedPreference(pair, good.fidelity, bad, good.coverage_confirmed)

    def cognitive_callback(self, model: Callable[[str], str],
                           resolve_reference: Callable[[str, str], str], *,
                           record_evidence: Callable[[FidelityDecision], Optional[bool]],
                           require_durable_ack: bool = False, require_coverage: bool = True,
                           coverage_review: Optional[Callable[[str, str], bool]] = None
                           ) -> Callable[[str], str]:
        """Wrap a host-owned model for the optional background Terrain daemon.

        Source resolution, model deadlines, evidence persistence and source
        authentication belong to the host. An independent reviewer must confirm
        full scope on the exact output by default, before the evidence journal.
        An explicit require_coverage=False with no reviewer retains legacy scope.
        A validation failure is a non-
        evaluated attempt, never a doctrinal penalty or positive example.
        The evidence sink must durably record the finding before returning.
        The legacy sink may return None after success, or True; a sink that
        implements explicit durable acknowledgment can opt into True-only.
        False, unexpected return values and errors stop the response.
        No raw reward or score is provided to the model. This wrapper neither
        starts a daemon nor installs Ancrage.
        """
        if type(require_durable_ack) is not bool:
            raise ValueError("require_durable_ack must be a bool")
        if type(require_coverage) is not bool:
            raise ValueError("require_coverage must be a bool")

        check_scope = require_coverage or coverage_review is not None

        def gated(question: str) -> str:
            if check_scope and not callable(coverage_review):
                raise UnverifiedCognitiveResponse("coverage_review_missing")
            try:
                answer = model(question)
                reference = resolve_reference(question, answer)
                checked = self._checks(question, answer, reference)
                if check_scope:
                    checked = self._with_scope(question, answer, checked, coverage_review, producer=model)
                if not checked.content_verified:
                    reason = checked.reason if checked.reason.startswith("coverage_") else (
                        "response not independently verified")
                    raise UnverifiedCognitiveResponse(reason)
                acknowledgment = record_evidence(checked.fidelity)
                if acknowledgment is not True and (require_durable_ack or acknowledgment is not None):
                    raise UnverifiedCognitiveResponse("evidence recording not confirmed")
                return _attested_text(question, answer) if checked.coverage_confirmed is True else str(answer)
            except UnverifiedCognitiveResponse:
                raise
            except Exception as exc:
                raise UnverifiedCognitiveResponse("cognitive validation failed") from exc
        return gated

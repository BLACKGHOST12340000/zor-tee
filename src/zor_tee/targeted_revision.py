"""Opt-in review of a single source-bound correction; never publishes or writes.

The host supplies a complete, independently reviewed outline, a fidelity
reviewer and a reviewed replacement provider. Do not register a model output
as one of these trusted callbacks. A suggestion is not a release decision.
"""
from dataclasses import dataclass
from typing import Callable, Optional
import unicodedata

from . import guard, manhaj
from .claim_review import ClaimFinding, ClaimSpan, ClaimValidator, review_claims
from .source_fidelity import FidelityState as State

_MAX_TEXT = 200_000
_MAX_REPLACEMENT = 4_000
_WHITE = " \t\r\n"


@dataclass(frozen=True)
class Draft:
    question: str
    answer: str


@dataclass(frozen=True)
class ReviewedOutline:
    draft: Draft
    spans: tuple[ClaimSpan, ...]
    complete: bool


OutlineReviewer = Callable[[Draft], Optional[ReviewedOutline]]
ReplacementProvider = Callable[[ClaimFinding], Optional[str]]


@dataclass(frozen=True)
class RevisionResult:
    status: str
    suggestion: Optional[str] = None
    before: tuple[State, ...] = ()
    after: tuple[State, ...] = ()
    guard_review: Optional[bool] = None


def _text(value: object) -> bool:
    return type(value) is str and 0 < len(value) <= _MAX_TEXT and bool(value.strip())


def _partition(answer: str, spans: object) -> bool:
    if type(spans) is not tuple or not 1 <= len(spans) <= 64:
        return False
    end = 0
    for span in spans:
        if (type(span) is not ClaimSpan or type(span.start) is not int
                or type(span.end) is not int or not end <= span.start < span.end <= len(answer)
                or not _text(answer[span.start:span.end]) or not _text(span.reference)
                or len(span.reference) > 2000 or answer[end:span.start].strip(_WHITE)):
            return False
        end = span.end
    return not answer[end:].strip(_WHITE)


def _outline(reviewer: OutlineReviewer, draft: Draft) -> Optional[tuple[ClaimSpan, ...]]:
    # Keep the trusted decision bound to the exact question and full answer.
    candidate = reviewer(Draft(draft.question, draft.answer))
    if (type(candidate) is not ReviewedOutline or type(candidate.draft) is not Draft
            or candidate.draft != draft or candidate.complete is not True
            or not _partition(draft.answer, candidate.spans)):
        return None
    return tuple(ClaimSpan(s.start, s.end, s.reference) for s in candidate.spans)


def review_once(question: str, answer: str, *,
                outline_reviewer: Optional[OutlineReviewer] = None,
                claim_reviewer: Optional[ClaimValidator] = None,
                replacement_provider: Optional[ReplacementProvider] = None,
                short_circuit: bool = False) -> RevisionResult:
    """Review one local replacement and return only an optional shadow suggestion.

    The reviewed outline must include every material claim and cover all non-
    whitespace characters. Character coverage alone does not prove completeness.
    The second review must independently accept the replacement and all
    retained claims in full context, against the same source evidence.
    """
    before: tuple[State, ...] = ()
    after: tuple[State, ...] = ()

    def findings(text, spans, *, corrected=False):
        if not short_circuit:
            return review_claims(question, text, spans, validator=claim_reviewer).findings
        # Stop only when promotion is already impossible. Do not skip a
        # contradicted first-pass claim: the sole correction may be legitimate.
        # Revisit *all* claims after a correction if they continue to pass.
        out = []
        for span in spans:
            decision = review_claims(question, text, (span,), validator=claim_reviewer).findings
            out.extend(decision)
            if (len(decision) != 1 or decision[0].state is State.NON_VERIFIE
                    or corrected and decision[0].state is not State.CONFORME):
                break
        return tuple(out)

    def stop(status):
        return RevisionResult(status, before=before, after=after)

    if type(short_circuit) is not bool:
        return stop("invalid_input")
    if not _text(question) or not _text(answer):
        return stop("invalid_input")
    if not callable(outline_reviewer) or not callable(claim_reviewer):
        return stop("review_required")
    try:
        spans = _outline(outline_reviewer, Draft(question, answer))
        if spans is None:
            return stop("outline_unverified")
        first = findings(answer, spans)
        before = tuple(f.state for f in first)
        if len(first) != len(spans) or State.NON_VERIFIE in before:
            return stop("source_unverified")
        contradicted = [i for i, state in enumerate(before) if state is State.CONTRADICTOIRE]
        if not contradicted:
            return stop("unchanged")
        if len(contradicted) != 1 or not callable(replacement_provider):
            return stop("manual_revision_required")
        i = contradicted[0]
        s = spans[i]
        replacement = replacement_provider(first[i])
        if (not _text(replacement) or len(replacement) > _MAX_REPLACEMENT
                or replacement != replacement.strip(_WHITE) or replacement == answer[s.start:s.end]
                or any(unicodedata.category(ch) in ('Cc', 'Cf', 'Cs') for ch in replacement)):
            return stop("invalid_replacement")
        candidate = answer[:s.start] + replacement + answer[s.end:]
        if len(candidate) > _MAX_TEXT:
            return stop("invalid_replacement")
        delta = len(replacement) - (s.end - s.start)
        shifted = tuple(
            ClaimSpan(span.start + (delta if j > i else 0),
                      span.end + (delta if j >= i else 0), span.reference)
            for j, span in enumerate(spans)
        )
        if _outline(outline_reviewer, Draft(question, candidate)) != shifted:
            return stop("revision_outline_unverified")
        second = findings(candidate, shifted, corrected=True)
        after = tuple(f.state for f in second)
        if len(second) != len(first) or any(state is not State.CONFORME for state in after):
            return stop("revision_unverified")
        if any(old.evidence != new.evidence for old, new in zip(first, second)):
            return stop("source_changed")
        verdict = guard.check(candidate, question)
        if not manhaj._alignment_from_check(candidate, question, verdict, allow_review=True):
            return stop("policy_refused")
        return RevisionResult("suggestion_reviewed", candidate, before, after, verdict.review)
    except Exception:
        return stop("review_error")

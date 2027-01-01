"""Opt-in, single-turn observation bridge. No automatic public rewrite or storage.

Hooks are selected by the host administrator, not by prompts. Resolver and
reviewers belong to the independent evidence boundary. Only the proposer
may be a generative model; its text is re-reviewed before becoming a suggestion.
"""
import re
from dataclasses import dataclass, replace
from typing import Callable, Optional

from . import host_onboarding, targeted_revision as revision
from .citation_observation import observe_hadith_labels
from .claim_review import ClaimFinding, ClaimRequest, ClaimSpan
from .source_fidelity import FidelityState, SourceEvidence, _valid_evidence

MAX_TURN = 24_000
MAX_PASSAGE = 12_000
MAX_SPANS = 16
MAX_LABEL = 2_000

# Only a complete label already selected by the trusted outline reviewer.
# Collection names may vary in case; the number and suffix are never folded.
_HADITH_LABEL = re.compile(
    r"(?:(?i:sah[iī]h)[   ]+)?"
    r"(?:(?P<muslim>(?i:muslim))|(?i:(?:al-)?bukh[aā]r[iī]))"
    r"(?:[   ]+|:)(?P<number>[1-9][0-9]{0,5}[a-z]?)"
)


def _canonical_review_reference(reference: str) -> str:
    match = _HADITH_LABEL.fullmatch(reference)
    if match is None:
        return reference
    collection = "muslim" if match.group("muslim") else "bukhari"
    return f"{collection}:{match.group('number')}"


@dataclass(frozen=True)
class Passage:
    text: str
    evidence: SourceEvidence


@dataclass(frozen=True)
class ProposalInput:
    question: str
    contradicted: str
    passage: Passage


@dataclass(frozen=True)
class Observation:
    status: str
    diagnostic: Optional[revision.RevisionResult] = None
    integration_reason: Optional[str] = None


def _text(value, limit):
    if type(value) is not str or not 0 < len(value) <= limit or not value.strip():
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _passage(p: object, ref: str) -> bool:
    return (type(p) is Passage and _text(p.text, MAX_PASSAGE)
            and _valid_evidence(p.evidence, ref)
            and all(_text(field, MAX_LABEL) for field in (
                p.evidence.source_id, p.evidence.edition, p.evidence.locator,
                p.evidence.evidence_id)))


def _setup_diagnostic(manifest, normalize_hadith_labels, outline_reviewer,
                      resolve_passage, judge, propose):
    """Validate static host wiring without executing callbacks."""
    if type(normalize_hadith_labels) is not bool:
        return Observation("reference_config_invalid")
    setup_status = host_onboarding.plan(manifest)["status"]
    if setup_status != "observation_candidate":
        return Observation("integration_gaps", integration_reason=setup_status)
    if not all(callable(x) for x in (outline_reviewer, resolve_passage, judge, propose)):
        return Observation("hooks_missing")
    return None


def observe_turn(
    question: str,
    draft: str,
    *,
    manifest: object,
    enabled: bool = False,
    normalize_hadith_labels: bool = False,
    outline_reviewer: Optional[revision.OutlineReviewer] = None,
    resolve_passage: Optional[Callable[[str], Optional[Passage]]] = None,
    judge: Optional[Callable[[ClaimRequest, Passage], ClaimFinding]] = None,
    propose: Optional[Callable[[ProposalInput], Optional[str]]] = None,
    review_diagnostic: Optional[Callable[[str], None]] = None,
    short_circuit: bool = False,
) -> Observation:
    """Return diagnostic-only evidence for a completed draft, never a public answer.

    Resolve only references from a complete, host-reviewed outline. Resolve each
    reference once per turn; use the same passage before and after revision.
    Explicitly opt in to the canonical label space only for a compatible
    host catalogue. Treat resolver, reviewer and proposer exceptions as non-promoting. Hooks
    must provide their own transport deadlines; this function starts no threads.
    The optional private diagnostic sink receives fixed codes only, once per
    cause per turn, for a resolver miss or a TimeoutError raised by the judge.
    A semantic NON_VERIFIE verdict is not a timeout.
    """
    if enabled is not True:
        return Observation("disabled")
    if type(short_circuit) is not bool:
        return Observation("reference_config_invalid")
    setup = _setup_diagnostic(manifest, normalize_hadith_labels, outline_reviewer,
                              resolve_passage, judge, propose)
    if setup is not None:
        return setup
    if not _text(question, MAX_TURN) or not _text(draft, MAX_TURN):
        return Observation("invalid_input")

    sources = {}
    diagnostics = []

    def record(code):
        if callable(review_diagnostic) and code not in diagnostics:
            diagnostics.append(code)

    def outline(req):
        if not _text(req.answer, MAX_TURN):
            return None
        r = outline_reviewer(req)
        if (type(r) is not revision.ReviewedOutline or type(r.spans) is not tuple
                or len(r.spans) > MAX_SPANS):
            return None
        if not normalize_hadith_labels:
            return r
        if any(type(s) is not ClaimSpan or not _text(s.reference, MAX_LABEL) for s in r.spans):
            return None
        # Canonicalise the plan before resolution and before the second-pass
        # comparison. Do not alter draft text, offsets, or edition attestation.
        return replace(r, spans=tuple(
            replace(s, reference=_canonical_review_reference(s.reference)) for s in r.spans
        ))

    def review(req):
        unknown = ClaimFinding(req, FidelityState.NON_VERIFIE)
        ref = req.span.reference
        # A positive reviewer cannot substitute another indexed number for
        # a printed hadith in this span. Leave opaque source keys to the host.
        expected = _canonical_review_reference(ref)
        if re.fullmatch(r"(?:muslim|bukhari|abudawud|tirmidhi):[0-9]+[a-z]*", expected):
            labels, compound = observe_hadith_labels(req.excerpt)
            if compound or any(label != expected for label in labels):
                record("citation_mismatch")
                return unknown
        if ref not in sources:
            # Cache an unavailable passage too: all claims in one turn
            # must see the same lookup outcome for a given reference.
            sources[ref] = None
            p = resolve_passage(ref)
            if p is None:
                record("source_missing")
            if _passage(p, ref):
                sources[ref] = Passage(p.text, replace(p.evidence))
        p = sources[ref]
        if p is None:
            return unknown
        # Supply copies so an accidental mutation by a callback cannot alter
        # the source which binds the independent comparison.
        try:
            r = judge(ClaimRequest(req.question, req.answer, replace(req.span)),
                      Passage(p.text, replace(p.evidence)))
        except TimeoutError:
            record("judge_timeout")
            return unknown
        if (type(r) is not ClaimFinding or not _valid_evidence(r.evidence, ref)
                or r.evidence != p.evidence):
            return unknown
        return ClaimFinding(r.request, r.state, replace(p.evidence))

    def replacement(finding):
        p = sources.get(finding.request.span.reference)
        if p is None or finding.evidence != p.evidence:
            return None
        return propose(ProposalInput(question, finding.request.excerpt,
                                     Passage(p.text, replace(p.evidence))))

    result = revision.review_once(question, draft, outline_reviewer=outline,
                                  claim_reviewer=review, replacement_provider=replacement,
                                  **({"short_circuit": True} if short_circuit else {}))
    for code in diagnostics:
        try:
            review_diagnostic(code)
        except Exception:
            # Telemetry cannot change the outcome or disclose callback details.
            pass
    return Observation(result.status, result)

"""Host-owned, read-only review of attributed claims.

Character spans identify precisely what an independent reviewer examined.
This is not automatic claim extraction or a certification of the response.
Unreviewed characters are explicit; even complete span coverage is not
proof that the supplied claim segmentation is semantically complete.
"""
from dataclasses import dataclass
from typing import Callable, Optional, Sequence

from .source_fidelity import FidelityState, SourceEvidence, _valid_evidence

_MAX_CLAIMS = 64
_MAX_TEXT = 200_000


@dataclass(frozen=True)
class ClaimSpan:
    start: int
    end: int
    reference: str


@dataclass(frozen=True)
class ClaimRequest:
    question: str
    answer: str
    span: ClaimSpan

    @property
    def excerpt(self) -> str:
        return self.answer[self.span.start:self.span.end]


@dataclass(frozen=True)
class ClaimFinding:
    request: ClaimRequest
    state: FidelityState
    evidence: Optional[SourceEvidence] = None


ClaimValidator = Callable[[ClaimRequest], ClaimFinding]


@dataclass(frozen=True)
class ClaimReviewReport:
    findings: tuple[ClaimFinding, ...]
    unreviewed_ranges: tuple[tuple[int, int], ...]

    @property
    def all_supplied_supported(self) -> bool:
        """Only the supplied spans, not all factual claims of the response."""
        return bool(self.findings) and all(
            f.state is FidelityState.CONFORME for f in self.findings
        )


def review_claims(question: str, answer: str, spans: Sequence[ClaimSpan],
                  *, validator: Optional[ClaimValidator] = None) -> ClaimReviewReport:
    """Review explicit claims with independent, host-owned exact-context evidence.

    The reviewer sees the entire answer and exact span, so a quotation removed
    from its negation or attribution cannot silently become an approved finding.
    Missing evidence, invalid return objects and reviewer errors stay unverified.
    No text is rewritten, classified by religion, stored, exported or trained.
    """
    if (type(question) is not str or not question.strip() or len(question) > _MAX_TEXT
            or type(answer) is not str or not answer.strip() or len(answer) > _MAX_TEXT
            or type(spans) not in (list, tuple) or len(spans) > _MAX_CLAIMS):
        raise ValueError("invalid or oversized claim review")
    for span in spans:
        if (type(span) is not ClaimSpan or type(span.start) is not int
                or type(span.end) is not int or not 0 <= span.start < span.end <= len(answer)
                or not answer[span.start:span.end].strip()
                or type(span.reference) is not str or not span.reference.strip()
                or len(span.reference) > 2000):
            raise ValueError("invalid claim span")
    unique = sorted(set(spans), key=lambda s: (s.start, s.end, s.reference))
    findings = []
    reviewed = []
    for span in unique:
        request = ClaimRequest(question, answer, span)
        finding = ClaimFinding(request, FidelityState.NON_VERIFIE)
        # Separate callback input from the canonical request.
        supplied = ClaimRequest(question, answer, ClaimSpan(span.start, span.end, span.reference))
        if callable(validator):
            try:
                candidate = validator(supplied)
                if (type(candidate) is ClaimFinding and type(candidate.request) is ClaimRequest
                        and type(candidate.request.span) is ClaimSpan and candidate.request == request
                        and candidate.state in (FidelityState.CONFORME, FidelityState.CONTRADICTOIRE)
                        and type(candidate.state) is FidelityState
                        and _valid_evidence(candidate.evidence, span.reference)):
                    finding = ClaimFinding(request, candidate.state, candidate.evidence)
            except Exception:
                pass
        findings.append(finding)
        if finding.state is not FidelityState.NON_VERIFIE:
            reviewed.append((span.start, span.end))
    cursor = 0
    gaps = []
    for start, end in reviewed:
        if start > cursor:
            gaps.append((cursor, start))
        cursor = max(cursor, end)
    if cursor < len(answer):
        gaps.append((cursor, len(answer)))
    return ClaimReviewReport(tuple(findings), tuple(gaps))

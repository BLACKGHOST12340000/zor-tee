"""Explicit pre-display gate. Not a generator, transport, or storage layer."""
from dataclasses import dataclass
from typing import Optional

from . import guard, host_observation, manhaj, tahqiq
from .documentary_route import NOEL_QUESTION, noel_intent
from .source_fidelity import FidelityState as State


@dataclass(frozen=True)
class DisplayDecision:
    action: str
    text: Optional[str]
    review_status: str


# No draft, callback error text, or generated content in a fallback.
_FALLBACKS = {
    "fr": (
        "Le brouillon contient une affirmation contredite par la source vérifiée. "
        "Je ne l’affiche pas, car je n’ai pas pu valider une correction complète.",
        "Je ne peux pas confirmer cette réponse à partir des sources vérifiées disponibles. "
        "Je préfère ne pas présenter le brouillon comme une réponse fiable.",
    ),
    "en": (
        "A claim in the draft contradicts the verified source. I am not showing it "
        "because I could not verify a complete correction.",
        "I cannot confirm this answer from the available verified sources. "
        "I am not presenting the draft as a reliable answer.",
    ),
    "ar": (
        "في المسودة ادعاء يخالف المصدر المتحقق منه. لن أعرضها لأنني لم أتمكن من التحقق من تصحيح كامل.",
        "لا أستطيع التحقق من هذه الإجابة بالمصادر المتاحة، لذلك لن أعرض المسودة على أنها إجابة موثوقة.",
    ),
}


def decide_display(question: str, draft: str, *, manifest: object,
                   enabled: bool = False, language: str = "fr",
                   mode: str = "review", language_review=None,
                   outline_reviewer=None, resolve_passage=None,
                   judge=None, propose=None, require_coverage: bool = False,
                   coverage_review=None, normalize_hadith_labels: bool = False) -> DisplayDecision:
    """Call before sending any bytes; the host sends only this result's text.

    Never return the draft on refusal, unavailable evidence or policy failure.
    Disabled is not an authorization to release anything from this API.
    A host that requires completeness supplies a separate, trusted reviewer
    for the exact question and final text. Fidelity checks alone cannot do so.
    """
    if enabled is not True:
        return DisplayDecision("disabled", None, "disabled")
    loc = language if type(language) is str and language in _FALLBACKS else "fr"
    contradicted, unconfirmed = _FALLBACKS[loc]
    if type(mode) is not str or mode not in ("review", "doctrinal", "comparative"):
        return DisplayDecision("withheld", unconfirmed, "mode_invalid")
    if mode == "doctrinal" and noel_intent(question) != "ruling":
        return DisplayDecision("withheld", unconfirmed, "doctrinal_scope_unconfirmed")
    if mode != "review" and (
        type(language) is not str or language not in _FALLBACKS or not callable(language_review)
    ):
        return DisplayDecision("withheld", unconfirmed, "language_review_missing")

    if type(require_coverage) is not bool or (
        (require_coverage or coverage_review is not None) and not callable(coverage_review)
    ):
        return DisplayDecision("withheld", unconfirmed, "coverage_review_missing")

    def approved(action, text, status, fallback):
        # These checks only tighten the existing independent review and policies.
        if mode != "review" and language_review(question, text, loc) is not True:
            return DisplayDecision("withheld", unconfirmed, "language_unverified")
        if mode == "doctrinal":
            pieces = guard._split_sentences(text)
            if not pieces or not all(
                tahqiq.mirror(candidate, NOEL_QUESTION).conforme_avant
                for candidate in (pieces[0], text)
            ):
                return DisplayDecision("withheld", unconfirmed, "doctrinal_scope_unconfirmed")
        if coverage_review is not None:
            try:
                complete = coverage_review(question, text)
            except Exception:
                return DisplayDecision("withheld", fallback, "coverage_review_error")
            if complete is not True:
                return DisplayDecision("withheld", fallback, "coverage_unconfirmed")
        return DisplayDecision(action, text, status)

    try:
        observation = host_observation.observe_turn(
            question, draft, manifest=manifest, enabled=True,
            outline_reviewer=outline_reviewer, resolve_passage=resolve_passage,
            judge=judge, propose=propose, normalize_hadith_labels=normalize_hadith_labels,
        )
        review = observation.diagnostic
        if review is None:
            return DisplayDecision("withheld", unconfirmed, observation.status)
        fallback = contradicted if State.CONTRADICTOIRE in review.before else unconfirmed
        if (review.status == "suggestion_reviewed" and review.suggestion is not None
                and review.after and all(s is State.CONFORME for s in review.after)):
            # Native review_once already ran Guard and Minhāj on these exact bytes.
            return approved("corrected", review.suggestion, review.status, fallback)
        if review.status == "unchanged" and review.before and all(s is State.CONFORME for s in review.before):
            # Native observation does not apply these policy checks to unchanged text.
            if manhaj._publication_aligned(draft, question):
                return approved("kept", draft, review.status, fallback)
            return DisplayDecision("withheld", fallback, "policy_refused")
        return DisplayDecision("withheld", fallback, review.status)
    except Exception:
        return DisplayDecision("withheld", unconfirmed, "review_error")


@dataclass(frozen=True)
class WebLead:
    """Discovery data only; this is not a passage or an attestation."""
    url: str
    excerpt: str


def decide_web_display(question: str, draft: str, *, manifest: object,
                       coverage_review, resolve_web_passage,
                       enabled: bool = False, language: str = "fr",
                       mode: str = "review", language_review=None,
                       outline_reviewer=None, resolve_passage=None, search_fn=None,
                       judge=None, propose=None,
                       normalize_hadith_labels: bool = False) -> DisplayDecision:
    """Review a draft for a host, with documentary Web search on local misses.

    The trusted host's resolve_web_passage(reference, leads) opens and
    independently attests the exact passage; it must not attest a snippet.
    The independent coverage reviewer is mandatory. Serve only decision.text.
    """
    if enabled is not True:
        return DisplayDecision("disabled", None, "disabled")

    loc = language if type(language) is str and language in _FALLBACKS else "fr"
    if not callable(coverage_review):
        return DisplayDecision("withheld", _FALLBACKS[loc][1], "coverage_review_missing")
    if not callable(resolve_web_passage) or (resolve_passage is not None and not callable(resolve_passage)):
        return DisplayDecision("withheld", _FALLBACKS[loc][1], "documentary_resolver_missing")

    leads = None
    incompatible = False

    def resolve(ref):
        nonlocal leads, incompatible
        passage = resolve_passage(ref) if resolve_passage is not None else None
        if passage is not None:
            return passage

        if leads is None:
            from . import web_fallback

            # No private draft or validator goes to the discovery layer.
            # Cache the absence as well as success, for this decision only.
            leads = ()
            result = web_fallback.fallback(question, search_fn=search_fn, documentary_only=True)
            incompatible = result.statut == "configuration_documentaire_incompatible"
            leads = tuple(dict.fromkeys(
                WebLead(hit["url"], hit["content"]) for hit in result.filtered_results
            ))
        return resolve_web_passage(ref, leads) if leads else None

    decision = decide_display(
        question, draft, manifest=manifest, enabled=True, language=language,
        mode=mode, language_review=language_review, outline_reviewer=outline_reviewer,
        resolve_passage=resolve, judge=judge, propose=propose, require_coverage=True,
        coverage_review=coverage_review, normalize_hadith_labels=normalize_hadith_labels,
    )
    if incompatible and decision.action == "withheld" and decision.review_status == "source_unverified":
        return DisplayDecision(decision.action, decision.text, "configuration_documentaire_incompatible")
    return decision

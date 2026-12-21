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


_LANGUAGE_REVIEW_UNSET = object()


def _language_review_configuration(mode, language, reviewer):
    if reviewer is _LANGUAGE_REVIEW_UNSET and mode == "review":
        return None
    if not callable(reviewer):
        return "language_review_missing"
    if type(language) is not str or language not in _FALLBACKS:
        return "language_invalid"
    return None


def decide_display(question: str, draft: str, *, manifest: object,
                   enabled: bool = False, language: str = "fr",
                   mode: str = "review", language_review=_LANGUAGE_REVIEW_UNSET,
                   outline_reviewer=None, resolve_passage=None,
                   judge=None, propose=None, require_coverage: bool = True,
                   coverage_review=None, normalize_hadith_labels: bool = False,
                   review_diagnostic=None) -> DisplayDecision:
    """Call before sending any bytes; the host sends only this result's text.

    Never return the draft on refusal, unavailable evidence or policy failure.
    Disabled is not an authorization to release anything from this API.
    A host must supply a separate, trusted scope reviewer for the exact
    question and final text. Fidelity checks alone cannot establish scope.
    The legacy require_coverage flag is accepted only when strictly True.
    An optional private review_diagnostic(code) receives only fixed codes
    (source_missing, judge_timeout); this does not change public decisions.
    For timeouts, the host judge must raise TimeoutError, not return NON_VERIFIE.
    """
    if enabled is not True:
        return DisplayDecision("disabled", None, "disabled")
    loc = language if type(language) is str and language in _FALLBACKS else "fr"
    contradicted, unconfirmed = _FALLBACKS[loc]
    if type(mode) is not str or mode not in ("review", "doctrinal", "comparative"):
        return DisplayDecision("withheld", unconfirmed, "mode_invalid")
    if mode == "doctrinal" and noel_intent(question) != "ruling":
        return DisplayDecision("withheld", unconfirmed, "doctrinal_scope_unconfirmed")
    language_error = _language_review_configuration(mode, language, language_review)
    if language_error is not None:
        return DisplayDecision("withheld", unconfirmed, language_error)

    if require_coverage is not True:
        return DisplayDecision("withheld", unconfirmed, "coverage_required")
    if not callable(coverage_review):
        return DisplayDecision("withheld", unconfirmed, "coverage_review_missing")

    def approved(action, text, status, fallback):
        # These checks only tighten the existing independent review and policies.
        if language_review is not _LANGUAGE_REVIEW_UNSET:
            try:
                language_ok = language_review(question, text, loc)
            except Exception:
                return DisplayDecision("withheld", unconfirmed, "language_review_error")
            if language_ok is not True:
                return DisplayDecision("withheld", unconfirmed, "language_unverified")
        if mode == "doctrinal":
            pieces = guard._split_sentences(text)
            if not pieces or not all(
                tahqiq.mirror(candidate, NOEL_QUESTION).conforme_avant
                for candidate in (pieces[0], text)
            ):
                return DisplayDecision("withheld", unconfirmed, "doctrinal_scope_unconfirmed")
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
            review_diagnostic=review_diagnostic,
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
                       mode: str = "review", language_review=_LANGUAGE_REVIEW_UNSET,
                       outline_reviewer=None, resolve_passage=None, search_fn=None,
                       judge=None, propose=None,
                       normalize_hadith_labels: bool = False,
                       timeout_fallback_expected_edition=None,
                       documentary_diagnostic=None, review_diagnostic=None) -> DisplayDecision:
    """Review a draft for a host, with documentary Web search on local misses.

    The trusted host's resolve_web_passage(reference, leads) opens and
    independently attests the exact passage; it must not attest a snippet.
    The optional administrator callback timeout_fallback_expected_edition(ref)
    returns the exact requested edition from trusted host policy, or None to
    refuse a Web retry. It is consulted only after a local TimeoutError;
    never derive it from the draft, a lead or the resolver's returned edition.
    The Web resolver remains responsible for publisher/source policy.
    documentary_diagnostic reports discovery/fallback; review_diagnostic
    reports review-stage misses and judge timeouts. Both are private, receive
    fixed codes only, and cannot change publication on error. The independent
    coverage reviewer is mandatory. Serve only decision.text.
    """
    if enabled is not True:
        return DisplayDecision("disabled", None, "disabled")

    loc = language if type(language) is str and language in _FALLBACKS else "fr"
    if not callable(coverage_review):
        return DisplayDecision("withheld", _FALLBACKS[loc][1], "coverage_review_missing")
    if not callable(resolve_web_passage) or (resolve_passage is not None and not callable(resolve_passage)):
        return DisplayDecision("withheld", _FALLBACKS[loc][1], "documentary_resolver_missing")

    if (timeout_fallback_expected_edition is not None
            and not callable(timeout_fallback_expected_edition)):
        return DisplayDecision("withheld", _FALLBACKS[loc][1], "documentary_timeout_policy_invalid")

    leads = None
    incompatible = False
    discovery_status = None
    known_missing = False

    def diagnose(code):
        if callable(documentary_diagnostic):
            try:
                documentary_diagnostic(code)
            except Exception:
                # Telemetry is not a source of evidence and may be offline.
                pass

    def missing():
        nonlocal known_missing
        known_missing = True
        return None

    def resolve_web(ref):
        nonlocal leads, incompatible, discovery_status
        if leads is None:
            from . import web_fallback

            # No private draft or validator goes to the discovery layer.
            # Cache the absence as well as success, for this decision only.
            leads = ()
            result = web_fallback.fallback(question, search_fn=search_fn, documentary_only=True)
            discovery_status = result.statut
            incompatible = discovery_status == "configuration_documentaire_incompatible"
            leads = tuple(dict.fromkeys(
                WebLead(hit["url"], hit["content"]) for hit in result.filtered_results
            ))
        return resolve_web_passage(ref, leads) if leads else None

    def resolve_after_timeout(ref):
        if timeout_fallback_expected_edition is None:
            diagnose("local_timeout_retry_disabled")
            return None
        try:
            edition = timeout_fallback_expected_edition(ref)
        except Exception:
            diagnose("local_timeout_policy_error")
            return None
        if not host_observation._text(edition, host_observation.MAX_LABEL):
            diagnose("local_timeout_edition_unpinned")
            return None
        try:
            passage = resolve_web(ref)
        except Exception:
            diagnose("local_timeout_web_error")
            return None
        if passage is None:
            if incompatible:
                diagnose("local_timeout_web_incompatible")
                return None
            if discovery_status == "erreur_fournisseur":
                diagnose("local_timeout_web_provider_error")
                return None
            diagnose("local_timeout_web_no_passage")
            return missing()
        if not host_observation._passage(passage, ref):
            diagnose("local_timeout_web_invalid_passage")
            return None
        if passage.evidence.edition != edition:
            diagnose("local_timeout_web_wrong_edition")
            return None
        # observe_turn caches the outcome per exact reference across both
        # reviews. This is an alternate route to a passage, not authorization
        # to publish or to substitute contrary evidence after a verdict.
        diagnose("local_timeout_web_passage_resolved")
        return passage

    def resolve(ref):
        try:
            passage = resolve_passage(ref) if resolve_passage is not None else None
        except TimeoutError:
            return resolve_after_timeout(ref)
        except Exception:
            diagnose("local_resolver_error")
            return None
        if passage is not None:
            if callable(documentary_diagnostic) and not host_observation._passage(passage, ref):
                diagnose("local_passage_invalid")
            return passage
        passage = resolve_web(ref)
        if passage is None and not incompatible and discovery_status != "erreur_fournisseur":
            return missing()
        return passage

    def review_event(code):
        # A failed/disabled lookup is not a successful search with no passage.
        if code != "source_missing" or known_missing:
            review_diagnostic(code)

    decision = decide_display(
        question, draft, manifest=manifest, enabled=True, language=language,
        mode=mode, language_review=language_review, outline_reviewer=outline_reviewer,
        resolve_passage=resolve, judge=judge, propose=propose, require_coverage=True,
        coverage_review=coverage_review, normalize_hadith_labels=normalize_hadith_labels,
        review_diagnostic=review_event if callable(review_diagnostic) else None,
    )
    if incompatible and decision.action == "withheld" and decision.review_status == "source_unverified":
        return DisplayDecision(decision.action, decision.text, "configuration_documentaire_incompatible")
    return decision

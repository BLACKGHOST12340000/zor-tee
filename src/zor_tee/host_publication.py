"""Explicit pre-display gate. Not a generator, transport, or storage layer."""
from dataclasses import dataclass
from typing import Optional

from . import guard, host_observation, manhaj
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
                   outline_reviewer=None, resolve_passage=None,
                   judge=None, propose=None) -> DisplayDecision:
    """Call before sending any bytes; the host sends only this result's text.

    Never return the draft on refusal, unavailable evidence or policy failure.
    Disabled is not an authorization to release anything from this API.
    """
    if enabled is not True:
        return DisplayDecision("disabled", None, "disabled")
    loc = language if type(language) is str and language in _FALLBACKS else "fr"
    contradicted, unconfirmed = _FALLBACKS[loc]
    try:
        observation = host_observation.observe_turn(
            question, draft, manifest=manifest, enabled=True,
            outline_reviewer=outline_reviewer, resolve_passage=resolve_passage,
            judge=judge, propose=propose,
        )
        review = observation.diagnostic
        if review is None:
            return DisplayDecision("withheld", unconfirmed, observation.status)
        fallback = contradicted if State.CONTRADICTOIRE in review.before else unconfirmed
        if (review.status == "suggestion_reviewed" and review.suggestion is not None
                and review.after and all(s is State.CONFORME for s in review.after)):
            # Native review_once already ran Guard and Minhāj on these exact bytes.
            return DisplayDecision("corrected", review.suggestion, review.status)
        if review.status == "unchanged" and review.before and all(s is State.CONFORME for s in review.before):
            # Native observation does not apply these policy checks to unchanged text.
            if guard.check(draft, question).allowed and manhaj.analyze_infiltration(draft, question).orthodox_aligned:
                return DisplayDecision("kept", draft, review.status)
            return DisplayDecision("withheld", fallback, "policy_refused")
        return DisplayDecision("withheld", fallback, review.status)
    except Exception:
        return DisplayDecision("withheld", unconfirmed, "review_error")

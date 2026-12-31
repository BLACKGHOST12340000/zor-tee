"""Use an existing Hifz store for private draft discovery, never as proof.

This opt-in host entry point performs no write, fallback generation or auto-
learning. Publication policy remains in host_publication.decide_display.
"""

from . import host_observation, host_onboarding, host_publication
from .hifz import HifzStore, LookupResult


def decide_hifz_display(
    question: str,
    *,
    store: HifzStore,
    manifest: object,
    enabled: bool = False,
    language: str = "fr",
    language_review=host_publication._LANGUAGE_REVIEW_UNSET,
    outline_reviewer=None,
    resolve_passage=None,
    judge=None,
    propose=None,
    coverage_review=None,
    normalize_hadith_labels: bool = False,
) -> host_publication.DisplayDecision:
    """Review a remembered draft against the actual question and exact source.

    Configure a host-owned outline reviewer, exact passage resolver, fidelity
    judge and independent coverage reviewer. The proposer may suggest a local
    correction but may not authorize it. A match score (even 1.0) and indexed
    source IDs are never used as evidence or forwarded to the reviewers.

    Serve only the returned decision's text, never an original Hifz answer.
    A decision with no text gives the host no candidate to publish. The host
    may use a separately reviewed generation path on a miss or a refusal.
    """
    def withhold(status: str) -> host_publication.DisplayDecision:
        return host_publication.DisplayDecision("withheld", None, status)

    if enabled is not True:
        return host_publication.DisplayDecision("disabled", None, "disabled")
    if (not isinstance(store, HifzStore)
            or not host_observation._text(question, host_observation.MAX_TURN)):
        return withhold("invalid_input")
    if type(normalize_hadith_labels) is not bool:
        return withhold("reference_config_invalid")
    language_error = host_publication._language_review_configuration("review", language, language_review)
    if language_error is not None:
        return withhold(language_error)
    if not callable(coverage_review):
        return withhold("coverage_review_missing")
    if not all(callable(hook) for hook in (outline_reviewer, resolve_passage, judge, propose)):
        return withhold("hooks_missing")
    if host_onboarding.plan(manifest)["status"] != "observation_candidate":
        return withhold("integration_gaps")
    try:
        found = store.peek(question)
        if (type(found) is not LookupResult
                or type(found.hit) is not bool or type(found.conflict) is not bool):
            return withhold("hifz_candidate_invalid")
        if found.guard_status not in ("", "guard_review", "guard_blocked"):
            return withhold("hifz_candidate_invalid")
        if found.guard_status:
            return withhold(found.guard_status)
        if found.conflict:
            return withhold("hifz_conflict")
        if not found.hit:
            return withhold("hifz_miss")
        draft = found.answer
        if not host_observation._text(draft, host_observation.MAX_TURN):
            return withhold("hifz_candidate_invalid")
    except Exception:
        return withhold("hifz_read_error")

    return host_publication.decide_display(
        question, draft, manifest=manifest, enabled=True, language=language,
        language_review=language_review,
        outline_reviewer=outline_reviewer, resolve_passage=resolve_passage,
        judge=judge, propose=propose, normalize_hadith_labels=normalize_hadith_labels,
        require_coverage=True, coverage_review=coverage_review,
    )

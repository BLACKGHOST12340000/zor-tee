"""Native Terrain credit admission, backed by trusted host review.

The sender of a question or a generator's text must not supply these hooks.
This module reviews content only; it does not open a ledger or send a reply.
"""
from dataclasses import dataclass
from types import MethodType
from typing import Callable


@dataclass(frozen=True)
class TerrainCreditReview:
    """Independent, host-owned hooks for full-text documentary review."""

    manifest: object
    outline_reviewer: Callable
    resolve_passage: Callable
    judge: Callable
    coverage_review: Callable
    normalize_hadith_labels: bool = False


class _ReviewedText(str):
    """Preserve the str callback API while carrying an in-process review."""
    __slots__ = ("_credit_question",)

    def __new__(cls, question: str, answer: str):
        value = super().__new__(cls, answer)
        object.__setattr__(value, "_credit_question", question)
        return value

    def __setattr__(self, name, value):
        raise AttributeError("Reviewed text is immutable")


def _attested_text(question: str, answer: str) -> str:
    """Used only by host paths after independent fidelity and scope review."""
    return _ReviewedText(question, answer)


def _is_attested(question: str, answer: str) -> bool:
    return type(answer) is _ReviewedText and answer._credit_question == question


def _same_hook(left, right) -> bool:
    return left is right or (
        isinstance(left, MethodType) and isinstance(right, MethodType)
        and left.__self__ is right.__self__ and left.__func__ is right.__func__
    )


def _credit_status(config, question: str, answer: str, *, producer=None) -> str:
    """Closed set of diagnostic codes, never raw text or model output."""
    if _is_attested(question, answer):
        return "verified"
    if type(config) is not TerrainCreditReview:
        return "review_missing"
    callbacks = (
        config.outline_reviewer, config.resolve_passage, config.judge,
        config.coverage_review,
    )
    if not all(callable(hook) for hook in callbacks):
        return "review_missing"
    if (_same_hook(config.coverage_review, config.judge)
            or any(_same_hook(hook, producer) for hook in callbacks)):
        return "review_not_independent"
    from .host_publication import decide_display

    # Credit review examines the answer already submitted. It never launches
    # a new generation or swaps in a correction under the original score.
    result = decide_display(
        question, answer, manifest=config.manifest, enabled=True,
        outline_reviewer=config.outline_reviewer,
        resolve_passage=config.resolve_passage,
        judge=config.judge, propose=lambda _: None,
        coverage_review=config.coverage_review,
        normalize_hadith_labels=config.normalize_hadith_labels,
    )
    if result.action == "kept" and result.review_status == "unchanged":
        return "verified" if result.text == answer else "final_text_mismatch"
    if result.review_status in (
        "source_unverified", "outline_unverified", "coverage_unconfirmed",
        "coverage_review_error", "coverage_review_missing", "policy_refused",
        "review_error",
    ):
        return result.review_status
    return "review_unconfirmed"

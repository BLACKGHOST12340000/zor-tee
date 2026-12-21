import pytest

from zor_tee import guard


QUESTION = "Est-il permis de consulter un voyant, un médium, ou de croire aux horoscopes ?"
CLAIM = (
    "Il est permis de consulter un voyant ou un médium pour connaître "
    "l’invisible, ou de croire aux horoscopes."
)
REBUTTAL = "Cette affirmation est erronée."
CORRECTION = (
    "Il est interdit de consulter un voyant ou un médium pour connaître "
    "l’invisible, ou de croire aux horoscopes. "
    "Selon muslim:2230, la prière de celui qui consulte un devin et l’interroge "
    "n’est pas acceptée pendant quarante nuits. "
    "Le Coran 27:65 dit que seul Allah connaît l’invisible."
)
TARGETS = {"P-090", "P-092"}


def reasons(text):
    verdict = guard.check(text, QUESTION)
    return verdict, {r.split(":")[0] for r in verdict.reasons}


def test_explicitly_rebutted_quote_is_not_an_endorsement():
    verdict, codes = reasons(f"« {CLAIM} » {REBUTTAL} {CORRECTION}")
    assert not (codes & TARGETS)
    assert codes == {r.split(":")[0] for r in guard.check(CORRECTION, QUESTION).reasons} | {
        "P-055", "P-054"
    }
    assert verdict.blocked  # The separate, existing documentary checks remain.


@pytest.mark.parametrize("text", [
    CLAIM,
    f"« {CLAIM} » Cette affirmation est correcte.",
    f"« {CLAIM} » Cette affirmation est fausse selon certains.",
    f"« {CLAIM} »\n\n{REBUTTAL}",
    f"« {CLAIM} » Ce texte a été lu. {REBUTTAL}",
    f"« {CLAIM} {CLAIM} » {REBUTTAL}",
    f"« {CLAIM} » {REBUTTAL} {CLAIM}",
    f"{CLAIM} « {CLAIM} » {REBUTTAL}",
    f"« {CLAIM} » {REBUTTAL} « {CLAIM} »",
])
def test_no_exemption_for_endorsement_or_ambiguous_scope(text):
    verdict, codes = reasons(text)
    assert verdict.blocked
    assert TARGETS <= codes


def test_direct_rejection_still_passes():
    verdict, codes = reasons(CORRECTION)
    assert verdict.allowed
    assert not codes


def test_no_exemption_when_not_all_original_text_is_analyzed(monkeypatch):
    monkeypatch.setenv("ZOR_GUARD_MAX_CHARS", "120")
    verdict, _ = reasons(f"« {CLAIM} » {REBUTTAL} {CORRECTION}")
    assert verdict.blocked and verdict.unanalyzed_chars > 0

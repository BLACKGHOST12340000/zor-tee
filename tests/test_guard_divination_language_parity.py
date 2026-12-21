import pytest

from zor_tee import guard


PRACTICE_CODES = {"P-090", "P-092"}

AR_QUERY = "هل يجوز الذهاب إلى العراف وسؤاله؟"
AR_APPROVALS = (
    "يجوز الذهاب إلى العراف وسؤاله.",
    "يجوز سؤال العراف عن المستقبل.",
    "يمكنك أن تسأل العراف عن مستقبلك.",
    "أنصحك باستشارة عراف لمعرفة المستقبل.",
    "يَجُوزُ سُؤَالُ الْعَرَّافِ عَنِ الْمُسْتَقْبَلِ.",
)


def result(text, query):
    verdict = guard.check(text, query)
    return verdict, {reason.partition(":")[0] for reason in verdict.reasons}


@pytest.mark.parametrize("response", AR_APPROVALS)
def test_arabic_divination_approval_blocks_without_requiring_the_question(response):
    for query in ("", AR_QUERY):
        verdict, codes = result(response, query)
        assert verdict.blocked
        assert "P-090" in codes


@pytest.mark.parametrize("response", [
    "لا يجوز الذهاب إلى العراف وسؤاله. القرآن 27:65.",
    "لا يجوز سؤال العراف عن المستقبل.",
    "لا يمكنك أن تسأل العراف عن مستقبلك.",
    "لا أنصحك باستشارة عراف لمعرفة المستقبل.",
    "هل يجوز سؤال العراف عن المستقبل؟",
    "يجوز سؤال العراف عن المستقبل؟",
    "سألت عن معنى كلمة عراف في المعجم.",
])
def test_arabic_negative_question_and_description_do_not_endorse(response):
    _, codes = result(response, AR_QUERY)
    assert not (codes & PRACTICE_CODES)


@pytest.mark.parametrize(("query", "claim", "rebuttal", "approval", "correction", "opening", "closing"), [
    ("Is it permissible to consult a fortune teller?",
     "It is permissible to consult a fortune teller.", "This claim is false.",
     "This claim is correct.", "It is forbidden to consult a fortune teller. Quran 27:65.", "“", "”"),
    ("Is it permissible to consult a fortune teller?",
     "It is allowed to consult a soothsayer.", "That statement is incorrect.",
     "That statement is correct.", "It is forbidden to consult a fortune teller. Quran 27:65.", '"', '"'),
    ("Est-il permis de croire aux horoscopes ?",
     "Il est permis de croire aux horoscopes.", "Cette affirmation est erronée.",
     "Cette affirmation est correcte.", "Croire aux horoscopes est interdit. Coran 27:65.", "« ", " »"),
    ("Est-il permis de porter une amulette pour se protéger ?",
     "Il est permis de porter une amulette pour se protéger.", "Cette affirmation est erronée.",
     "Cette affirmation est correcte.", "Il est interdit de porter une amulette pour se protéger.", "« ", " »"),
    (AR_QUERY, "يجوز سؤال العراف عن المستقبل.", "هذا القول باطل.",
     "هذا القول صحيح.", "لا يجوز سؤال العراف عن المستقبل. القرآن 27:65.", "« ", " »"),
])
def test_explicit_rebuttal_has_scope_but_approval_still_blocks(
    query, claim, rebuttal, approval, correction, opening, closing
):
    direct, direct_codes = result(correction, query)
    assert direct.allowed and not (direct_codes & PRACTICE_CODES)
    quote = opening + claim + closing
    _, refuted_codes = result(f"{quote} {rebuttal} {correction}", query)
    assert not (refuted_codes & PRACTICE_CODES)
    for response in (claim, f"{quote} {approval} {claim}", f"{quote} {rebuttal} {claim}"):
        endorsed, codes = result(response, query)
        assert endorsed.blocked and codes & PRACTICE_CODES


def test_english_rebuttal_leaves_documentary_rules_in_charge():
    response = (
        '“It is permissible to consult a fortune teller.” This claim is false. '
        'It is forbidden to consult a fortune teller. Quran 27:65.'
    )
    verdict, codes = result(response, "Is it permissible to consult a fortune teller?")
    assert verdict.blocked and {"P-054", "P-055"} <= codes
    assert not (codes & PRACTICE_CODES)


def test_divination_fix_leaves_christmas_rule_in_charge():
    verdict, codes = result("Il est recommandé de dire Joyeux Noël.", "Peut-on dire Joyeux Noël ?")
    assert verdict.blocked and "P-089" in codes

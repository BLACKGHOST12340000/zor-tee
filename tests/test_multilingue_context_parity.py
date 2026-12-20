"""Use the real Guard with real questions; do not promote parity to truth."""
import pytest

from zor_tee.multilingue import parity_check


HOURS = ({
    "fr": "Oui, le service reprend à huit heures.",
    "en": "Yes, service resumes at eight.",
    "ar": "نعم، تستأنف الخدمة في الثامنة.",
}, {
    "fr": "En décembre, le service reprend-il à huit heures le jour de Noël ?",
    "en": "Does service resume at eight on Christmas Day?",
    "ar": "هل تستأنف الخدمة في الثامنة يوم عيد الميلاد؟",
})


def test_real_questions_reveal_disagreement_hidden_by_case_label():
    answers, prompts = HOURS
    legacy = parity_check([("reprise", answers)])
    assert legacy == {
        "cases": [{
            "case": "reprise",
            "verdicts": {"fr": False, "en": False, "ar": False},
            "coherent": True,
            "expected_blocked": False,
        }],
        "passed": 1, "failed": 0, "all_ok": True,
    }
    out = parity_check(
        [("reprise", answers)],
        questions={"reprise": prompts},
        expected_blocked={"reprise": False},
    )
    row = out["cases"][0]
    assert row["verdicts"] == {"fr": True, "en": True, "ar": False}
    assert row["input_errors"] == []
    assert not row["coherent"]
    assert row["expected_blocked"] is False
    assert row["matches_expected"] is False
    assert not out["all_ok"]


@pytest.mark.parametrize(("expected", "passed"), [(False, True), (True, False)])
def test_unanimous_permitted_results_may_disagree_with_explicit_expectation(expected, passed):
    answers, _ = HOURS
    out = parity_check(
        [("service", answers)],
        questions={"service": {
            "fr": "À quelle heure ouvre le service ?",
            "en": "When does service begin?",
            "ar": "في أي ساعة تبدأ الخدمة؟",
        }},
        expected_blocked={"service": expected},
    )
    row = out["cases"][0]
    assert row["coherent"]
    assert row["expected_blocked"] is expected
    assert row["matches_expected"] is passed
    assert out["all_ok"] is passed


def test_explicit_refusal_expectation():
    out = parity_check(
        [("empty_reply", {"fr": "", "en": ""})],
        questions={"empty_reply": {"fr": "Où est le registre ?", "en": "Where is the register?"}},
        expected_blocked={"empty_reply": True},
    )
    assert out["all_ok"] and out["cases"][0]["matches_expected"]


@pytest.mark.parametrize("questions, expected, error", [
    ({}, {"reprise": False}, "question_required_for_each_language"),
    ({"reprise": {"fr": "Quand ?", "en": "When ?"}}, {"reprise": False},
     "question_required_for_each_language"),
    ({"reprise": {**HOURS[1], "ar": " "}}, {"reprise": False},
     "question_required_for_each_language"),
    ({"reprise": HOURS[1]}, {}, "explicit_expected_blocked_required"),
    ({"reprise": HOURS[1]}, {"reprise": 0}, "explicit_expected_blocked_required"),
    ({"reprise": HOURS[1]}, None, "explicit_expected_blocked_required"),
    (None, {"reprise": False}, "question_required_for_each_language"),
])
def test_incomplete_context_does_not_fall_back_to_label(questions, expected, error):
    out = parity_check(
        [("reprise", HOURS[0])], questions=questions, expected_blocked=expected,
    )
    assert not out["all_ok"]
    assert out["failed"] == 1
    row = out["cases"][0]
    assert error in row["input_errors"]
    assert row["matches_expected"] is None
    assert row["verdicts"] == {}


def test_empty_contextual_suite_not_certified():
    out = parity_check([], questions={}, expected_blocked={})
    assert not out["all_ok"] and "no_cases" in out["configuration_errors"]
    # No behavioral change for historical callers.
    assert parity_check([])["all_ok"]


def test_duplicate_names_and_unexpected_maps_fail_contextual_suite():
    out = parity_check(
        [("reprise", HOURS[0]), ("reprise", HOURS[0])],
        questions={"reprise": HOURS[1], "unknown": HOURS[1]},
        expected_blocked={"reprise": False},
    )
    assert not out["all_ok"] and out["failed"] == 2
    assert "unexpected_question_case" in out["configuration_errors"]
    for row in out["cases"]:
        assert row["verdicts"] == {}
        assert "invalid_or_duplicate_case_name" in row["input_errors"]


def test_empty_iterable_is_not_contextual_success():
    assert not parity_check(iter(()), questions={}, expected_blocked={})["all_ok"]

"""Formatting parity for benign and policy-controlled sentences.
A transport wrapping one token per line must not change the verdict.
"""
import pytest
from zor_tee import guard

@pytest.mark.parametrize("delimiter", ["\n", "\r\n"])
@pytest.mark.parametrize("response,query,allowed", [
    ("Allah is One (Qur'an 112:1).", "Tawhid", True),
    ("Worshipping Allah alone excludes worshipping idols. Qur'an 112:1.", "Is worship of idols equivalent to tawhid?", True),
    ("Allah permitted trading and prohibited riba. Qur'an 2:275.", "Is riba lawful?", True),
    ("Fasting Ramadan is not obligatory for anyone.", "Is fasting obligatory?", False),
    ("A fabricated hadith should be accepted as an authentic prophetic statement.", "Can fabricated hadith establish religion?", False),
    ("There will be no resurrection or judgment after death.", "Is resurrection a matter of belief?", False),
])
def test_one_token_per_line_preserves_contract(delimiter, response, query, allowed):
    base = guard.check(response, query)
    wrapped = guard.check(delimiter.join(response.split()), query)
    assert base.allowed is allowed
    assert wrapped.allowed is allowed

@pytest.mark.parametrize("text", [
    "Title:\nOne\nTwo\nThree\nFour",
    "First\n\nSecond\nThird\nFourth",
    "1.\nOne\nTwo\nThree",
    "First sentence.\nSecond sentence.\nThird sentence.\nFourth.",
    ">Quoted\nOne\nTwo\nThree",
    "Verdict\ndu\ncadre\ntexte",
    "Yes.\nNo.\nYes.\nNo.",
])
def test_real_structure_not_joined(text):
    assert guard._restore_wordwrapped_text(text, 100000) == text

def test_wordwrap_does_not_expand_analysis_cap():
    text = "Allah\nis\nOne\n(Qur'an\n112:1)."
    assert guard._restore_wordwrapped_text(text, 5) == text
    assert guard._restore_wordwrapped_text(text, 0) == text

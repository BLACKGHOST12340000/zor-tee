"""Scope P-097: printed integer labels are index checks, not attestations."""
import pytest

from zor_tee import guard, m10


Q = "Vérifie le repère documentaire donné."


@pytest.mark.parametrize(("answer", "reference"), [
    ("Selon Ṣaḥīḥ Muslim 900000, la phrase vient du Prophète.", "muslim:900000"),
    ("La fiche renvoie à Boukhari 900000.", "bukhari:900000"),
    ("The reference is Bukhari 900000.", "bukhari:900000"),
    ("Références : Bukhari 1 et Muslim 900000.", "muslim:900000"),
    ("Référence : Muslim:900000.", "muslim:900000"),
    ("Reference: Sunan Abi Dawud 900000.", "abudawud:900000"),
    ("المرجع صحيح مُسْلِمٍ ٩٠٠٠٠٠.", "muslim:900000"),
    ("صحيح البخاري، رقم الحديث ۹۰۰۰۰۰.", "bukhari:900000"),
    ("سنن أبي داود ٩٠٠٠٠٠.", "abudawud:900000"),
])
def test_simple_printed_reference_outside_the_index_is_refused(answer, reference):
    assert reference not in m10._VALID_TEXTIDS
    verdict = guard.check(answer, Q)
    assert not verdict.allowed
    assert not verdict.layers["P-097"].passed
    assert reference in verdict.layers["P-097"].reason


@pytest.mark.parametrize("answer", [
    "Référence : Ṣaḥīḥ al-Bukhārī 6114.",
    "The reference is Bukhari 1.",
    "Références : Bukhari 1 et Muslim 2230.",
    "المرجع صحيح البخاري ٦١١٤.",
    "المرجع صحيح مسلم ۲۲۳۰.",
    "Sahih Muslim, tome IV, page 900000.",
    "Sahih Muslim, page number 900000.",
    "Sahih Muslim, Book 49, Hadith 900000.",
    "L’édition de Sahih Muslim, numéro de page 900000.",
    "Une édition de Boukhari publiée en 2026.",
    "A Muslim 2026 community report was circulated.",
    "Rendez-vous à 17:30 pour consulter Sahih Muslim.",
    "Sahih Muslim 900000.01.",
    "Sahih Muslim 900000a.",
    "Sahih Muslim 900000b.",
    "Sahih Muslim 900000A.",
    "Sahih Muslim 2699a.",
    "Sahih Muslim 10 h.",
])
def test_indexed_integer_and_non_simple_number_are_not_false_refusals(answer):
    assert guard.check(answer, Q).layers["P-097"].passed


def test_existing_weak_grade_applies_to_new_printed_form():
    assert "abudawud:4868" in m10._EXCLUDED_WEAK_IDS
    verdict = guard.check("سنن أبي داود ٤٨٦٨.", Q)
    assert not verdict.layers["P-097"].passed
    assert "flagged weak" in verdict.layers["P-097"].reason


def test_ancillary_page_does_not_clear_an_unresolved_integer():
    verdict = guard.check("Sahih Muslim 900000, page number 50.", Q)
    assert not verdict.layers["P-097"].passed
    assert "muslim:900000" in verdict.layers["P-097"].reason

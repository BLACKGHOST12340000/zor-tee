"""Scope/normalization regressions using assembled, non-historical chains."""
from dataclasses import asdict, replace

import pytest

from zor_tee.isnad import ChainLinkInput, analyze_chain, compare_hadiths


def chain(*names):
    return [ChainLinkInput(name, "haddathana") for name in names]


STRONG = chain("Abdullah ibn Umar", "Nafi' Mawla Ibn Umar", "Malik ibn Anas", "Al-Bukhari")
WEAK_SHARED = chain("Aisha bint Abi Bakr", "Al-Qasim ibn Muhammad", "Abdullah ibn Muhammad ibn Aqil",
                    "Malik ibn Anas", "Al-Bukhari")
WEAK_DISTINCT = chain("Anas ibn Malik", "Ibn Shihab az-Zuhri", "Ibn Lahi'ah", "Abu Dawud")
CIRCULAR = chain("Aisha bint Abi Bakr", "Urwah ibn az-Zubayr", "Malik ibn Anas", "Abu Dawud", "Abu Dawud")
SINGLE = chain("Aisha bint Abi Bakr")
MURSAL = chain("Al-Hasan al-Basri", "Malik ibn Anas")
GAP = chain("Aisha bint Abi Bakr", "Abdul-Rahman ibn Thabit ibn Thawban", "Ahmad ibn Hanbal")
UNKNOWN = chain("Aisha bint Abi Bakr", "Rapporteur absent du registre", "Malik ibn Anas")


def no_promotion(result):
    assert result.effective_grade_a == result.hadith_a.grade
    assert result.effective_grade_b == result.hadith_b.grade
    assert result.text_attested is False
    assert not result.hadith_a.text_attested and not result.hadith_b.text_attested
    assert not result.hadith_a.acceptable_as_proof and not result.hadith_b.acceptable_as_proof


def test_chain_rank_never_establishes_edition_attribution_or_text_evidence():
    for identifier in ("fixture:catalogue:A", "fixture:catalogue:B"):
        result = asdict(analyze_chain(STRONG, hadith_id=identifier))
        assert result["hadith_id"] == identifier
        assert result["grade"] == "sahih" and result["chain_structurally_acceptable"] is True
        assert result["acceptable_as_proof"] is result["text_attested"] is False


@pytest.mark.parametrize("links", [[], SINGLE, CIRCULAR, MURSAL, GAP, UNKNOWN])
def test_unestablished_or_incomplete_ways_never_corroborate(links):
    assert not analyze_chain(links).elevatable
    for left, right in ((links, STRONG), (STRONG, links), (links, WEAK_DISTINCT)):
        result = compare_hadiths(left, right, content_scope_confirmed=True)
        assert result.relationship == "unassessed"
        no_promotion(result)


def test_two_single_narrators_cannot_be_mutually_elevated():
    r = compare_hadiths(SINGLE, chain("Anas ibn Malik"), content_scope_confirmed=True)
    assert r.winner == "both_rejected"
    no_promotion(r)


@pytest.mark.parametrize(("left", "right"), [(WEAK_SHARED, STRONG), (STRONG, WEAK_SHARED)])
def test_unilateral_elevation_still_requires_no_shared_trunk(left, right):
    result = compare_hadiths(left, right, content_scope_confirmed=True)
    assert set(result.common_narrators) == {"Imam al-Bukhari", "Malik ibn Anas"}
    assert "indépendance" in result.verdict_fr
    no_promotion(result)


@pytest.mark.parametrize("flag", [False, None, 1, "true"])
def test_topic_and_polarity_alone_never_promote(flag):
    result = compare_hadiths(WEAK_SHARED, WEAK_DISTINCT, content_scope_confirmed=flag)
    assert result.relationship == "unassessed" and not result.content_scope_confirmed
    no_promotion(result)


def test_scoped_disjoint_fixture_still_has_structural_comparison_only():
    result = compare_hadiths(WEAK_SHARED, WEAK_DISTINCT, content_scope_confirmed=True)
    assert result.relationship == "shahid" and result.winner == "mutually_elevated"
    assert result.effective_grade_a == result.effective_grade_b == "hasan_li_ghayrihi"
    assert result.hadith_a.grade == result.hadith_b.grade == "daif"
    assert result.content_scope_confirmed and not result.text_attested
    result = compare_hadiths(WEAK_DISTINCT, STRONG, content_scope_confirmed=True)
    assert result.winner == "B" and result.effective_grade_a == "hasan_li_ghayrihi"
    assert not result.text_attested


@pytest.mark.parametrize(("left", "right"), [([], []), (WEAK_SHARED, WEAK_DISTINCT)])
def test_different_topics_never_authenticate_weak_or_empty_chains(left, right):
    result = compare_hadiths(left, right, topic_a="A", topic_b="B", content_scope_confirmed=True)
    assert result.winner == "both_rejected"
    assert result.relationship == "distinct_topics"
    no_promotion(result)


def test_case_is_not_conflict_and_identical_chain_not_corroboration():
    result = compare_hadiths(STRONG, STRONG, polarity_a="prohibits", polarity_b=" Prohibits ",
                              content_scope_confirmed=True)
    assert result.relationship == "same_chain"
    assert result.winner == "both_structurally_acceptable"
    no_promotion(result)


@pytest.mark.parametrize("word", ["sami'tu", "sami’tu", "حدثنا", "حَدَّثَنَا", "أَخْبَرَنَا"])
def test_explicit_audition_unicode_parity(word):
    links = chain("Abdullah ibn Umar", "Nafi' Mawla Ibn Umar", "Al-Walid ibn Muslim", "Abu Dawud")
    links[2] = replace(links[2], wording=word)
    r = analyze_chain(links)
    assert r.grade == "sahih" and "TADLIS_ANANAH" not in r.defect_codes
    assert r.chain_structurally_acceptable is True and r.text_attested is False


@pytest.mark.parametrize("word", ["", "'an", "عَنْ", "il rapporte"])
def test_absent_or_implicit_hearing_is_not_invented(word):
    links = chain("Abdullah ibn Umar", "Nafi' Mawla Ibn Umar", "Al-Walid ibn Muslim", "Abu Dawud")
    links[2] = replace(links[2], wording=word)
    r = analyze_chain(links)
    assert not r.chain_structurally_acceptable
    assert "TADLIS_ANANAH" in r.defect_codes


def test_shared_hasans_limiting_narrator_is_not_independent_support():
    common = "Muhammad ibn Amr ibn Alqamah"
    left = chain("Abdullah ibn Umar", "Nafi' Mawla Ibn Umar", common, "Malik ibn Anas")
    right = chain("Abu Hurayrah", "Abu Salamah ibn Abdur-Rahman", common, "Shu'bah ibn al-Hajjaj")
    r = compare_hadiths(left, right, content_scope_confirmed=True)
    assert r.hadith_a.grade == r.hadith_b.grade == "hasan"
    assert r.common_narrators == [common]
    no_promotion(r)

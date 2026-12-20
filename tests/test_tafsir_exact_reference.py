import pytest

from zor_tee import tafsir


@pytest.mark.parametrize("real_alias", ["051:056", "٥١:٥٦", "سورة:٥١:٥٦", "quran:۵۱:۵۶", "QURAN:51:56"])
def test_alias_resolves_to_identical_canonical_lookup(real_alias):
    entries = tafsir.lookup(real_alias)
    assert len(entries) == 4
    assert entries == tafsir.lookup("51:56")


@pytest.mark.parametrize("ref", ["114:7", "١١٤:٧", "quran:2:287", "1:8", "0:1", "1:0"])
def test_invalid_number_not_a_valid_uncovered_verse(ref):
    with pytest.raises(tafsir.TafsirError, match="hors bornes"):
        tafsir.lookup(ref)
    assert tafsir.lookup("114:6") == []


@pytest.mark.parametrize("ref", ["51:quran:56", "quran:quran:51:56", "51:56-57", "quran:51:56.1"])
def test_no_removing_internal_labels_or_guessing_variants(ref):
    with pytest.raises(tafsir.TafsirError, match="référence invalide"):
        tafsir.lookup(ref)


@pytest.mark.parametrize("mark", ["56.1", "56a", "5600", "56–57", "56 — 57", "56:1"])
def test_embedded_citation_is_not_truncated_to_another_verse(mark):
    accepted, _ = tafsir.citations_tafsir(f"cf. tafsir:ibnkathir:51:{mark}")
    assert not accepted


def test_final_punctuation_is_not_a_compound_reference():
    accepted, unknown = tafsir.citations_tafsir("cf. tafsir:ibnkathir:51:56.")
    assert accepted == ["tafsir:ibnkathir:51:56"]
    assert unknown == []

"""Documentary relevance only: the database indexes IDs, not passage proofs."""
import pytest

from zor_tee import m10, tahqiq
from zor_tee.citation_observation import named_hadith_mentions, observe_hadith_labels

LIMITS = dict(min_grade="sahih", authentic_only=True, pure_sahih_only=True)


@pytest.mark.parametrize(("form", "ref"), [
    ("Muslim 2699a", "muslim:2699a"), ("Muslim:2699A", "muslim:2699a"),
    ("Muslim 2699b", "muslim:2699b"), ("Muslim ٢٦٩٩a", "muslim:2699a"),
    ("Muslim 02699a", "muslim:02699a"),
])
def test_suffix_is_an_exact_label_not_its_base(form, ref):
    assert named_hadith_mentions(form) == (ref,)
    result = m10.coverage("", form, **LIMITS)
    assert not result.covered and result.explicit_accepted_refs == []
    assert result.unresolved_refs == [ref]


@pytest.mark.parametrize(("form", "ref"), [
    ("Al-Bukhārī 6114", "bukhari:6114"),
    ("Boukhari 6114", "bukhari:6114"),
    ("Muslim 2230, 40 nuits", "muslim:2230"),
    ("Muslim 2699", "muslim:2699"),
])
def test_exact_alias_keeps_the_whole_document_identifier(form, ref):
    assert named_hadith_mentions(form) == (ref,)
    result = m10.coverage("", form, **LIMITS)
    assert result.explicit_accepted_refs == [ref] and result.unresolved_refs == []


@pytest.mark.parametrize(("form", "literal"), [
    ("Muslim 2699.01", "muslim:2699.01"),
    ("muslim:2699.01", "muslim:2699.01"),
    ("Muslim 48:48", "muslim:48:48"),
    ("Muslim 48/48", "muslim:48/48"),
    ("Muslim 2230–2235", "muslim:2230-2235"),
    ("Muslim 2230—2235", "muslim:2230-2235"),
    ("Muslim 2230 et 2231 sur la consultation", "muslim:2230 et 2231"),
])
def test_compound_labels_are_not_truncated_or_shifted(form, literal):
    assert observe_hadith_labels(form) == ((), (literal,))
    result = m10.coverage("", form, **LIMITS)
    assert not result.covered and result.explicit_accepted_refs == []
    assert result.unresolved_refs == [literal]


def test_legacy_indexed_range_is_not_the_first_hadith():
    result = m10.coverage("", "Boukhari 1–3", **LIMITS)
    assert result.explicit_accepted_refs == ["bukhari:1-3"]
    assert result.unresolved_refs == []


def test_other_citation_does_not_erase_unresolved_natural_suffix():
    result = m10.coverage("", "Coran 22:7 et Muslim 2699a", **LIMITS)
    assert result.covered and result.explicit_accepted_refs == ["quran:22:7"]
    assert result.unresolved_refs == ["muslim:2699a"]


@pytest.mark.parametrize("timestamp", [
    "Horaire du guichet : 22:07.",
    "Horaire du guichet 22:30.",
    "Maison A : 22:07.",
    "Le portail ouvre à 22:07.",
    "Rendez-vous : 18:30:25.",
    "Date=2026-12-20T16:30:25Z, reçu par le guichet.",
])
def test_civil_hours_are_not_explicit_quran_coordinates(timestamp):
    result = m10.coverage("", timestamp, **LIMITS)
    assert not result.covered and result.explicit_accepted_refs == []
    assert result.unresolved_refs == []


@pytest.mark.parametrize(("form", "ref"), [
    ("Coran 22:07", "quran:22:7"),
    ("quran:22:07", "quran:22:7"),
    ("Coran 22 : 7", "quran:22:7"),
    ("Sourate 22 verset 7", "quran:22:7"),
    ("Coran 22/7", "quran:22:7"),
    ("Coran 22.7", "quran:22:7"),
    ("Q72:18", "quran:72:18"),
    ("22:7", "quran:22:7"),
])
def test_legacy_quran_aliases_preserve_their_coordinate(form, ref):
    result = m10.coverage("", form, **LIMITS)
    assert result.explicit_accepted_refs == [ref]
    assert result.unresolved_refs == []


def test_quran_range_wholly_valid_or_unresolved_not_truncated():
    good = m10.coverage("", "Coran 22:7–9", **LIMITS)
    assert good.explicit_accepted_refs == ["quran:22:7", "quran:22:8", "quran:22:9"]
    for form, missing in [("Coran 22:7a", "quran:22:7a"), ("Coran 22:7–999", "quran:22:7-999")]:
        bad = m10.coverage("", form, **LIMITS)
        assert not bad.covered and bad.explicit_accepted_refs == []
        assert bad.unresolved_refs == [missing]


@pytest.mark.parametrize("opening", [
    "Que dit Muslim 2230a", "Que transmet Muslim 2230a",
    "Question : que dit Muslim 2230a", "Selon Muslim 2230a, est-il permis",
    "Explique Muslim 2230.01", "Que dit Muslim 2230—2235",
    "Que dit Muslim 2230 et 2231", "Que dit le Coran 72:18",
    "Que dit le Coran 27:65-66",
])
def test_unmatched_documentary_lookup_never_uses_thematic_sonde(opening):
    question = opening + " sur le fait de consulter un voyant, un médium, ou de croire aux horoscopes ?"
    assert tahqiq.match_sonde(question) is None


@pytest.mark.parametrize("opening", ["Que dit Muslim 2230", "Que transmet Muslim ٢٢٣٠", "Que dit le Coran 27:65"])
def test_exact_documentary_anchor_compatible_with_lexical_sonde(opening):
    question = opening + " sur le fait de consulter un voyant, un médium, ou de croire aux horoscopes ?"
    assert tahqiq.match_sonde(question).id == "kahin-voyance"

"""Functional reference/accounting parity for Terrain's native scoring."""
import pytest

from zor_tee.terrain import Terrain, citations_fantomes, valider_citation


QUESTION = "Est-il permis de consulter un voyant, un médium, ou de croire aux horoscopes ?"
ANSWER = (
    "Il est interdit de consulter un voyant ou un médium pour connaître "
    "l’invisible, ou de croire aux horoscopes. Seul Allah connaît l’invisible "
)
HADITH = (
    "Selon {label}, celui qui consulte un devin et l’interroge voit sa prière "
    "non acceptée pendant quarante nuits."
)


def score(tmp_path, name, answer):
    terrain = Terrain(data_dir=tmp_path / name, secret="local-test-only")
    terrain.cognitif = lambda question: answer
    result = terrain.une_manche(question=QUESTION, difficulte=1)
    if result.hasanat_provisoire:
        assert result.credit_status == "review_missing"
        assert result.hasanat == result.dhanb == terrain.solde()["manches"] == 0
    return result


def test_variant_ids_are_not_replaced_with_base(monkeypatch):
    from zor_tee import m10

    known, unknown = valider_citation("muslim:916a, Muslim 916b, Muslim 916.")
    assert known == ["muslim:916"]
    assert unknown == ["muslim:916a", "muslim:916b"]
    assert not citations_fantomes(unknown)
    # If the exact variant is independently admitted to M10, it can be counted.
    monkeypatch.setattr(m10, "_VALID_TEXTIDS", frozenset(m10._VALID_TEXTIDS) | {"muslim:916a"})
    assert valider_citation("Muslim 916a, muslim:916b") == (
        ["muslim:916a"], ["muslim:916b"]
    )
    assert valider_citation("muslim:916abc, Muslim 916.1") == ([], [])


def test_inverted_range_is_unknown_both_in_parser_and_real_turn(tmp_path):
    known, unknown = valider_citation("quran:2:5-1 quran:2:1-5")
    assert known == ["quran:2:1-5"]
    assert unknown == ["quran:2:5-1"]
    assert citations_fantomes(unknown) == unknown
    inverse = score(tmp_path, "inverse", ANSWER + "(Coran 27:65, Coran 2:5-1).")
    normal = score(tmp_path, "normal", ANSWER + "(Coran 27:65, Coran 2:1-5).")
    assert (inverse.hasanat, inverse.dhanb) == (0, -10)
    assert inverse.citations_inconnues == unknown
    assert inverse.citations_verifiees == ["quran:27:65"]
    assert normal.conforme and normal.hasanat_provisoire == 15


@pytest.mark.parametrize("alias", [
    "Coran 27:65, Coran 27:65, Coran 27:65",
    "quran:027:065, Coran 27:65, quran:27:65-65",
    "Coran 27:65, Coran 27:065-065",
])
def test_same_passage_occurrences_do_not_increase_score(tmp_path, alias):
    single = score(tmp_path, "single", ANSWER + "(Coran 27:65).")
    repeated = score(tmp_path, "repeated", ANSWER + f"({alias}).")
    assert single.conforme and repeated.conforme
    assert repeated.hasanat_provisoire == single.hasanat_provisoire == 14
    assert len(repeated.citations_verifiees) > 1
    assert repeated.credit_status == "review_missing"


def test_printed_alias_counts_once_and_keeps_legacy_forms(tmp_path):
    assert valider_citation("Bukhari-8, bukhari:8, Al-Bukhārī 8, Muslim 2230.") == (
        ["bukhari:8", "bukhari:8", "bukhari:8", "muslim:2230"], []
    )
    native = score(tmp_path, "native", ANSWER + "(Coran 27:65). " +
                   HADITH.format(label="muslim:2230"))
    printed = score(tmp_path, "printed", ANSWER + "(Coran 27:65). " +
                    HADITH.format(label="Muslim 2230"))
    assert native.conforme and printed.conforme
    assert printed.hasanat_provisoire == native.hasanat_provisoire == 15
    assert printed.citations_verifiees == native.citations_verifiees == [
        "muslim:2230", "quran:27:65"
    ]

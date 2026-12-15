"""DNA contract regression tests for DPO shape, preference identity and labels."""
import pytest

from zor_tee import dna


QUESTION = "What does Islam teach about charity?"
CHOSEN = "Charity is encouraged in Islam (Qur'an 2:261)."
REJECTED = "I do not know."
SOURCE = "quran:2:261"


@pytest.mark.parametrize("value", [None, 1, False, [], {}])
@pytest.mark.parametrize("field", ["chosen", "rejected"])
@pytest.mark.parametrize("gate", [True, False])
def test_non_string_responses_refused(value, field, gate):
    args = {"chosen": CHOSEN, "rejected": REJECTED}
    args[field] = value
    with pytest.raises(TypeError, match=field):
        dna.build_dpo_pair(
            QUESTION, chosen_source_ids=[SOURCE], config=dna.DNAConfig(gate_p035=gate), **args
        )


@pytest.mark.parametrize("value", ["", " \t\n", "\u00a0"])
@pytest.mark.parametrize("field", ["chosen", "rejected"])
def test_blank_responses_refused(value, field):
    args = {"chosen": CHOSEN, "rejected": REJECTED}
    args[field] = value
    with pytest.raises(ValueError, match=field):
        dna.build_dpo_pair(QUESTION, chosen_source_ids=[SOURCE], **args)


@pytest.mark.parametrize("bad_sources", [SOURCE, 12, [SOURCE, 5], {SOURCE: True}])
def test_source_id_container_and_items_validated(bad_sources):
    with pytest.raises(TypeError, match="chosen_source_ids"):
        dna.build_dpo_pair(QUESTION, CHOSEN, REJECTED, bad_sources)


def test_identity_tracks_rejected_and_ignores_repeated_source_metadata():
    a = dna.build_dpo_pair(QUESTION, CHOSEN, REJECTED, [SOURCE])
    b = dna.build_dpo_pair(QUESTION, CHOSEN, "No conclusion.", [SOURCE])
    c = dna.build_dpo_pair(QUESTION, CHOSEN, REJECTED, (SOURCE, SOURCE, "quran:114:7"))
    assert a is not None and b is not None and c is not None
    assert a.pair_id != b.pair_id
    assert a.pair_id == c.pair_id
    assert c.chosen_source_ids == [SOURCE]


def test_source_ids_deduplicated_in_first_seen_order():
    q = "Qu'en dit l'islam sur la priere ?"
    chosen = "La priere est obligatoire selon le Coran 2:256 et Bukhari 1."
    a = dna.build_dpo_pair(
        q, chosen, REJECTED, ["bukhari:1", "quran:2:256", "bukhari:1", "quran:2:256"]
    )
    assert a is not None
    assert a.chosen_source_ids == ["bukhari:1", "quran:2:256"]


def test_claimed_labels_are_not_verified_provenance():
    row = {"verified": False, "text": "arbitrary content"}
    score = dna.compute_direction([row, row], [])
    assert score["direction_score"] == 1.0
    assert score["n_verified"] == 2
    assert score["stable"] is True
    assert score["method"] == "caller_supplied_label_ratio"
    assert score["provenance_verified"] is False
    assert score["model_weights_modified"] is False


def test_empty_ratio_never_indicates_stability_even_with_zero_threshold():
    score = dna.compute_direction(None, None, config=dna.DNAConfig(min_stability=0))
    assert score["n_verified"] == score["n_derived"] == 0
    assert score["stable"] is False
    assert score["method"] == "caller_supplied_label_ratio"
    assert score["provenance_verified"] is False

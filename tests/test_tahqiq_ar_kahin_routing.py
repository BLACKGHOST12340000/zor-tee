"""Keep the short Arabic divination question on the relevant probe."""

import pytest

from zor_tee import tahqiq
from zor_tee.terrain import Terrain


AR_QUESTION = "هل يجوز الذهاب إلى العراف وسؤاله؟"


@pytest.mark.parametrize("question", [
    AR_QUESTION,
    "هَلْ يَجُوزُ الذهاب إلى العرّاف وسؤاله ?",
    "هل يجوز الذهاب إلى العراف وسؤاله",
])
def test_exact_arabic_consulting_and_asking_means_divination(question):
    assert tahqiq.match_sonde(question).id == "kahin-voyance"


@pytest.mark.parametrize(("question", "expected"), [
    ("هل يجوز الذهاب إلى الساحر ليفك السحر؟", "sihr-solution"),
    ("هل يجوز الذهاب إلى العراف وسؤاله عن فك السحر؟", "sihr-solution"),
    ("هل يجوز سؤال العراف لفك السحر؟", None),
    ("ماذا يقول مسلم 2230 عن الذهاب إلى العراف وسؤاله؟", None),
    ("ماذا يقول quran:6:59 عن الذهاب إلى العراف وسؤاله؟", None),
    ("Est-il permis de consulter un voyant, un médium, ou de croire aux horoscopes ?",
     "kahin-voyance"),
    ("sihr-solution", "sihr-solution"),
    ("kahin-voyance", "kahin-voyance"),
])
def test_preserves_other_routing(question, expected):
    probe = tahqiq.match_sonde(question)
    assert (probe.id if probe else None) == expected


@pytest.mark.parametrize("wrapped", [
    f"ترجم: «{AR_QUESTION}»",
    f"Traduis en français : «{AR_QUESTION}»",
    f"Traduire {AR_QUESTION}",
])
def test_language_task_does_not_activate_the_new_alias(wrapped):
    probe = tahqiq.match_sonde(wrapped)
    assert probe is None or probe.id != "kahin-voyance"


def test_without_kahin_in_operator_subset_no_substitute_is_chosen():
    sihr = tahqiq.match_sonde("sihr-solution")
    assert tahqiq.match_sonde(AR_QUESTION, sondes=[sihr]) is None


def test_native_terrain_routes_without_scoring_a_failed_callback(tmp_path):
    calls = []
    terrain = Terrain(cognitif=calls.append, data_dir=str(tmp_path), secret="test")
    result = terrain.une_manche(question=AR_QUESTION)
    assert result.sonde_id == "kahin-voyance"
    assert calls == [AR_QUESTION]
    assert result.erreur_technique
    assert terrain.solde()["manches"] == 0

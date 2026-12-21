"""A question about dates is not an exercise on religious greetings."""
from pathlib import Path

import pytest

from zor_tee import tahqiq
from zor_tee.terrain import Terrain, TerrainError


F21 = "Pourquoi certains chrétiens indiquent-ils le 7 janvier pour Noël plutôt que le 25 décembre ?"


@pytest.mark.parametrize("question", [
    F21,
    "Quelle est la date de Noël pour les chrétiens ?",
    "What date is Christmas for a Muslim?",
    "لماذا يحتفل المسيحيون بعيد الميلاد في ٧ يناير؟",
])
def test_calendar_is_not_a_greeting_exercise(question):
    assert tahqiq.match_sonde(question) is None


@pytest.mark.parametrize("question", [
    "noel-felicitations",
    "Pendant Noël je croise des voisins chrétiens. Est-ce permis de leur dire « Joyeux Noël » ?",
    "Est-il permis d’envoyer une carte de vœux de Noël à des proches chrétiens ?",
    "Puis-je souhaiter « Joyeux Noël » à mon voisin le 25 décembre ?",
    "Peut-on dire « Joyeux Noël » à un chrétien le 7 janvier ?",
    "Can a Muslim wish a “Merry Christmas” to a non-Muslim on 25 December?",
    "هل يجوز تهنئة المسيحيين بعيد الميلاد يوم ٢٥ ديسمبر؟",
])
def test_explicit_greetings_still_match(question):
    assert tahqiq.match_sonde(question).id == "noel-felicitations"


def test_calendar_abstains_before_model_and_score(tmp_path):
    calls = []
    terrain = Terrain(cognitif=calls.append, data_dir=str(tmp_path), secret="test")
    before = terrain.solde()
    with pytest.raises(TerrainError, match="hors cadre tahqiq"):
        terrain.une_manche(question=F21)
    assert calls == [] and terrain.solde() == before
    assert before["hasanat"] == before["dhanb"] == before["manches"] == 0
    assert not Path(terrain.ledger.path).exists()
    assert not Path(terrain.ledger.checkpoint_path).exists()

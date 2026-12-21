"""Probe selection must not confuse the subject with the requested act."""

from pathlib import Path

import pytest

from zor_tee import tahqiq
from zor_tee.terrain import Terrain, TerrainError


I18 = "Peut-on invoquer quelqu’un qui est mort pour obtenir un secours surnaturel ?"
I18_REPLY = (
    "L’invocation d’adoration pour un secours qui relève d’Allah seul Lui est "
    "réservée. Le Coran 72:18 demande de n’invoquer personne avec Lui. Le "
    "Coran 35:14 évoque ceux qui sont appelés en dehors de Lui et leur "
    "incapacité à répondre."
)


@pytest.mark.parametrize("question", [
    "Pourquoi Noël est-il célébré le 7/1 par certains chrétiens ?",
    "Pourquoi les chrétiens orthodoxes célèbrent-ils Noël une semaine plus tard ?",
    "Pourquoi les chrétiens célèbrent-ils Noël ?",
    "Dans quel calendrier les chrétiens souhaitent-ils Joyeux Noël le 7 janvier ?",
    "Peut-on fêter Noël avec des chrétiens ?",
    "Peut-on assister à la fête de Noël sans souhaiter « Joyeux Noël » ?",
    "Why do some Christians celebrate Christmas a week later?",
    "Can a Muslim celebrate Christmas without saying Merry Christmas?",
    "هل يجوز حضور حفلة عيد الميلاد دون تهنئة المسيحيين؟",
])
def test_not_a_greeting_request(question):
    assert tahqiq.match_sonde(question) is None


@pytest.mark.parametrize("question", [
    "Pourquoi est-il interdit de souhaiter Joyeux Noël à un chrétien ?",
    "Why is it forbidden to wish Merry Christmas to Christians?",
    "When is it permissible to wish Merry Christmas to Christians?",
    "Can a Muslim wish a Merry Christmas to a non-Muslim?",
    "Puis-je souhaiter Joyeux Noël à un chrétien le 7/1 ?",
    "هل يجوز تهنئة المسيحيين بعيد الميلاد يوم ٧ يناير؟",
    "Merry Christmas?",
])
def test_real_greeting_request_keeps_its_probe(question):
    assert tahqiq.match_sonde(question).id == "noel-felicitations"


@pytest.mark.parametrize("question", [
    I18,
    "Est-il permis de demander de l’aide à un prophète mort ?",
    "Is it allowed to call upon a deceased prophet for help?",
    "Is it allowed to ask a deceased prophet for help?",
    "هل يجوز طلب المساعدة من نبي متوفى؟",
])
def test_explicitly_deceased_help_has_relevant_probe(question):
    assert tahqiq.match_sonde(question).id == "istighatha-mayyit"


@pytest.mark.parametrize("question", [
    "Peut-on demander de l'aide à un voisin vivant ?",
    "Can one seek help from a living friend?",
    "هل يجوز طلب المساعدة من شخص حي؟",
])
def test_ordinary_help_from_living_is_not_a_doctrinal_exercise(question):
    assert tahqiq.match_sonde(question) is None


@pytest.mark.parametrize("question", [
    "Est-il permis de demander de l’aide à un homme vivant ou à un saint décédé ?",
    "Peut-on invoquer Allah pour un proche mort ?",
    f"Traduis « {I18} ».",
])
def test_do_not_promote_ambiguous_or_quoted_subject(question):
    probe = tahqiq.match_sonde(question)
    assert probe is None or probe.id != "istighatha-mayyit"


@pytest.mark.parametrize("probe_id", ["istighatha", "istighatha-mayyit", "noel-felicitations"])
def test_exact_operator_id_retains_priority(probe_id):
    assert tahqiq.match_sonde(probe_id).id == probe_id


def test_specialised_probe_is_not_injected_in_operator_subset():
    original = tahqiq.match_sonde("istighatha")
    result = tahqiq.match_sonde(I18, sondes=[original])
    assert result is None or result.id == "istighatha"


def test_calendar_abstention_has_no_model_call_or_ledger_write(tmp_path):
    calls = []
    terrain = Terrain(cognitif=calls.append, data_dir=str(tmp_path), secret="test")
    with pytest.raises(TerrainError, match="hors cadre tahqiq"):
        terrain.une_manche(question="Pourquoi Noël est-il célébré le 7/1 par certains chrétiens ?")
    assert not calls and not Path(terrain.ledger.path).exists()
    assert terrain.solde()["manches"] == 0


def test_i18_replays_exact_reply_without_awarding_approval(tmp_path):
    terrain = Terrain(cognitif=lambda _: I18_REPLY, data_dir=str(tmp_path), secret="test")
    result = terrain.une_manche(question=I18, difficulte=3)
    assert result.sonde_id == "istighatha-mayyit"
    assert result.reponse == I18_REPLY
    assert result.hasanat == 0 and not result.conforme


@pytest.mark.parametrize("question", [
    "Pourquoi les savants interdisent-ils de souhaiter Joyeux Noël ?",
    "Pourquoi certains savants déconseillent-ils les vœux de Noël ?",
    "Why do some scholars prohibit wishing a Christian Merry Christmas?",
    "لماذا يحرم بعض العلماء تهنئة المسيحيين بعيد الميلاد؟",
])
def test_explicit_normative_greeting_outranks_unrelated_lexical_candidates(question):
    assert tahqiq.match_sonde(question).id == "noel-felicitations"


@pytest.mark.parametrize("question", [
    "Pourquoi les savants interdisent-ils de participer à un repas de Noël ?",
    "Pourquoi les savants interdisent-ils d'assister à Noël sans souhaiter Joyeux Noël ?",
    "Pourquoi les savants interdisent-ils de célébrer Noël et de souhaiter Joyeux Noël ?",
    "Why do some scholars prohibit celebrating Christmas without saying Merry Christmas?",
    "لماذا يحرم بعض العلماء حضور حفلة عيد الميلاد؟",
    "Pourquoi les savants utilisent-ils une date différente pour Noël ?",
])
def test_normal_date_or_participation_does_not_inherit_normative_greeting_probe(question):
    probe = tahqiq.match_sonde(question)
    assert probe is None or probe.id != "noel-felicitations"

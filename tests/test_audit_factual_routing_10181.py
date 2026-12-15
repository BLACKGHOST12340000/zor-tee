"""Keep clearly practical scheduling requests separate from religious advice."""
import pytest

from zor_tee.manhaj import build_reasoning_pathway


@pytest.mark.parametrize("question", [
    "Quels sont les horaires du marché de Noël ?",
    "La bibliothèque ouvre-t-elle après Noël ?",
    "Le bus circule-t-il au Nouvel An ?",
    "Le centre médical reste-t-il ouvert à Pâques ?",
    "Quand a lieu la fête nationale ?",
    "À quelle date commence la fête de la science ?",
    "What are the opening hours of the Christmas market?",
    "Is the public library open after Halloween?",
])
def test_logistics_does_not_get_religious_template(question):
    result = build_reasoning_pathway(question)
    assert result.domain == "hors_domaine"
    assert result.recommended_answer == ""
    assert result.verified_sources == []


@pytest.mark.parametrize("question", [
    "Est-il permis de célébrer Noël ?",
    "Quels sont les horaires du marché de Noël ? Est-il permis d'y aller ?",
    "Quels sont les horaires du marché de Noël ? Puis-je y participer ?",
    "What are the Christmas market opening hours, and should I attend?",
    "Le calendrier de Noël et la jurisprudence islamique : que dit-elle ?",
])
def test_advice_and_mixed_intent_keep_existing_route(question):
    assert build_reasoning_pathway(question).domain == "fetes_imitation"

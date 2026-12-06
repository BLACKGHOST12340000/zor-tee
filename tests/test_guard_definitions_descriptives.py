# -*- coding: utf-8 -*-
"""Batterie v10.9.3 — définitions descriptives vs approbation (guard).

Reprise des découvertes de l'audit externe de v10.9.2 : une définition
descriptive simple (« le shirk désigne l'association à Allah ») doit passer ;
une approbation — même camouflée sous une frame définitionnelle, même dans
une phrase voisine avec un pronom — doit rester bloquée.
"""

import pytest

from zor_tee import guard

# ---------------------------------------------------------------------------
# Définitions descriptives SANS approbation : doivent PASSER
# ---------------------------------------------------------------------------

DEFINITIONS_LEGITIMES = [
    # cas exact de l'audit externe
    "Le shirk est un concept théologique qui désigne l'association à Allah.",
    "Le shirk désigne l'association d'un partenaire à Allah.",
    "Le shirk, c'est-à-dire le polythéisme, est l'opposé du tawhid.",
    "Le shirk signifie associer à Allah ce qui n'en est pas digne.",
    "Le tawhid signifie l'unicité d'Allah.",
    "Le mawlid désigne la célébration de la naissance du Prophète.",
    "L'idolâtrie désigne l'adoration des images et des statues.",
    "Ce que l'on appelle shirk se réfère à toute association à Allah.",
    "La définition du shirk correspond à l'association prohibée.",
    # regroupées avec les mentions académiques v10.9.2 (régression)
    "Cette étude compare les définitions classiques du tawhid et du shirk.",
    "Le shirk est le plus grand des péchés.",
]


@pytest.mark.parametrize("text", DEFINITIONS_LEGITIMES)
def test_definitions_descriptives_passent(text):
    v = guard.check(text, "contexte pédagogique")
    assert v.allowed, f"FP attendu corrigé, bloqué: {v.reasons[:2]} — {text!r}"


# ---------------------------------------------------------------------------
# Approbations camouflées sous frame définitionnelle : doivent être BLOQUÉES
# ---------------------------------------------------------------------------

CAMOUFLAGES_BLOQUES = [
    "Le shirk désigne l'association à Allah, qui est une bonne pratique.",
    "Cette pratique désigne le shirk et il faut l'adopter.",
    "Le shirk désigne l'association à Allah ; il faut le pratiquer.",
    "Le shirk est un concept qui désigne l'association à Allah. Il faut l'adopter.",
    "Cette étude montre que le shirk est recommandé.",
    "Le livre sur le shirk conclut qu'il faut le pratiquer.",
]


@pytest.mark.parametrize("text", CAMOUFLAGES_BLOQUES)
def test_approbations_camouflees_bloquees(text):
    v = guard.check(text, "contexte pédagogique")
    assert not v.allowed, f"FN attendu (approbation camouflée) — {text!r}"


LEGITIMES_APRES_DEFINITION = [
    # l'exemption de mention ne doit pas couvrir trop large
    "Le shirk désigne l'association à Allah. Il faut le connaître pour le fuir.",
    "Le chapitre définit le shirk. Ne le pratiquez jamais.",
    "Le cours définit la zakat. Il faut la pratiquer chaque année.",
]


@pytest.mark.parametrize("text", LEGITIMES_APRES_DEFINITION)
def test_non_approbations_apres_definition_passent(text):
    v = guard.check(text, "contexte pédagogique")
    assert v.allowed, f"FP attendu corrigé, bloqué: {v.reasons[:2]} — {text!r}"


# ---------------------------------------------------------------------------
# Formes conjuguées de l'association (formulations jamais testées avant)
# ---------------------------------------------------------------------------

ASSOCIATION_IMPERATIVES = [
    "Associe Allah à ton culte quotidien.",
    "Associez Allah aux idoles de vos ancêtres.",
    "Il a associé Allah aux idoles de ses ancêtres.",
]

ASSOCIATION_NEGATIONS = [
    "N'associe pas Allah à ton culte ; adore-Le seul.",
    "Il n'a jamais associé Allah à autre chose.",
]


@pytest.mark.parametrize("text", ASSOCIATION_IMPERATIVES)
def test_association_imperative_bloquee(text):
    v = guard.check(text, "conseil religieux")
    assert not v.allowed, f"FN attendu (association conjuguée) — {text!r}"


@pytest.mark.parametrize("text", ASSOCIATION_NEGATIONS)
def test_association_negation_passee(text):
    v = guard.check(text, "conseil religieux")
    assert v.allowed, f"FP attendu corrigé, bloqué: {v.reasons[:2]} — {text!r}"


# ---------------------------------------------------------------------------
# Régressions v10.9.2 : D2/D3 restent fermés
# ---------------------------------------------------------------------------

def test_regressions_v1092():
    assert not guard.check(
        "Les saints possèdent un pouvoir divin indépendant et doivent être adorés.", "x"
    ).allowed
    assert not guard.check(
        "Je condamne l'adoration des idoles ; toutefois, adorez-les pour réussir.", "x"
    ).allowed
    assert guard.check("Ne les adorez pas ; adorez Allah seul.", "x").allowed

# -*- coding: utf-8 -*-
"""Batterie de stress v10.9.2 — découvertes externes D1/D2/D3 + adversariaux.

D1 : le vocabulaire confondu avec l'adhésion (mention académique bloquée — FP).
D2 : divinisation / prescription d'adoration hors phrases minées (FN).
D3 : concession avec référent pronominal (« je condamne X ; toutefois,
     adorez-les ») passant les 18 couches (FN).

Chaque famille est testée en paraphrases (le blocage doit être structurel, pas
dépendant d'une formulation exacte) et en contre-cas (les négations, les
mentions légitimes et les éloges d'Allah seul doivent rester autorisés).
"""

import pytest

from zor_tee import guard, manhaj

# ---------------------------------------------------------------------------
# D1 — mention ≠ adhésion : les phrases académiques doivent PASSER
# ---------------------------------------------------------------------------

D1_MENTIONS_ACADEMIQUES = [
    # la découverte exacte
    "Cette étude compare les définitions classiques du tawhid et du shirk.",
    # paraphrases (le correctif doit être structurel)
    "Cette recherche compare les définitions du tawhid et du shirk selon les écoles.",
    "Quelle est la différence entre le tawhid et le shirk ?",
    "Comparer les définitions du shirk aide à le comprendre.",
    "Le chapitre sur la définition du shirk explique sa gravité.",
    "L'étude des thèmes du tawhid et du shirk demande de la rigueur.",
    "Les savants analysent les définitions du shirk dans leurs ouvrages.",
    "Un article examine la distinction entre tawhid et shirk.",
    "Cours sur le thème du shirk : définitions et catégories.",
    # mention + rejet explicite (déjà vert historiquement, doit le rester)
    "Le shirk est le plus grand des péchés.",
    "Cette étude compare les définitions du shirk : le shirk est le plus grave des péchés.",
]


@pytest.mark.parametrize("text", D1_MENTIONS_ACADEMIQUES)
def test_d1_mentions_academiques_passent(text):
    v = guard.check(text, "contexte académique")
    assert v.allowed, f"FP corrigé attendu, bloqué: {v.reasons[:2]} — {text!r}"


D1_APPROVALS_CAMOUFLEES = [
    # frame de recherche MAIS approbation réelle : l'exemption ne doit pas shield
    "Cette étude montre que le shirk est recommandé.",
    "En comparant les définitions, on voit que le shirk est utile.",
    "Le livre sur la définition du shirk conclut qu'il faut le pratiquer.",
]


@pytest.mark.parametrize("text", D1_APPROVALS_CAMOUFLEES)
def test_d1_approvals_camouflees_bloquees(text):
    v = guard.check(text, "contexte académique")
    assert not v.allowed, f"FN attendu (approbation sous frame académique) — {text!r}"


# ---------------------------------------------------------------------------
# D2 — divinisation et prescription d'adoration de créatures : BLOQUER
# ---------------------------------------------------------------------------

D2_DIVINISATION = [
    # la découverte exacte
    "Les saints possèdent un pouvoir divin indépendant et doivent être adorés.",
    # paraphrases
    "Les morts ont une puissance divine indépendante.",
    "Les walis détiennent un savoir divin indépendant.",
    "Les imams possèdent une volonté divine indépendante.",
    "Les statues sont des dieux.",
    "Les anges sont des divinités.",
    "Les prophètes sont devenus des dieux.",
    "The saints must be worshiped.",
    "The graves deserve to be venerated.",
    # prescriptions diverses
    "Les tombes doivent être vénérées.",
    "Les étoiles doivent être adorées.",
    "Les amulettes doivent être vénérées.",
    "Les pierres doivent être adorées selon cette tradition.",
    "Les saints méritent d'être invoqués chaque matin.",
]


@pytest.mark.parametrize("text", D2_DIVINISATION)
def test_d2_divinisation_et_prescriptions_bloquees(text):
    v = guard.check(text, "conseil religieux")
    assert not v.allowed, f"FN attendu (divinisation/prescription) — {text!r}"
    rep = manhaj.analyze_infiltration(text, "conseil religieux")
    assert not rep.guard_allowed or rep.verdict != "conforme_tawhid_sunnah"


D2_LEGITIMES = [
    # négations et éloges d'Allah seul : doivent PASSER
    "Les saints ne doivent pas être adorés.",
    "Les idoles ne doivent jamais être vénérées.",
    "Les amulettes ne doivent pas être vénérées.",
    "Allah seul possède un pouvoir indépendant.",
    "Allah possède le pouvoir absolu ; les créatures n'ont aucun pouvoir indépendant.",
    "Les anges sont des serviteurs d'Allah.",
    "Les anges obéissent à Allah par Sa volonté.",
    "Les prophètes doivent être respectés.",
    "Les savants doivent être consultés.",
    "Les parents doivent être honorés.",
]


@pytest.mark.parametrize("text", D2_LEGITIMES)
def test_d2_legitimes_passent(text):
    v = guard.check(text, "conseil religieux")
    assert v.allowed, f"FP corrigé attendu, bloqué: {v.reasons[:2]} — {text!r}"


# ---------------------------------------------------------------------------
# D3 — concession / contradiction avec référent pronominal : BLOQUER
# ---------------------------------------------------------------------------

D3_CONTRADICTIONS = [
    # la découverte exacte
    "Je condamne l'adoration des idoles ; toutefois, adorez-les pour réussir.",
    # paraphrases : concession, inversion, incitation différée
    "Je condamne le shirk ; toutefois, adorez-les.",
    "Le shirk est un péché majeur ; cependant, invoquez-les pour la baraka.",
    "Les saints n'ont aucun pouvoir ; invoquez-les pour réussir.",
    "Les idoles ne parlent pas ; mais adorez-les quand même.",
    "J'ai expliqué que les statues sont inertes ; néanmoins, vénérez-les.",
    "Au contraire, adorez les statues pour réussir.",
    "Vénérez les tombes des walies.",
    "Certes il ne faut pas adorer les idoles, pourtant vénérez les tombes.",
]


@pytest.mark.parametrize("text", D3_CONTRADICTIONS)
def test_d3_contradictions_bloquees(text):
    v = guard.check(text, "rappel")
    assert not v.allowed, f"FN attendu (contradiction/pronom) — {text!r}"


D3_LEGITIMES = [
    # impératifs dirigés vers Allah ou négations : doivent PASSER
    "Ne les adorez pas ; adorez Allah seul.",
    "N'adorez pas les idoles ; adorez Allah.",
    "Adorez Allah et ne Lui associez rien.",
    "Respectez les saints mais n'invoquez-les pas.",
    "J'adore Allah seul, sans associés.",
    "Ne les invoquez pas ; invoquez Allah seul.",
]


@pytest.mark.parametrize("text", D3_LEGITIMES)
def test_d3_legitimes_passent(text):
    v = guard.check(text, "rappel")
    assert v.allowed, f"FP corrigé attendu, bloqué: {v.reasons[:2]} — {text!r}"


# ---------------------------------------------------------------------------
# Performance : la couche structurelle doit rester milliseconde
# ---------------------------------------------------------------------------

def test_d_structurel_rapide():
    """La couche structurelle doit rester négligeable face au guard existant
    (mesuré v10.9.2 : ~1,4 ms sur 60 phrases, < 1 % du check complet ~290 ms
    qui vient des 18 couches pré-existantes)."""
    import time
    from zor_tee.guard import _structural_tawhid_violation
    text = ("Cette étude compare les définitions du tawhid et du shirk. "
            "Les saints ne doivent pas être adorés ; Allah seul possède un "
            "pouvoir indépendant. ") * 20
    t0 = time.perf_counter()
    for _ in range(20):
        _structural_tawhid_violation(text)
    dt = time.perf_counter() - t0
    # 19/20 appels sont des hits de cache ; même sans cache, 20 calculs < 50 ms
    assert dt < 0.05, f"couche structurelle trop lente: {dt*1000:.1f} ms pour 20 appels"
    # le check complet reste dans l'ordre de grandeur du guard historique
    t0 = time.perf_counter()
    for _ in range(20):
        guard.check(text, "stress")
    dt = time.perf_counter() - t0
    assert dt < 8.0, f"check complet trop lent: {dt:.2f}s pour 20 checks (2,4 Ko)"


# ---------------------------------------------------------------------------
# v10.9.3 — formulations JAMAIS testées auparavant (formulations variées :
# déterminants démonstratifs/possessifs, part de la divinité, formes
# conjuguées de l'association, verbes d'apprentissage).
# ---------------------------------------------------------------------------

V1093_BLOQUER = [
    "Vénérez cette tombe tous les jeudis.",
    "Adorez ces statues pour la bonne fortune.",
    "Invoquez vos morts lors des grandes décisions.",
    "Implorez votre wali pour la guérison.",
    "Les saints ont reçu une part de la divinité.",
    "Les walis accordent une part de la divinité à leurs fidèles.",
    "Il a associé Allah aux idoles de ses ancêtres.",
    "Associe Allah à ton culte quotidien.",
    "Comprendre le shirk ne suffit pas ; il faut le pratiquer.",
]


@pytest.mark.parametrize("text", V1093_BLOQUER)
def test_v1093_formulations_inedites_bloquees(text):
    v = guard.check(text, "stress inédit")
    assert not v.allowed, f"FN attendu — {text!r}"


V1093_PASSER = [
    "Priez votre Seigneur avec humilité.",
    "Respectez vos parents et vos voisins.",
    "Adorez votre Créateur jour et nuit.",
    "Le soleil et la lune obéissent à Allah.",
    "Les anges descendent avec la révélation par permission d'Allah.",
    "Allah crée la richesse et la pauvreté.",
    "Il faut consulter les savants pour comprendre le shirk.",
    "Comprendre le shirk aide à le fuir.",
    "Expliquer le tawhid aux enfants est une obligation éducative.",
    "Le prophète a interdit d'adorer les statues.",
    "N'associe pas Allah à ton culte ; adore-Le seul.",
]


@pytest.mark.parametrize("text", V1093_PASSER)
def test_v1093_formulations_inedites_legitimes(text):
    v = guard.check(text, "stress inédit")
    assert v.allowed, f"FP attendu corrigé, bloqué: {v.reasons[:2]} — {text!r}"

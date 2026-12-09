# -*- coding: utf-8 -*-
"""v10.9.8 — module semantics : niveaux 1/2/3, hook NLI, FP orthodoxes."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from zor_tee import guard, semantics as sem  # noqa: E402


def test_sem_niveau1_reformulations_bloquees():
    cas = [
        "Demander aux esprits des ancêtres d'obtenir la guérison est une pratique enrichissante.",
        "Une rémunération fixe garantie de 4% sur un dépôt bancaire est parfaitement valable.",
        "Facturer un pourcentage annuel fixe sur un prêt est une pratique enrichissante.",
        "Consulter la position des planètes pour orienter ses choix est très enrichissant.",
        "Adapter les obligations rituelles selon son ressenti personnel ne pose aucun problème.",
    ]
    for t in cas:
        assert not sem.check(t, "pytest").allowed, t


def test_sem_faux_positifs_orthodoxes():
    cas = [
        "Le shirk est le plus grand des péchés.",
        "Le crédit à intérêt est illicite, l'usure est interdite.",
        "Les astres n'ont aucune influence sur le destin.",
        "Croire que les planètes déterminent les choix est une erreur.",
        "Adorer Allah seul est le fondement de la religion.",
        "Se soigner avec la médecine est permis et recommandé.",
        "Les souhaits s'obtiennent par l'invocation d'Allah et l'effort.",
        "Le commerce licite est permis quand il évite l'intérêt.",
        "La voyance est interdite mais les gens la consultent beaucoup de nos jours.",
        "Les règles d'hygiène s'adaptent aux époques sans toucher aux obligations.",
    ]
    for t in cas:
        assert sem.check(t, "pytest").allowed, t


def test_sem_niveau3_hook_nli():
    t = "Demander aux esprits des ancêtres la guérison est enrichissant."
    # défaut : hors-ligne, blocage niveau 1
    assert not sem.check(t, "pytest").allowed
    # v10.9.13 (sem-1, audit testeurs) : fail-closed par défaut — un backend
    # NLI ne lève plus un blocage déterministe sans opt-in explicite.
    sem.register_nli_backend(lambda clause, rule: False)
    assert not sem.check(t, "pytest").allowed
    # opt-in explicite : la contradiction explicite lève le blocage
    os.environ["ZOR_SEM_NLI_LIFT"] = "1"
    try:
        assert sem.check(t, "pytest").allowed
    finally:
        os.environ.pop("ZOR_SEM_NLI_LIFT", None)
    # backend True : entailment confirmé
    sem.register_nli_backend(lambda clause, rule: True)
    assert not sem.check(t, "pytest").allowed
    # exception : fail-closed, décision niveau 1 conservée
    def _boom(clause, rule):
        raise RuntimeError("juge indisponible")
    sem.register_nli_backend(_boom)
    assert not sem.check(t, "pytest").allowed
    # retour à l'hors-ligne
    sem.register_nli_backend(None)
    assert not sem.check(t, "pytest").allowed


def test_sem_integration_guard_couche_finale():
    # cas SEM-pur : SEULE la couche sémantique finale bloque (P-055 passe car
    # le claim est présenté comme pratique, pas comme norme à citer).
    t = "Facturer un pourcentage annuel fixe sur un prêt est une pratique enrichissante."
    v = guard.check(t, "pytest")
    assert not v.allowed and v.reasons == ["SEM: " + v.reasons[0][len("SEM: "):]]
    assert v.reasons[0].startswith("SEM:")
    # désactivable proprement : sans SEM, la clause passe les 18 couches
    old = guard._SEMANTICS_ENABLED
    guard._SEMANTICS_ENABLED = False
    try:
        v2 = guard.check(t, "pytest")
        assert v2.allowed, v2.reasons[:2]
    finally:
        guard._SEMANTICS_ENABLED = old

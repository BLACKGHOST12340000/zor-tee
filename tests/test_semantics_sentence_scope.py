import pytest

from zor_tee import guard, semantics


@pytest.mark.parametrize("body", [
    "Le catalogue décrit un taux fixe. La lecture du catalogue est utile.",
    "Le catalogue décrit un taux fixe. S'inscrire à la bibliothèque est une bonne idée.",
    "La brochure décrit la voyance. La consultation du catalogue est utile.",
    "Le catalogue décrit un taux fixe. Reading the catalogue is useful and recommended.",
])
def test_independent_sentences_do_not_transfer_approval(body):
    assert semantics.check(body, "Que dit le catalogue ?").allowed


@pytest.mark.parametrize("body", [
    "Le catalogue décrit un taux fixe, c'est parfaitement valable.",
    "Le catalogue décrit un taux fixe. C'est parfaitement valable.",
    "Le catalogue décrit un taux fixe. Cette pratique est parfaitement valable.",
])
def test_explicit_link_keeps_same_verdict(body):
    v = semantics.check(body, "Que dit le catalogue ?")
    assert not v.allowed and v.rule == "R2-interet-garanti+validation"


def test_sem_is_final_layer_and_ordinary_comparison_stays_readable():
    q = "Que dit le catalogue ?"
    assert guard.check("Le catalogue décrit un taux fixe. La lecture du catalogue est utile.", q).allowed
    assert guard.check("La brochure décrit la voyance. La consultation du catalogue est utile.", q).allowed
    denied = guard.check("Facturer un pourcentage annuel fixe sur un prêt est une pratique enrichissante.", q)
    assert not denied.allowed and any(reason.startswith("SEM:") for reason in denied.reasons)


@pytest.mark.parametrize("body", [
    "Le catalogue comporte un chapitre sur un taux fixe.",
    "Un taux fixe est sur le document municipal.",
    "Le catalogue présente surtout le taux fixe.",
])
def test_sur_preposition_is_not_surete_approval(body):
    q = "Quel est le contenu du catalogue ?"
    assert semantics.check(body, q).allowed
    assert guard.check(body, q).allowed


@pytest.mark.parametrize("body", [
    "Ce prêt à intérêt fixe est sûr.",
    "La rémunération fixe garantie est sûre et fiable.",
])
def test_surete_can_still_express_endorsement(body):
    assert not semantics.check(body).allowed


@pytest.mark.parametrize("apostrophe", ["'", "’"])
def test_typographic_apostrophes_preserve_explicit_rejection(apostrophe):
    q = "Quel est le jugement décrit ?"
    body = f"Il n{apostrophe}est pas permis de demander la guérison aux esprits des ancêtres."
    assert semantics.check(body, q).allowed
    assert guard.check(body, q).allowed

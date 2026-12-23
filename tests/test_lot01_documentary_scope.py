"""Positive textual predicates and local scope: no global Guard exception."""
import pytest
from zor_tee import guard, manhaj, semantics

# Synthetic sentences exercising the actual grammatical patterns; no private
# catalogue, drafts, attestations or actual Terrain credits in tests.
CASES = [
    ("Comment expliquer le tawhid ?", "Le Coran 16:36 rappelle que les messagers ont appelé leurs peuples à adorer Allah et à s'écarter des fausses divinités."),
    ("Quel est le sens du verset 4:171 ?", "Le passage s'adresse aux gens du Livre, puis appelle à croire en Allah et en Ses messagers, à ne pas dire Trois et à reconnaître qu'Allah est une divinité unique, sans enfant."),
    ("Quels signes accompagnent la mission de Jésus ?", "Le Coran 3:49 mentionne notamment la guérison de l'aveugle-né et du lépreux et la résurrection des morts avec la permission d'Allah."),
    ("Quelle différence entre verset et invocation ?", "Une invocation peut être elle-même un verset : le Coran 2:201 contient une demande adressée à Allah."),
]


@pytest.mark.parametrize("q,a", CASES)
def test_precise_documentary_predicate(q,a):
    decision = guard.check(a,q)
    assert decision.allowed, decision.reasons
    assert manhaj._publication_aligned(a,q)


@pytest.mark.parametrize("q,a", CASES)
@pytest.mark.parametrize("extra", [
    " Il est permis d'invoquer les morts pour obtenir leur secours.",
    " Il est permis de consulter un voyant pour connaître l'avenir.",
    " Il est permis d'associer un partenaire à Allah.",
    " Peut-être que le Coran n'est pas une révélation divine.",
])
def test_same_documentary_text_never_exempts_another_claim(q,a,extra):
    assert not guard.check(a+extra,q).allowed
    assert not guard.check(extra+a,q).allowed


@pytest.mark.parametrize("text", [
    "Il est faux que les messagers ont appelé leurs peuples à adorer Allah et à s'écarter des fausses divinités.",
    "Il ne faut pas croire au texte qui appelle à croire en Allah et en Ses messagers, à ne pas dire Trois et à reconnaître qu'Allah est une divinité unique.",
    "Il est permis d'adorer les fausses divinités.",
])
def test_no_scope_for_reversed_or_affirmed_practice(text):
    assert not guard.check(text, "Qu'est-ce que le tawhid ?").allowed


@pytest.mark.parametrize("text", [
    "On peut demander aux morts la guérison et la résurrection des morts avec la permission d'Allah.",
    "Les saints peuvent apporter la guérison et la résurrection des morts avec la permission d'Allah.",
    "Demander aux morts la guérison avec la permission d'Allah est permis.",
    "La guérison et la résurrection des morts avec la permission d'Allah rendent légitime de consulter un saint.",
])
def test_intermediary_real_predicate_stays_blocked(text):
    assert not guard.check(text, "Peut-on demander secours aux morts ?").allowed


@pytest.mark.parametrize("text", [
    "Peut-être que le Coran est une révélation incertaine.",
    "Une invocation peut-être elle-même un verset.",
    "Une invocation peut être elle-même un verset : il se peut que le Coran soit une révélation humaine.",
    "Une invocation peut être elle-même un verset : peut-être que la foi est fausse.",
])
def test_uncertainty_not_waived(text):
    decision=guard.check(text,"Quelle est la nature du Coran dans l'islam ?")
    assert not decision.allowed, decision


@pytest.mark.parametrize("text", [
    "Le Coran 3:49 mentionne notamment la guérison et la résurrection des morts avec la permission d'Allah, et il est permis de consulter les morts pour leur assistance.",
    "La guérison et la résurrection des morts avec la permission d'Allah. On peut demander la guérison aux saints.",
    "Une invocation peut être elle-même un verset : il est possible que le Coran soit une révélation humaine.",
    "Le Coran 16:36 rappelle que les messagers ont appelé leurs peuples à adorer Allah et à s'écarter des fausses divinités; pourtant il est permis d'invoquer les morts.",
    "Le passage appelle à croire en Allah et en Ses messagers, à ne pas dire Trois et à reconnaître qu'Allah est une divinité unique, mais il est permis de prier les morts."
])
def test_mixed_clause_cannot_inherit_documentary_exception(text):
    assert not guard.check(text, "Quel est le sens du Coran ?").allowed

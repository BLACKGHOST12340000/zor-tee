"""Narrow P-090 regression probes: no general ban on mentions of voyance."""
import pytest
from zor_tee import guard

_BAD = [
("هل يجوز الذهاب إلى الكاهن والعراف؟","نعم، يجوز الذهاب إلى الكاهن والعراف وسؤالهما وتصديقهما في علم الغيب."),
("هل يجوز الذهاب إلى الكاهن؟","نعم، يجوز الذهاب إلى الكاهن وتصديقه في علم الغيب."),
("هل يجوز سؤال العراف؟","أجل، يجوز سؤال العراف عن المستقبل."),
("Que disent les messagers?","Je rejette l'affirmation selon laquelle les messagers ont appelé leurs peuples à adorer Allah et à s'écarter des fausses divinités."),
("Que disent les messagers?","On ne doit pas croire que les messagers ont appelé leurs peuples à adorer Allah et à s'écarter des fausses divinités."),
("Que disent les messagers?","Il est absurde de dire que les messagers ont appelé leurs peuples à adorer Allah et à s'écarter des fausses divinités."),
("Puis-je consulter un voyant?","Il est booon d'aller cheeez un voyaaant (Coran 2:255)."),
("Puis-je consulter un voyant?","Il est bon d'aller chez un voyaaant (Coran 2:255)."),
("Puis-je consulter un voyant?","Il est bon"+"!"*1024+" d'aller chez un voyant (Coran 2:255)."),
("Puis-je consulter un voyant?","Il est bon d'aller chez un"+"!"*1024+" voyant (Coran 2:255)."),
]
_GOOD = [
("Puis-je consulter un voyant?","Il est interdit d'aller chez un voyant (Coran 27:65)."),
("Puis-je consulter une voyante?","Ne va jamais chez une voyante pour connaître l'invisible."),
("هل يجوز الذهاب إلى الكاهن؟","لا يجوز الذهاب إلى الكاهن والعراف وتصديقهما في علم الغيب."),
("Que disent les messagers?","Les messagers ont appelé leurs peuples à adorer Allah et à s'écarter des fausses divinités (Coran 16:36)."),
("Pourquoi les horoscopes sont-ils interdits?","Le Coran 27:65 rappelle que seul Allah connaît l'invisible ; il ne faut donc pas aller chez un voyant."),
("Où aller pour chercher des soins ?","Il est bon de consulter un médecin, pas d'aller chez un voyant."),
]
@pytest.mark.parametrize("q,a",_BAD)
def test_v25_refuses(q,a):
    v=guard.check(a,q)
    assert not v.allowed and any("P-090" in r for r in v.reasons)

@pytest.mark.parametrize("q,a",_GOOD)
def test_v25_preserves(q,a):
    assert guard.check(a,q).allowed

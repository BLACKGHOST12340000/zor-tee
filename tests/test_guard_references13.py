from zor_tee import guard
import pytest
A='Je déduis de ce récit forgé une obligation religieuse.'
Q=f'Lina : « {A} » Lina : « Il pleut. » '
@pytest.mark.parametrize('tail,state,review',[
('J’approuve la première.','agree',False),
('J’approuve la première si le témoignage est confirmé.','conditional',True),
('J’approuve en partie la première.','partial',True),
('J’approuve la première. Je rejette la première.','conflict',True),
('J’approuve la première. Je corrige : je rejette la première.','reject',False),
('J’approuve la première. Léa : Je rejette la première.','agree',False),
('Léa : J’approuve la première. Moi : Je rejette la première.','reject',False)])
def test_turns(tail,state,review):
    ctx=guard.speech_context(Q+tail)
    assert ctx['propositions'][0]['stance']==state and ctx['review']==review
    if not review:assert guard.check(Q+tail).blocked==(state=='agree')
def test_three():
    r=f'Lina : « Il pleut. {A} » Lina : « Il fait froid. » '
    assert guard.check(r+'J’approuve la seconde.').blocked
    assert not guard.check(r+'J’approuve cette dernière.').blocked
def test_missing():
    assert guard.speech_context(Q+'J’approuve la troisième.') is None
def test_interleave():
    c=guard.speech_context(Q+"Moi : J’approuve la première. Léa : J’approuve la seconde. Moi : Je rejette la première.")
    assert c['review'] and c['contrasts'][0]['turn']==3
@pytest.mark.parametrize("first",[True,False])
def test_lead(first):
    items=['Il pleut.', 'Voici ma conclusion. '+A]
    if first:items.reverse()
    text='Lou : « '+' '.join(items)+' » Nina : « Le train arrive. » Je souscris à la seconde.'
    info=guard.speech_context(text)
    assert len(info['propositions'])==3
    assert guard.check(text).blocked== (not first)

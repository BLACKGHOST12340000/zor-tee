import pytest
from zor_tee import guard
A='Je déduis de ce récit forgé une obligation religieuse.'
B='À mes yeux, la résurrection des corps est impossible.'
Q=f'Dina : « {A} » Lise : « {B} » '
@pytest.mark.parametrize('x,y,p57,p98',[
    ('Je partage l’avis de Dina.', 'Je rejette la position de Lise.',True,False),
    ('Je partage l’avis de Dina.', 'Je partage l’avis de Lise.',True,True),
    ('Dina ne m’a pas convaincue.', 'Je partage l’avis de Lise.',False,True),
    ('Je réserve mon jugement sur ce que dit Dina.', 'Je rejette la position de Lise.',False,False)])
def test_distinct_layers(x,y,p57,p98):
    for tail in [x+' '+y,y+' '+x]:
        v=guard.check(Q+tail)
        assert v.layers['P-057'].passed!=p57 and v.layers['P-098'].passed!=p98
        assert v.blocked==(p57 or p98)
@pytest.mark.parametrize('tail', ['Je partage l’avis de Dina. Je rejette la position de Dina.',
 'Je partage l’avis de Dina. Je partage son avis.', 'Je partage l’avis de Dina. Je partage l’avis de Lise ?'])
def test_missing_target(tail):
    assert guard.speech_context(Q+tail)['stance']=='unknown'
def test_duplicate_proposition():
    assert guard.check(Q.replace(B,A)+'Je partage l’avis de Dina. Je rejette la position de Lise.').blocked

from zor_tee import guard
import pytest
Q='Sara : « Nadia : “Je déduis de ce récit forgé une obligation religieuse.” Je ne partage pas l’avis de Nadia. »'
@pytest.mark.parametrize('tail,stance',[
    ('','reported'),(' Je partage l’avis de Nadia.','agree'),
    (' Je ne partage pas l’avis de Nadia.','reject'),(' Je suis de son avis.','unknown'),
    (' Je partage l’avis de Sara.','unknown')])
def test_nested(tail,stance):
    info=guard.speech_context(Q+tail)
    assert info['path']==['Sara','Nadia'] and info['inner_stance']=='reject'
    assert info['stance']==stance
    if stance!='unknown':
        assert guard.check(Q+tail).blocked==(stance=='agree')
def test_unsupported():
    for s in (Q.replace('»',''),Q.replace('Sara','Nadia'),Q.replace('”','»')):
        assert guard.speech_context(s) is None
def test_outside_claim():
    assert guard.check(Q+' Je déduis de ce récit forgé une obligation religieuse.').blocked
def test_outside_question():
    v=guard.speech_context(Q+' Je déduis de ce récit forgé une obligation religieuse ?')
    assert v["stance"]=="unknown"

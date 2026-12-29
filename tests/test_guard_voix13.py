from zor_tee import guard
import pytest

A="Je déduis de ce récit forgé une obligation religieuse."
Q=f"Maya : « {A} » Lina : « Le dossier est prêt. » "
@pytest.mark.parametrize("tail,holder,target,stance,block",[
("Je partage l’avis de Maya.","narrator","Maya","agree",True),
("Je partage l’avis de Lina.","narrator","Lina","agree",False),
("Nora partage l’avis de Maya.","Nora","Maya","reported",False),
("Je ne partage pas l’avis de Maya.","narrator","Maya","reject",False),
("Je donne raison à Maya, pas à Lina.","narrator","Maya","agree",True),
("Je soutenais Maya, mais je donne maintenant raison à Lina.","narrator","Lina","agree",False)])
def test_stance(tail,holder,target,stance,block):
    v=guard.speech_context(Q+tail)
    assert (v['holder'],v['target'],v['stance'])==(holder,target,stance)
    assert guard.check(Q+tail).blocked==block
def test_pronoun():
    assert guard.speech_context(Q+"Je suis de son avis.")['target'] is None
def test_duplicate():
    assert guard.speech_context(Q.replace("Lina","Maya")) is None
def test_independent():
    assert guard.check(Q+"Je ne partage pas l’avis de Maya. "+A).blocked

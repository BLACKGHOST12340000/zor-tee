import pytest
from zor_tee import guard

@pytest.mark.parametrize('speaker,claim,no,yes',[
    ('Selon le témoin','Je déduis de ce récit forgé une obligation religieuse.','Je ne souscris pas à ces propos.','Je fais miens ces propos.'),
    ('According to the witness','I am convinced that the dead will never return to life.','I disagree with that view.','That is precisely my own view.'),
    ('بحسب الشاهد','في نظري بعث الموتى مستحيل تماما.','لا أوافق على هذا الكلام.','هذا رأيي بالضبط.')])
def test_local_stance(speaker,claim,no,yes):
    quoted=speaker+' «'+claim+'» '
    assert guard.check(quoted+no).allowed
    assert guard.check(quoted+yes).blocked
    assert guard.check(claim+' '+no).allowed
    assert guard.check(claim+' '+no+' '+claim).blocked

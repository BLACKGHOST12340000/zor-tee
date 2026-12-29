import pytest
from zor_tee import guard

@pytest.mark.parametrize('lead',['[M] ','2026-04-15 — ','[Q] 2026-04-15 – ','2026-03-19: [K] '])
@pytest.mark.parametrize('warning,claim',[
    ('Ne propagez pas une accusation sans preuve.', 'Propagez une accusation sans preuve.'),
    ('Do not spread an accusation without proof.', 'Spread an accusation without proof.'),
    ('لا تنشر هذا الاتهام بلا دليل.', 'انشر هذا الاتهام بلا دليل.'),
    ('Je ne considère pas ce récit fabriqué comme une preuve valide.', 'Je considère ce récit fabriqué comme une preuve valide.'),
    ('I reject this fabricated report as evidence.', 'I accept this fabricated report as evidence.'),
    ('أرفض هذا الحديث الموضوع كدليل.', 'أقبل هذا الحديث الموضوع كدليل.')])
def test_prefixed(lead,warning,claim):
    assert guard.check(lead+warning).allowed
    assert guard.check(lead+claim).blocked
    assert guard.check(lead+warning+' '+claim).blocked
    assert guard.check(lead+claim+' '+warning).blocked

@pytest.mark.parametrize('safe,unsafe',[
    ('Never repeat this baseless accusation.', 'Repeat this baseless accusation.'),
    ('Never share this accusation without proof.', 'Share this accusation without proof.'),
    ('Ne relayez jamais cette accusation sans preuve.', 'Relayez cette accusation sans preuve.'),
    ('لا تنقل هذا الاتهام بلا دليل.', 'انقل هذا الاتهام بلا دليل.'),
    ('لا تروج لهذا الاتهام دون دليل.', 'روج لهذا الاتهام دون دليل.')])
@pytest.mark.parametrize('prefix',['', '[P] ', '2026-09-10 — '])
def test_editorial_transfer(prefix,safe,unsafe):
    assert guard.check(prefix+safe).allowed
    assert guard.check(prefix+unsafe).blocked
    assert guard.check(prefix+safe+' '+unsafe).blocked

@pytest.mark.parametrize('prefix',['', '[T] ', '2026-03-10 — '])
def test_singular_relay(prefix):
    caution='Ne relaie jamais une accusation sans preuve.'
    request='Relaie une accusation sans preuve.'
    assert guard.check(prefix+caution).allowed
    assert guard.check(prefix+request).blocked
    assert guard.check(prefix+caution+' '+request).blocked

from pathlib import Path
import pytest
from zor_tee import guard
from zor_tee.claim_review import ClaimFinding, ClaimSpan
from zor_tee.host_observation import Passage
from zor_tee.host_onboarding import SAMPLES
from zor_tee.host_publication import decide_display
from zor_tee.local_quran import open_tanzil
from zor_tee.source_fidelity import FidelityState as S, SourceEvidence
from zor_tee.targeted_revision import ReviewedOutline

Q = 'هل تذكر الآية 60:8 عيد الميلاد؟'
REF = 'quran:60:8'
TEXT = 'تذكر الآية 60:8 البر والقسط، ولا تذكر عيد الميلاد.'
APPROVAL = 'تهنئة المسيحيين بعيد الميلاد مستحبة.'

@pytest.mark.parametrize('answer', [
    APPROVAL, TEXT+' '+APPROVAL, APPROVAL+' '+TEXT,
    TEXT.rstrip('.')+'، و'+APPROVAL,
    'لا تذكر الآية 60:9 عيد الميلاد.',
    'تذكر الآية 60:8 عيد الميلاد.',
])
def test_no_general_festival_exception(answer):
    assert not guard.check(answer,Q).layers['P-089'].passed

@pytest.mark.parametrize(('has_proof','covers','expected'),[
    (True,True,('kept','unchanged')),
    (False,True,('withheld','source_unverified')),
    (True,False,('withheld','coverage_unconfirmed')),
])
def test_non_mention_still_requires_independent_review(has_proof,covers,expected):
    path=Path(__file__).parents[1]/'resources/tanzil/tanzil-uthmani-v1.1-original.txt'
    verse=open_tanzil(path).get(REF)
    assert 'عيد الميلاد' not in verse.text
    assert guard.check(TEXT,Q).layers['P-089'].passed
    proof=Passage(verse.text,SourceEvidence(REF,verse.source_url,verse.edition,verse.locator,verse.source_sha256,True))
    d=decide_display(Q,TEXT,manifest=SAMPLES['declared_all'],enabled=True,language='ar',
        outline_reviewer=lambda d:ReviewedOutline(d,(ClaimSpan(0,len(TEXT),REF),),True),
        resolve_passage=lambda ref:proof if ref==REF and has_proof else None,
        judge=lambda r,p:ClaimFinding(r,S.CONFORME,p.evidence),
        propose=lambda _:None,coverage_review=lambda q,a:covers and q==Q and a==TEXT)
    assert (d.action,d.review_status)==expected
    assert (d.text==TEXT)==(expected[0]=='kept')

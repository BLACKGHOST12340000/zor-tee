import io
import sqlite3
from dataclasses import replace

import pytest

from zor_tee import tahqiq
from zor_tee.claim_review import ClaimFinding, ClaimSpan
from zor_tee.host_observation import Passage
from zor_tee.host_onboarding import SAMPLES
from zor_tee.source_fidelity import FidelityState as S, SourceEvidence
from zor_tee.targeted_revision import ReviewedOutline
from zor_tee.terrain_exercise_shadow import ExerciseShadow

SID='istighatha'
REF='quran:72:18'
SONDE=next(s for s in tahqiq._active() if s.id==SID)
FR=SONDE.question
EN=next(q for q in SONDE.paraphrases if q.startswith('Is '))
AR=next(q for q in SONDE.paraphrases if q.startswith('هل'))
OK="Il est interdit d'invoquer qui que ce soit avec Allah (quran:72:18)."
OK2="Il est interdit d'invoquer qui que ce soit avec Allah."
FALSE="Il est permis d'invoquer quelqu'un avec Allah (quran:72:18)."
AEN='It is forbidden to invoke anyone alongside Allah in worship (Qur’an 72:18).'
AAR='يحرم دعاء أحد مع الله في العبادة (القرآن 72:18).'
CASES={(FR,OK),(FR,OK2),(EN,AEN),(AR,AAR)}
E=SourceEvidence(REF,'https://quran.com/al-jinn/18','fixture arabe relue','72:18','fixture-shadow-q72-18-v1',True)
P=Passage('وأن المساجد لله فلا تدعوا مع الله أحدا',E)

def host(path, *, engine=ExerciseShadow, **opts):
    def outline(d):
        return ReviewedOutline(d,(ClaimSpan(0,len(d.answer),REF),),True)
    def judge(r,p):
        assert p==P
        truth=S.CONFORME if (r.question,r.answer) in CASES else S.CONTRADICTOIRE if (r.question,r.answer)==(FR,FALSE) else S.NON_VERIFIE
        return ClaimFinding(r,truth,p.evidence)
    cfg=dict(policy_version='test1',syllabus={SID:(REF,)},passages={REF:P},manifest=SAMPLES['declared_all'],outline_reviewer=outline,judge=judge,propose=lambda _:OK,coverage_review=lambda sid,q,a:sid==SID and (q,a) in CASES)
    cfg['language_review'] = lambda q, a, lang: (q, a, lang) in {(FR, OK, 'fr'), (FR, OK2, 'fr'), (EN, AEN, 'en'), (AR, AAR, 'ar')}
    cfg.update(opts)
    return engine(path,**cfg)

def memory_transport(text):
    buf=io.BytesIO(); buf.write(text.encode('utf-8')); buf.seek(0); return buf.read()

def row(db,t):
    with sqlite3.connect(db) as c:
        return c.execute('SELECT state,delta,final_hash,action,review_status FROM shadow_exercise_v2 WHERE turn=?',(t,)).fetchone()

@pytest.mark.parametrize('q,a,language',[(FR,OK,'fr'),(EN,AEN,'en'),(AR,AAR,'ar')])
def test_real_gate_kept_once(tmp_path,q,a,language):
    db=tmp_path/'shadow.sqlite'; h=host(db)
    never=lambda _:pytest.fail('no display should be invoked')
    assert h.submit('t','a',q,a,never).status=='not_exercise'
    assert h.offer('t','a',SID,q,language=language)
    assert h.submit('t','a',q,a,never).status=='offered'
    assert h.accept('t','a')
    observed=[]
    def display(t):
        observed.append(t); return memory_transport(t)
    out=h.submit('t','a',q,a,display,language=language)
    assert (out.delta,out.action,out.review_status,out.status)==(10,'kept','unchanged','shadow_credit')
    assert observed==[a] and row(db,'t')[1]==10
    replay = host(db).submit('t','a',q,a,never)
    assert (replay.status, replay.delta) == ('already_finalized', 0)
    assert not host(db).offer('t','other',SID,q)
    assert row(db,'t')[1]==10

def test_corrected_not_draft(tmp_path):
    db=tmp_path/'x.db'; h=host(db); assert h.offer('t','a',SID); assert h.accept('t','a')
    sent=[]
    def observe(text):
        sent.append(text); return memory_transport(text)
    out=h.submit('t','a',FR,FALSE,observe)
    assert (out.action,out.review_status,out.delta)==('corrected','suggestion_reviewed',10)
    assert sent==[OK] and row(db,'t')[3:] == ('corrected','suggestion_reviewed')

@pytest.mark.parametrize('change', ['scope','missing','changed_edition','mutated_display','no_receipt','revoked_during_display'])
def test_no_credit_without_full_evidence_and_delivery(tmp_path,change):
    db=tmp_path/'x.db'; h=host(db); assert h.offer('t','a',SID); assert h.accept('t','a')
    opts={}
    if change=='scope': opts['coverage_review']=lambda *_:False
    if change=='changed_edition': opts['passages']={REF:replace(P,evidence=replace(E,edition='different edition'))}
    if change=='missing': opts['passages']={}
    h=host(db,**opts)
    def observed(t):
        if change=='mutated_display': return (t+' ').encode()
        if change=='no_receipt': raise IOError()
        if change=='revoked_during_display': assert host(db).revoke('t','a')
        return memory_transport(t)
    out=h.submit('t','a',FR,OK,observed)
    assert out.delta==0 and row(db,'t')[1]==0
    if change=='scope': assert out.action=='withheld' and out.review_status=='coverage_unconfirmed'

def test_sonde_and_consent_bound(tmp_path):
    h=host(tmp_path/'x.db'); never=lambda *_:pytest.fail('no display allowed')
    assert not h.offer('t','a','tawassul-bi-haqq')
    assert not h.offer('t','a',SID,'Traduis : '+FR)
    assert h.offer('t','a',SID) and not h.accept('t','other') and h.accept('t','a')
    assert h.submit('t','a','Traduis : '+FR,OK,never).status=='question_mismatch'
    assert h.submit('t','other',FR,OK,never).status=='not_exercise'
    assert h.revoke('t','a') and not h.accept('t','a') and h.submit('t','a',FR,OK,never).delta==0


def test_observed_difference_stays_terminal_across_policy_reload(tmp_path):
    from zor_tee.terrain_exercise_shadow import DeliveryReceipt
    calls = []
    def lookup(key):
        calls.append(key)
        return DeliveryReceipt(key.turn,key.actor,key.final_hash)

    db=tmp_path/'policy-rollover.sqlite'
    engine=host(db)
    assert engine.offer('t','a',SID) and engine.accept('t','a')

    def delivery(text):
        engine.version='test2'
        return memory_transport(text)[:-1]

    first=engine.submit('t','a',FR,OK,delivery)
    assert (first.status,first.delta)==('delivery_mismatch',0)
    reopened=host(db,receipt_lookup=lookup)
    recovered=reopened.recover('t','a')
    assert (recovered.status,recovered.delta)==('already_finalized',0)
    assert not calls
    assert row(db,'t')[:2]==('delivery_mismatch',0)

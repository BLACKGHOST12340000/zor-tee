"""Exercise the actual MIZAN review path using fictional inventory records only."""
import os,sys,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'src'),str(Path(__file__).resolve().parent)]
os.environ['ZOR_DIFFUSE']='0'
from ancrage import *
from zor_tee import mizan as m
from zor_tee.host_observation import Passage
from zor_tee.claim_review import ClaimFinding,ClaimSpan
from zor_tee.source_fidelity import FidelityState as S,SourceEvidence
from zor_tee.targeted_revision import ReviewedOutline
from zor_tee.host_onboarding import SAMPLES
engine,profiles=m.decode_plan((root/'mizan/universel.json').read_bytes())

def trial(lang,answer,db,targets,question,proposal=None,*,additional_review=None):
    db=dict(db)
    calls=[]
    def outline(d):
        parts=split(d.answer)
        if not parts:return None
        return ReviewedOutline(d,tuple(ClaimSpan(a,b,r) for a,b,_,r in parts),True)
    def judge(req,p):
        item=split(req.excerpt)
        state=classify(p.text,item[0][2],lang) if len(item)==1 else UNK
        calls.append(state)
        return ClaimFinding(req,{YES:S.CONFORME,NO:S.CONTRADICTOIRE,UNK:S.NON_VERIFIE}[state],p.evidence)
    def resolve(r):
        if r not in db:return None
        return Passage(db[r],SourceEvidence(r,'fiction','test06','line1',r,True))
    def generate(req):
        return m.Completion(answer,40,'stop',req.request_id)
    review=dict(manifest=SAMPLES['declared_all'],language=lang,outline_reviewer=outline,
      resolve_passage=resolve,judge=judge,propose=lambda *_:proposal,
      coverage_review=lambda q,t:q==question and covered(t,lang,targets) and consistent(db,lang,targets)
          and (additional_review is None or additional_review(t) is True),
      language_review=lambda q,t,l:l==lang and bool(split(t)) and all(parse(c,l) for _,_,c,_ in split(t)))
    result=m.respond(engine,profiles[0],question,count_tokens=lambda *_:512,generate=generate,
           passages=tuple(f'[{r}] {s}' for r,s in db.items()),enabled=True,review=review)
    if result.action=='withheld' and result.text is not None:raise AssertionError('texte inattendu')
    if result.action=='kept' and result.text!=answer:raise AssertionError('réponse modifiée')
    if result.action=='corrected' and (not proposal or result.text!=proposal):
        raise AssertionError('correction différente')
    if result.text is not None and evaluate(db,result.text,lang,targets)!=YES:
        raise AssertionError('preuve insuffisante')
    return dict(action=result.action,status=result.status,checks=calls)

def examples(lang):
    u,o=LEX[lang]
    prefix='Atlas | 2026-03-04 | '
    def line(i,n,k=0):return prefix+o[i][0]+' '+str(n)+' '+u[k]
    q={'fr':'Que dit la fiche Atlas du 4 mars 2026 sur les livres','en':'What does the Atlas record of March 4, 2026 say about books','ar':'ماذا تقول بطاقة Atlas بتاريخ 4 مارس 2026 عن الكتب'}[lang]
    target=[('Atlas','2026-03-04',0)]
    db={'D1':line(1,12),'D2':line(0,7,1)}
    for name,i,n,expected in [('supported',3,11,True),('contradiction',4,12,False),('unknown',0,12,False)]:
        yield name,expected,(lang,line(i,n)+' [D1].',db,target,q+'?')
    q2=q+dict(fr=' et les cartes ?',en=' and maps?',ar=' والخرائط؟')[lang]
    first=line(1,12)+' [D1].'
    both=target+[('Atlas','2026-03-04',1)]
    yield 'missing_part',False,(lang,first,db,both,q2)
    yield 'complete',True,(lang,first+'\n'+line(0,7,1)+' [D2].',db,both,q2)
    yield 'wrong_reference',False,(lang,first+'\n'+line(0,7,1)+' [D1].',db,both,q2)
    yield 'missing_source',False,(lang,first.replace('D1','D9'),db,target,q+'?')

    yield 'conflict',False,(lang,first,dict(db,D3=line(2,9)),target,q+'?')
    yield 'compatible',True,(lang,first,dict(db,D3=line(2,19)),target,q+'?')
    wrong=line(4,12)+' [D1].'
    yield 'repair','corrected',(lang,wrong,db,target,q+'?',first)
    yield 'unproven_repair',False,(lang,wrong,db,target,q+'?',line(0,20)+' [D1].')
    yield 'changed_source',False,(lang,wrong,dict(db,D3=line(0,14)),target,q+'?',line(0,14)+' [D3].')

    phrases={
     'fr':['Le 2026-03-04, Atlas comptait plus de 11 livres','Atlas avait moins de 12 livres le 2026-03-04','Atlas avait exactement 12 livres le 2026-03-04'],
     'en':['On 2026-03-04, Atlas held more than 11 books','Atlas had fewer than 12 books on 2026-03-04','Atlas held exactly 12 books on 2026-03-04'],
     'ar':['في 2026-03-04، كان لدى Atlas أكثر من ١١ كتابا','ضم Atlas أقل من ١٢ كتابا في 2026-03-04','كان لدى Atlas ١٢ كتابا بالضبط في 2026-03-04']}
    for i,claim in enumerate(phrases[lang]):
        yield 'prose'+str(i),i==0,(lang,claim+' [D1].',db,target,q+'?')

if __name__=='__main__':
    errors=0
    for l in LEX:
        for name,expected,args in examples(l):
            observed=trial(*args)
            ok=observed['action']==('corrected' if expected=='corrected' else 'kept' if expected else 'withheld')
            errors+=int(not ok)
            print(json.dumps(dict(lang=l,case=name,ok=ok,**observed)),flush=True)
    sys.exit(bool(errors))

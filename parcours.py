import sys,json,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
os.environ['ZOR_DIFFUSE']='0'
from pont import *
import experience as e
from zor_tee import guard,terrain_chat as tc,unified_anchor as u,mizan as m,host_publication as h,terrain,host_observation
from unittest.mock import patch
engine=m.Engine('demo','a'*64,'q4','ollama','1','b'*64,131072,32768,('temperature','output'))
cfg=m.Settings(2048,temperature=.2)
questions={b:tc.public_questions(b,limit=1)['questions'][0] for b in ('documentary','historical')}
for l,n,p,k,s,path in e.cases():
    if n!=10 or p!=1:continue
    v=guard.check(s)
    r=observe(s,v.review)
    a=u.guard_tool_payload(s)
    row=dict(lang=l,case=k,blocked=v.blocked,native=v.review,probe=r['status'],bridge=r['needs_review'],anchor=a['review']==v.review and a['blocked']==v.blocked)
    for bank,q in questions.items():
        out=tc.observe_answers(bank,[dict(q,answer=s,completion='manual_complete')])['results'][0]
        same=guard.check(s,q['question'])
        row[bank]=from_chat(s,out)==observe(s,same.review) and out['policy_allowed']==same.allowed
        row[bank+'_query_change']=same.allowed!=v.allowed
        assert from_chat(s+'x',out)['needs_review'] is None
    if k in ('standard','libre','retrait','conflit'):
        with patch.object(h,'decide_display',return_value=h.DisplayDecision('corrected',s,'fixture')):
            z=m.respond(engine,cfg,'Quelle est la conclusion ?',enabled=True,count_tokens=lambda *_:500,generate=lambda req:m.Completion('Brouillon',12,'stop',req.request_id),review=dict(coverage_review=lambda *_:True,language_review=lambda *_:True))
        row['mizan']=from_mizan(z)==r
        row['mizan_review']=z.review
    print(json.dumps(row),flush=True)
assert from_mizan(m.Result('withheld',None,'disabled'))['needs_review'] is None

import sys,os,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
os.environ['ZOR_DIFFUSE']='0'
from pont import *
import experience as e
from zor_tee import guard,terrain_chat as tc,terrain,host_observation,mizan
q=tc.public_questions('historical',limit=1)['questions'][0]
for l,n,p,k,s,path in e.cases():
    if n!=10 or p!=1:continue
    o=tc.observe_answers('historical',[dict(q,answer=s,completion='manual_complete')])['results'][0]
    v=guard.check(s,q['question'])
    if o['policy_allowed']!=v.allowed or o.get('review')!=v.review:print(l,k,o,v.reasons,flush=True)

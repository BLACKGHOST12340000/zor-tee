import os,sys,json,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
os.environ['ZOR_DIFFUSE']='0'
from pont import *
from zor_tee import guard,terrain_chat as tc,mizan,terrain,unified_anchor as u
import experience as e
t=collections.Counter()
for l,n,p,k,s,path in e.cases():
    t[n,'total']+=1
    t[n,'chat']+=len(s)<=terrain.MAX_REPONSE
    t[n,'mizan']+=mizan.output_issue(s) is None
    t[n,'anchor_bytes']+=len(s.encode())<=u._MAX_TOOL_BYTES
    if n==10 and p==1:
        for b in ('historical','documentary'):
            q=tc.public_questions(b,limit=1)['questions'][0]
            v=guard.check(s,q['question'])
            if v.blocked:print(l,k,b,q,v.reasons)
for k,v in t.items():print(k,v)

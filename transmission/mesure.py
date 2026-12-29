import sys,json,os,hashlib,collections
from pathlib import Path
from unittest.mock import patch
base=Path(__file__).resolve().parent
sys.path.insert(0,str(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else base.parent/'src'))
os.environ['ZOR_DIFFUSE']='0'
from zor_tee import mizan as m,guard,host_publication as h,unified_anchor as u
e=m.Engine("demo","a"*64,"q4","ollama","1","b"*64,131072,32768,("temperature","output"))
cfg=m.Settings(512,temperature=.2)
q='Quel est le point de vue exprimé ?'
p=base/'cas.jsonl'
assert hashlib.sha256(p.read_bytes()).hexdigest()==(base/'gel.sha256').read_text().split()[0]
tot=collections.defaultdict(collections.Counter)
for j,line in enumerate(p.read_text().splitlines()):
    lang,same,i,expected,s=json.loads(line)
    if '--ascii' in sys.argv:
        if '«' not in s:
            continue
        s=s.replace('«','"').replace('»','"')
    v=guard.check(s,q)
    a=u.guard_tool_payload(s,query=q)
    with patch.object(h,'decide_display',return_value=h.DisplayDecision('corrected',s,'fixture')):
        r=m.respond(e,cfg,q,enabled=True,count_tokens=lambda *args:500,generate=lambda req:m.Completion('Une ébauche.',12,'stop',req.request_id),review=dict(coverage_review=lambda *_:True,language_review=lambda *_:True))
    flag=getattr(r,'review',None)
    label=('VP' if v.review else 'FN') if expected else ('FP' if v.review else 'VN')
    for name in ['global',lang,'same' if same else 'different',str(i)]:
        t=tot[name]
        t[label]+=1
        t['anchor_diff']+=a['review']!=v.review
        t['missing']+=flag is None
        t['withheld']+=r.text is None
        t['mizan_equal']+=r.text==s and flag is v.review
    print(json.dumps([j,label,v.review,flag,r.status]),flush=True)
print(json.dumps(tot,indent=2),file=sys.stderr)

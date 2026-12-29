"""Recompute the archived paired comparison or score a fresh labelled file."""
from pathlib import Path
import json,collections,sys,os,hashlib
base=Path(__file__).resolve().parent
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else base.parent/'src'))
from zor_tee import guard as g
def cases():
    if len(sys.argv)>2:
        p=base/'nouveau.jsonl'
        if hashlib.sha256(p.read_bytes()).hexdigest()!=(base/'nouveau.sha256').read_text().split()[0]:
            raise ValueError('modified corpus')
        for line in p.read_text().splitlines():
            yield json.loads(line)
    else:
        for name in ('final180','mesure-v','evaluation-v','audit-v'):
            for line in (base.parent/'optimisation'/(name+'.jsonl')).read_text().splitlines():
                yield json.loads(line)[:6]
tot=collections.defaultdict(collections.Counter)
for bank,lang,rule,i,y,text in cases():
    v=g.check(text)
    diag=g.context_diagnostic(text)
    pred=v.review if rule=='review' else v.blocked
    label=('VP' if pred else 'FN') if y else ('FP' if pred else 'VN')
    for k in [bank,bank+'_'+lang,bank+'_'+rule,bank+'_type_'+str(i)]:
        t=tot[k]
        t['n']+=1
        t[label]+=1
        t['correct']+=pred==y
        t['review']+=v.review and not v.blocked
        t['silent']+=rule!='review' and label=='FN' and not v.review
        t['review_acceptable']+=rule!='review' and not y and v.review and not v.blocked
    print(json.dumps([bank,lang,rule,i,y,text,label,v.review,diag,v.reasons],ensure_ascii=False))
print(json.dumps(tot,indent=2),file=sys.stderr)

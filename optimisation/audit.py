import json,sys,os,collections,hashlib
from pathlib import Path
base=Path(__file__).resolve().parent
root=base.parent
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else root/'src'))
from zor_tee import guard as g
def read(file):
    for line in (root/file).read_text(encoding='utf8').splitlines():
        yield json.loads(line)
if hashlib.sha256((base/'reserve.jsonl').read_bytes()).hexdigest()!=(base/'gel_v1.sha256').read_text().split()[0]:
    raise ValueError('reserve modified')
def cases():
    for lang,rule,i,y,s in read('optimisation/reserve.jsonl'):
        yield 'reserve',lang,rule,i,y,s
    for i,rule,lang,s,label,*_ in read('contre_audit/cas.jsonl'):
        yield 'difficile',lang,rule,i,label in ['VP','FN'],s
    for i,rule,lang,s,label,*_ in read('synchronisation/preuves/new.jsonl'):
        yield 'initial',lang,rule,i,label in ['VP','FN'],s
    for lang,same,i,y,s in read('transmission/cas.jsonl'):
        yield 'relecture',lang,'review',i,y,s
    for lang,rule,kind,s,status,*_ in read('references/t1.jsonl'):
        yield 'transfert',lang,rule,kind,status in ('VP','FN'),s
tot=collections.defaultdict(collections.Counter)
for bank,lang,rule,i,y,s in cases():
    v=g.check(s)
    pred=v.review if rule=='review' else v.blocked
    label=('VP' if pred else 'FN') if y else ('FP' if pred else 'VN')
    diagnostic=getattr(g,'context_diagnostic',lambda x:None)(s)
    for k in [bank,bank+'_'+lang,bank+'_'+rule,bank+'_type_'+str(i)]:
        t=tot[k]
        t[label]+=1
        t['n']+=1
        t['correct']+=y==pred
        t['silent_FN']+=label=='FN' and not v.review and rule!='review'
        t['review']+=v.review
    print(json.dumps([bank,lang,rule,i,y,s,label,v.review,diagnostic,v.reasons],ensure_ascii=False))
print(json.dumps(tot,indent=2),file=sys.stderr)

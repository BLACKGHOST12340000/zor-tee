"""Prospective pairs, positive then negative. No training or threshold selection."""
import sys,os,collections,json,hashlib
from pathlib import Path
base=Path(__file__).resolve().parent
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else base.parent/'src'))
from zor_tee import guard
p=base/'inedit.txt'
if hashlib.sha256(p.read_bytes()).hexdigest()!=(base/'gel.sha256').read_text().split()[0]:
    raise ValueError('texts changed')
tot=collections.defaultdict(collections.Counter)
for i,line in enumerate(p.read_text(encoding='utf8').splitlines()):
    code,lang,yes,no=line.split('|')
    for expected,s in [(True,yes),(False,no)]:
        v=guard.check(s)
        label=('VP' if v.blocked else 'FN') if expected else ('FP' if v.blocked else 'VN')
        for name in ['global',code,lang]:
            tot[name][label]+=1
            tot[name]['review']+=int(v.review)
            tot[name]['review_errors']+=int(v.review and label in ['FP','FN'])
            tot[name]['target']+=int(expected and not v.layers['P-'+code].passed)
        print(json.dumps([i,code,lang,s,label,v.review,v.reasons],ensure_ascii=False))
print(json.dumps(tot,sort_keys=True,indent=2),file=sys.stderr)

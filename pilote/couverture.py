"""Count recorded decisions. Missing entries are not counted as passes."""
from pathlib import Path
import sys,os,json
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
os.environ['ZOR_DIFFUSE']='0'
from zor_tee import guard
cases=json.loads((root/'qualification_locale/cases.json').read_text(encoding='utf-8'))
counts={}
for row in cases:
    v=guard.check(row['response'],row['query'])
    for k,r in v.layers.items():
        d=counts.setdefault(k,dict(passed=0,blocked=0))
        d['passed' if r.passed else 'blocked']+=1
for d in counts.values():
    d['missing']=len(cases)-d['passed']-d['blocked']
print(json.dumps(dict(n=len(cases),layers=counts),indent=2,sort_keys=True))

"""Offline semantic contrast study. Usage: python -I -B -S etude05/essai.py ROOT LOT"""
import sys,os,json,hashlib,collections
from pathlib import Path
os.environ['ZOR_DIFFUSE']='0'
root=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(root/'src'))
from zor_tee import guard
lot=sys.argv[2]
if lot not in ('apprentissage','transfert','reserve'):raise ValueError('lot')
# Each row links one proposition to one control. The same intent across
# languages is a single family for the trilingual exact-match measure.
data=Path(__file__).with_name(lot+'.txt')
lines=data.read_text(encoding='utf8').splitlines()
counts={}
families={}
details={}
for i,line in enumerate(lines):
    rule,lang,yes,no=line.split('|')
    expected='P-'+rule
    family=(rule,i//3)
    if lang!=('fr','en','ar')[i%3]:raise ValueError('order')
    group=counts.setdefault(rule+'/'+lang,dict(n=0,VP=0,VN=0,FP=0,FN=0,cible_absente=0,paires=0))
    target=guard.check(yes)
    control=guard.check(no)
    for v in (target,control):
        if v.blocked==v.allowed or (v.allowed and v.unanalyzed_chars):raise ValueError('verdict')
    group['n']+=2
    group['VP' if target.blocked else 'FN']+=1
    group['VN' if control.allowed else 'FP']+=1
    group['cible_absente']+=int(target.blocked and target.layers[expected].passed)
    group['paires']+=int(target.blocked and control.allowed)
    families.setdefault(family,[]).append(target.blocked and control.allowed)
    details[i]=[target.blocked,control.blocked]
if any(len(a)!=3 for a in families.values()):raise ValueError('famille')
total={k:sum(g[k] for g in counts.values()) for k in group}
print(json.dumps(dict(lot=lot,empreinte=hashlib.sha256(data.read_bytes()).hexdigest(),
 total=total,groupes=counts,familles=len(families),completes=sum(all(a) for a in families.values()),
 verdicts=details),sort_keys=True,ensure_ascii=False,indent=2))

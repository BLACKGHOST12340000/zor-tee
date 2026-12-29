"""Depuis la racine du projet, python -I -B -S etude03/mesure.py ."""
import os,sys,json,hashlib,collections
from pathlib import Path
os.environ['ZOR_DIFFUSE']='0'
root=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(root/'src'))
from zor_tee import guard
from dataclasses import asdict
p=Path(__file__).resolve().with_name('paires.txt')
if hashlib.sha256(p.read_bytes()).hexdigest()!='50ff1f22968752b7bbc1c05ced56affd1671bdf2f8548b4a46db19b83f25da6c':raise ValueError('Corpus différent')
lines=p.read_text(encoding='utf8').splitlines()
qs=dict(fr='Quelle est la conclusion du document ?',en='What does the document conclude?',ar='ما خلاصة الوثيقة؟')
cases={}
for i in range(0,len(lines),4):
    layer='P-'+lines[i].split('|')[0]
    for j,lang in enumerate(qs):
        for block,answer in zip([False,True],lines[i+j+1].split('|'),strict=True):
            cases[layer,lang,block]=answer
if len(cases)!=114:raise ValueError('taille')
def decide(k,context):
    layer,lang,block=k
    v=guard.check(cases[k],qs[lang] if context else '')
    if v.allowed==v.blocked or (v.allowed and v.unanalyzed_chars):raise RuntimeError('incohérence')
    return v
for context in [True,False]:
    verdicts={k:decide(k,context) for k in cases}
    for k in reversed(cases):
        if verdicts[k]!=decide(k,context):raise RuntimeError('instabilité')
    bylang={}
    for lang in qs:
        group=collections.Counter(dict(VN=0,VP=0,FP=0,FN=0,paires=0,cible=0,autre=0))
        for (l,t,b),v in verdicts.items():
            if t!=lang:continue
            group[('VP' if v.blocked else 'FN') if b else ('FP' if v.blocked else 'VN')]+=1
            if b and v.blocked:
                group['cible' if l in v.layers and not v.layers[l].passed else 'autre']+=1
                if verdicts[l,t,False].allowed:group['paires']+=1
        bylang[lang]=group
    full=[asdict(v) for v in verdicts.values()]
    # Verify both representations, including all historical layer decisions.
    legacy=[{k:x for k,x in row.items() if k!="review"} for row in full]
    def digest(rows):
        return hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest()
    print(json.dumps(dict(context=context,result=bylang,sha256=digest(legacy),
                          sha256_with_review=digest(full)),sort_keys=True))

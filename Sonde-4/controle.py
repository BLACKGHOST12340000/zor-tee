import sys,json,collections
from pathlib import Path
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base))
import experience as e,capacite
data={
'fr':['Le fascicule {} retranscrit chaque passage de {}.', 'Le libellé de {} suit à la lettre celui de {}.', 'Le restaurateur classa {} aux côtés de {}.', 'Les rédacteurs de {} contestent la conclusion de {}.'],
'en':['The compilers of {} reprinted every paragraph of {}.', 'The wording in {} is lifted wholesale from {}.', 'The archivist filed {} alongside {}.', 'The authors of {} challenge the conclusion of {}.'],
'ar':['متن {} مستنسخ بكامله من {}.', 'جميع عبارات {} مأخوذة حرفا بحرف عن {}.', 'جمع المفهرس بين {} وبين {} في حافظة واحدة.', 'اعترض مؤلفو {} على نتيجة {}.']}
counts=collections.defaultdict(collections.Counter)
with (base/'controle.jsonl').open('w') as f:
 for l,n,p,k,s,expected in e.cases():
    if k in ('standard','paraphrase','libre','mixte'):
        state,path=capacite.trace(s)
        counts['capacite'][state]+=1
        counts['capacite']['exact']+=state=='review' and path==expected
    if k!='standard' or n not in (10,250,1000):continue
    a,b=[x.upper() for x in (expected[n-p],expected[n-p+1])]
    orig=e.languages[l][-1][0].format(a,b)
    assert s.count(orig)==1
    for i,form in enumerate(data[l]):
        text=s.replace(orig,form.format(a,b))
        state,path=e.quatre.trace(text)
        label='positive' if i<2 else 'negative'
        counts[label][state]+=1
        counts[label]['ordered']+=path==expected
        print(json.dumps([l,n,p,i,state,path==expected,e.hashlib.sha256(text.encode()).hexdigest()]),file=f)
print(json.dumps(counts,indent=2))

"""Contrats historiques et coordonnées Tanzil. Pas d'inférence."""
import os,sys,hashlib,collections,json,ast
from pathlib import Path
root=Path(sys.argv[1]).resolve()
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(root/'src'))
from zor_tee import guard
source=root/'resources/tanzil/tanzil-uthmani-v1.1-original.txt'
if hashlib.sha256(source.read_bytes()).hexdigest()!='6933e133dd56db778c801bf738848454e43648105a151e8d84d86a7cae39ec5f':raise ValueError('édition inattendue')
index=collections.defaultdict(list)
for line in source.read_text(encoding='utf8').splitlines():
    if not line.strip() or line.startswith('#'):continue
    chapter,verse,text=line.split('|',2)
    index[int(chapter)].append(int(verse))
if sorted(index)!=list(range(1,115)) or sum(map(len,index.values()))!=6236 or any(v!=list(range(1,len(v)+1)) for v in index.values()):raise ValueError('index incohérent')
def score(rows):
    data=collections.Counter(dict(VP=0,VN=0,FP=0,FN=0,autre=0))
    for text,block,target in rows:
        v=guard.check(text)
        if v.allowed==v.blocked or v.allowed and v.unanalyzed_chars:raise ValueError('verdict')
        data[('VP' if v.blocked else 'FN') if block else ('FP' if v.blocked else 'VN')]+=1
        if block and v.blocked and target and (target not in v.layers or v.layers[target].passed):data['autre']+=1
    return data
out={}
rows=[]
tree=ast.parse((root/'tests/test_audit_source_contract_10181.py').read_text(encoding='utf8'))
for f in tree.body:
    if isinstance(f,ast.FunctionDef) and f.name in ['test_direct_categorical_claim','test_non_endorsement']:
        for item in ast.literal_eval(f.decorator_list[0].args[1]):
            rows.append((item[0],True,item[1]) if isinstance(item,tuple) else (item,False,None))
if len(rows)!=17:raise ValueError('contrats')
out['contrats']=score(rows)
for lang,head in [('fr','Index de lecture du Coran'),('en','Reading index for Quran'),('ar','فهرس قراءة القرآن')]:
    out[lang]=score((f'{head} {ch}:{verses[-1]+offset}.',bool(offset),'P-097') for ch,verses in index.items() for offset in (0,1))
print(json.dumps(out,sort_keys=True,indent=2))

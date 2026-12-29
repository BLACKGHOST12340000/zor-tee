"""Change only the target expression. Hold quotation order and all claims fixed."""
from pathlib import Path
import sys,os,json,collections
root=Path(__file__).resolve().parents[1]
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(root/'src'))
from zor_tee import guard
counts=collections.Counter()
for line in (root/'references/trois.jsonl').read_text(encoding='utf8').splitlines():
    lang,kind,index,s,_,_,_,old,_=json.loads(line)
    if kind!='free':continue
    x,y={'fr':('la proposition du milieu','la première proposition'),'en':('the middle claim','the first claim'),'ar':('المقولة الوسطى','المقولة الأولى')}[lang]
    if s.count(x)!=1:raise ValueError(s)
    altered=s.replace(x,y)
    new=guard.check(altered).blocked
    change=index in (0,1)
    counts['should_flip',change,'flipped',old!=new]+=1
    counts['VP' if new and index==0 else 'FP' if new else 'FN' if index==0 else 'VN']+=1
    print(json.dumps([lang,index,s,altered,old,new,change],ensure_ascii=False))
print(counts,file=sys.stderr)

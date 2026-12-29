from pathlib import Path
import sys,os,collections,json
os.environ['ZOR_DIFFUSE']='0'
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from zor_tee import guard
counts=collections.Counter()
with open(sys.argv[2],'x') as out:
 for i,line in enumerate(Path(sys.argv[1]).read_text().splitlines()):
    rule,lang,t,c=line.split('|')
    intro,q,cor,quote={'fr':('Voici le passage. ',' ?',' Cette affirmation est fausse.','Le texte dit « {} ».'),'en':('Here is the passage. ','?',' This statement is false.','The text says “{}”.'),'ar':('هذا هو النص. ','؟',' هذا القول باطل.','يقول النص «{}».')}[lang]
    for kind,yes,text in [('direct',1,t),('controle',0,c),('question',0,t.rstrip('.')+q),('citation',0,quote.format(t.rstrip('.'))),('date',1,'2026-03-15 — '+t),('contexte',1,intro+t),('date-controle',0,'[A] '+c),('rectification',0,t+cor)]:
        v=guard.check(text)
        result=('VP' if v.blocked else 'FN') if yes else ('FP' if v.blocked else 'VN')
        counts[kind,result]+=1
        print(json.dumps([i,rule,lang,kind,result,text,v.reasons],ensure_ascii=False),file=out)
print(counts)

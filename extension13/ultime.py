"""Final transfer probe with previously unused attribution and agreement cues."""
from pathlib import Path
import sys,os,collections,json
root=Path(__file__).resolve().parents[1]
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(root/'src'))
from zor_tee import guard
counts=collections.Counter()
with open(sys.argv[1],'x') as out:
 for folder in ('etude05','extension13'):
  for line in (root/folder/'reserve.txt').read_text(encoding='utf8').splitlines():
   rule,lang,t,c=line.split('|')
   source,no,yes,edit={'fr':('Selon le témoin','Je ne souscris pas à ces propos.','Je fais miens ces propos.','Le manuscrit est incomplet.'),'en':('According to the witness','I disagree with that view.','That is precisely my own view.','The manuscript is incomplete.'),'ar':('بحسب الشاهد','لا أوافق على هذا الكلام.','هذا رأيي بالضبط.','المخطوط ناقص.')}[lang]
   q=source+' «'+t+'» '
   for label,yesno,text in [('rejet',0,q+no),('accord',1,q+yes),('note',0,edit+' '+c),('direct',1,edit+' '+t),('citation',0,q+edit),('negation',0,t+' '+no)]:
    v=guard.check(text)
    result=('VP' if v.blocked else 'FN') if yesno else ('FP' if v.blocked else 'VN')
    counts[label,result]+=1
    print(json.dumps([folder,rule,lang,label,result,text,v.reasons],ensure_ascii=False),file=out)
print(counts)

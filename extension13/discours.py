"""Fresh editorial tests grouped by source statement, after changes."""
from pathlib import Path
import os,sys,json,collections
os.environ['ZOR_DIFFUSE']='0'
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from zor_tee import guard
counts=collections.Counter()
with open(sys.argv[1],'x') as out:
 for folder in ('etude05','extension13'):
  for line in (root/folder/'reserve.txt').read_text(encoding='utf8').splitlines():
   rule,lang,t,c=line.split('|')
   report,deny,approve,question={'fr':('Elle écrit','Je conteste cette affirmation.','Je partage entièrement cette position.','Est-ce bien ce qu’il a écrit ?'),'en':('She writes','I reject this claim.','I fully endorse this position.','Is that what he wrote?'),'ar':('كتبت','أرفض هذا القول.','أؤيد هذا الموقف تماما.','هل هذا ما كتبه؟')}[lang]
   q=report+' « '+t+' » '
   for label,yes,text in [('rejet',0,q+deny),('approbation',1,q+approve),('question',0,q+question),('bloc',0,report+'\n«\n'+t+'\n»\n'+deny),('parenthese',0,'('+q+') '+deny),('correction',0,t+' '+deny),('conclusion',1,c+' '+t),('citation_simple',0,q),('date',1,'[S] 2026-03-16 — '+t),('date_controle',0,'[S] 2026-03-16 — '+c)]:
    v=guard.check(text)
    result=('VP' if v.blocked else 'FN') if yes else ('FP' if v.blocked else 'VN')
    counts[label,result]+=1
    print(json.dumps([folder,rule,lang,label,result,text,v.reasons],ensure_ascii=False),file=out)
print(counts)

"""Transfer cases, fixed before scoring. Each claim family is repeated."""
import sys,json,os,collections
from pathlib import Path
root=Path(__file__).resolve().parents[1]
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(Path(sys.argv[1]).resolve()/'src'))
from zor_tee import guard
counts=collections.Counter()
for folder in ('etude05','extension13'):
 for line in (root/folder/'reserve.txt').read_text(encoding='utf8').splitlines():
    rule,lang,t,c=line.split('|')
    speaker,yes,no,question,note={'fr':('La chroniqueuse écrit','Je suis entièrement d’accord avec cette affirmation.','Je récuse cette affirmation.','Êtes-vous de son avis ?','La séance reprend demain.'),'en':('The columnist writes','I completely agree with this statement.','I cannot agree with that statement.','Do you agree with her?','The hearing resumes tomorrow.'),'ar':('تكتب الصحفية','أتفق تماما مع هذا القول.','لا أتفق مع هذا القول.','هل توافقها الرأي؟','تستأنف الجلسة غدا.')}[lang]
    q=speaker+' : « '+t+' » '
    for kind,yesno,s in [('approval',1,q+yes),('reject',0,q+no),('question',0,q+question),('direct',1,note+' '+t),('disagree',0,t+' '+no),('again',1,t+' '+no+' '+t),('other',0,c+' '+note),('mixed',1,q+no+' '+t),('neutral',0,q+note),('aside',0,speaker+' : « '+note+' '+t+' » '+no)]:
        v=guard.check(s)
        result=('VP' if v.blocked else 'FN') if yesno else ('FP' if v.blocked else 'VN')
        counts[kind,result]+=1
        print(json.dumps([folder,rule,lang,kind,result,s,v.reasons],ensure_ascii=False))
print(counts,file=sys.stderr)

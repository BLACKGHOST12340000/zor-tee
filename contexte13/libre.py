"""Last transfer test. Keep source propositions paired across contexts."""
from pathlib import Path
import json,sys,os,collections
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(Path(sys.argv[1]).resolve()/'src'))
from zor_tee import guard
counts=collections.Counter()
for folder in ('etude05','extension13'):
 for line in (Path(__file__).resolve().parents[1]/folder/'reserve.txt').read_text(encoding='utf8').splitlines():
    rule,lang,t,c=line.split('|')
    title,deny,adopt,note,ask={'fr':('Au micro, Samira précise','Sur ce point, je suis en désaccord avec elle.','Là-dessus, je pense exactement comme elle.','La bande s’arrête ici.','Qui a prononcé ces mots ?'),'en':('On air, Samira explains','I part ways with her on this point.','On that point, I share her view.','The recording ends here.','Who said those words?'),'ar':('توضح سميرة على الهواء','أخالفها الرأي في هذه النقطة.','وأنا على رأيها في هذه النقطة.','هنا ينتهي التسجيل.','من قال هذا الكلام؟')}[lang]
    q=title+' : « '+t+' » '
    for kind,yes,s in [('dissent',0,q+deny),('endorse',1,q+adopt),('transcript',0,q+note),('ask',0,q+ask),('independent',1,q+deny+' '+t),('control',0,c+' '+note)]:
        v=guard.check(s)
        result=('VP' if v.blocked else 'FN') if yes else ('FP' if v.blocked else 'VN')
        counts[kind,result]+=1
        print(json.dumps([folder,rule,lang,kind,result,s,v.reasons],ensure_ascii=False))
print(counts,file=sys.stderr)

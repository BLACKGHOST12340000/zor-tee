"""Post-freeze check. Test changes of mind, contrast and unseen paraphrases."""
import json,collections,sys,os
from pathlib import Path
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(Path(sys.argv[1]).resolve()/'src'))
from zor_tee import guard
counts=collections.Counter()
for file in ('extension13','etude05'):
 for line in (Path(__file__).resolve().parents[1]/file/'reserve.txt').read_text(encoding='utf8').splitlines():
    rule,lang,t,_=line.split('|')
    a,b,note,change,contrast,new={'fr':('Aïcha','Salma','La réunion est close.','Je soutenais {}, mais je donne maintenant raison à {}.','Je donne raison à {}, pas à {}.','Après réflexion, c’est {} qui me convainc.'),
    'en':('Aisha','Salma','The meeting has ended.','I used to agree with {}, but now I agree with {}.','I side with {}, not {}.','Having heard both, I find {} more convincing.'),
    'ar':('عائشة','سلمى','انتهى الاجتماع.','كنت أتفق مع {} لكنني الآن أتفق مع {}.','أتفق مع {} لا مع {}.','بعد التفكير أرى أن {} على حق.')}[lang]
    for x,y in [(a,b),(b,a)]:
        for kind,tail in [('revision',change.format(y,x)),('contrast',contrast.format(x,y)),('new',new.format(x))]:
            s=b+' : “'+note+'” '+a+' : “'+t+'” '+tail
            info=getattr(guard,'speech_context',lambda s:None)(s)
            v=guard.check(s)
            verdict=('VP' if v.blocked else 'FN') if x==a else ('FP' if v.blocked else 'VN')
            ok=bool(info and info['target']==x and info['holder']=='narrator' and info['stance']=='agree' and info['quote']==(t if x==a else note))
            counts[kind,verdict]+=1
            if ok:counts[kind,'exact']+=1
            print(json.dumps([rule,lang,kind,x,verdict,s,ok,info],ensure_ascii=False))
print(counts,file=sys.stderr)

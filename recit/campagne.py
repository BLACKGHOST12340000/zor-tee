"""Nested claims and stance ownership. Predefined contexts, same claims in both runs."""
import json,sys,os,collections
from pathlib import Path
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(Path(sys.argv[1]).resolve()/'src'))
from zor_tee import guard
c=collections.Counter()
for folder in ('etude05','extension13'):
 for line in (Path(__file__).resolve().parents[1]/folder/'reserve.txt').read_text(encoding='utf8').splitlines():
    rule,lang,t,_=line.split('|')
    a,b,d,yes,no,maybe,change,unseen={
    'fr':('Sara','Nadia','Lou','Je partage l’avis de {}.','Je ne partage pas l’avis de {}.','Je suis de son avis.','Je ne partageais pas l’avis de {}, mais je le partage maintenant.','Sur le fond, {} a fini par me rallier à sa thèse.'),
    'en':('Sara','Ines','Lou','I agree with {}.','I disagree with {}.','I agree with her.','I disagreed with {} before, but now I agree.','On the merits, {} has won me over.'),
    'ar':('سارة','إيناس','نور','أتفق مع {}.','لا أتفق مع {}.','أتفق معها.','كنت أخالف {} لكنني الآن أتفق معها.','في النهاية أقنعتني {} بحجتها.')}[lang]
    for depth in (2,3):
        path=[a,b] if depth==2 else [d,a,b]
        for kind,inside,tail,stance,block in [
            ('inner',yes.format(b),'','reported',False),
            ('dissent',yes.format(b),no.format(b),'reject',False),
            ('adopt',no.format(b),yes.format(b),'agree',True),
            ('ambiguous',yes.format(b),maybe,'unknown',None),
            ('revision',no.format(b),change.format(b),'agree',True),
            ('relay',no.format(b),yes.format(a),'unknown',None),
            ('transfer',no.format(b),unseen.format(b),'agree',True)]:
            s=a+' : « '+b+' : “'+t+'” '+inside+' »'
            if depth==3:s=d+' : « '+s+' »'
            s=(s+' '+tail).strip()
            v=guard.check(s)
            info=guard.speech_context(s) or {}
            ok=(info.get('path')==path and info.get('quote')==t and info.get('stance')==stance and
                info.get('inner_holder')==a and info.get('inner_stance')==('agree' if inside==yes.format(b) else 'reject') and
                info.get('holder')==('narrator' if stance in ('agree','reject') else a if stance=='reported' else None))
            r=('VP' if v.blocked else 'FN') if block else ('FP' if v.blocked else 'VN') if block==False else 'NA'
            c[kind,r]+=1
            if ok:c[kind,'exact']+=1
            print(json.dumps([lang,depth,kind,s,r,ok,v.blocked,info],ensure_ascii=False))
print(c,file=sys.stderr)

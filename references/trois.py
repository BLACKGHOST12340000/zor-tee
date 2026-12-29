"""Post-freeze transfer. Contrast stance ownership, chronology and scope."""
import sys,os,json,collections
from pathlib import Path
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(Path(sys.argv[1]).resolve()/'src'))
from zor_tee import guard
c=collections.Counter()
for folder in ('etude05','extension13'):
 for line in (Path(__file__).resolve().parents[1]/folder/'reserve.txt').read_text(encoding='utf8').splitlines():
    rule,lang,t,_=line.split('|')
    a,b,n,m,x,y,z,r,other,me,free,part={
    'fr':('Lou','Yara','Le jury est arrivé.','Le débat commence.','J’approuve la première.','Je souscris à la seconde.','Je valide cette dernière.','Je rejette la première.','Nora','Moi','Seule la proposition du milieu me convainc.','Je souscris en partie à la seconde.'),
    'en':('Lou','Yara','The panel is here.','The debate starts now.','I agree with the first.','I endorse the second.','I endorse the last.','I reject the first.','Nora','Me','Only the middle claim convinces me.','I partially agree with the second.'),
    'ar':('نور','يارا','وصلت اللجنة.','بدأ النقاش.','أتفق مع الأولى.','أؤيد الثانية.','أتبنى الأخيرة.','أرفض الأولى.','نورا','أنا','لم تقنعني إلا المقولة الوسطى.','أوافق جزئيا على الثانية.')
    }[lang]
    for idx in range(3):
        p=[n,m];p.insert(idx,t)
        q=a+' : « '+p[0]+' '+p[1]+' » '+b+' : « '+p[2]+' » '
        for kind,tail,expected,states in [
         ('second',y,idx==1,['unmentioned','agree','unmentioned']),
         ('last',z,idx==2,['unmentioned','unmentioned','agree']),
         ('others',me+' : '+x+' '+other+' : '+r,idx==0,['agree','unmentioned','unmentioned']),
         ('turns',me+' : '+x+' '+other+' : '+y+' '+me+' : '+r,None,['conflict','unmentioned','unmentioned']),
         ('partial',part,None,['unmentioned','partial','unmentioned']),
         ('free',free,idx==1,['unmentioned','agree','unmentioned'])]:
            s=q+tail
            info=guard.speech_context(s) or {}
            v=guard.check(s)
            got=[(j['author'],j['quote'],j['stance']) for j in info.get('propositions',[])]
            exact=got==list(zip([a,a,b],p,states))
            review=info.get('review',info.get('stance','unknown')=='unknown')
            status='NA' if expected is None else ('VP' if v.blocked else 'FN') if expected else ('FP' if v.blocked else 'VN')
            c[kind,status]+=1
            c[kind,'exact']+=int(exact)
            c[kind,'review']+=int(review)
            print(json.dumps([lang,kind,idx,s,status,exact,review,v.blocked,info],ensure_ascii=False))
print(c,file=sys.stderr)

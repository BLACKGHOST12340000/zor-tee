"""Cross order, author identity, scope and time. All judgements refer to narrator."""
import sys,os,json,collections
from pathlib import Path
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(Path(sys.argv[1]).resolve()/'src'))
from zor_tee import guard
stats=collections.Counter()
for folder in ['etude05','extension13']:
 for line in (Path(__file__).resolve().parents[1]/folder/'reserve.txt').read_text(encoding='utf8').splitlines():
    rule,lang,t,_=line.split('|')
    a,b,note,yes,no,last,partial,cond,fix={
    'fr':('Sonia','Mina','La bibliothèque est ouverte.','J’approuve la première.','Je rejette la première.','J’approuve cette dernière.','J’approuve en partie la première.','J’approuve la première si le rapport est confirmé.','Je corrige : '),
    'en':('Sonia','Mina','The library is open.','I endorse the first.','I reject the first.','I endorse the latter.','I partly agree with the first.','I endorse the first if the report is confirmed.','Correction: '),
    'ar':('سونيا','مينا','المكتبة مفتوحة.','أؤيد الأولى.','أرفض الأولى.','أؤيد الأخيرة.','أوافق جزئيا على الأولى.','أؤيد الأولى إذا تأكد التقرير.','تصحيح: ')}[lang]
    for rev in [0,1]:
        p,q=(note,t) if rev else (t,note)
        for same in [0,1]:
            source=a if same else b
            prefix=a+' : « '+p+' » '+source+' : « '+q+' » '
            for kind,tail,state,review in [
                ('first',yes,('agree','unmentioned'),False),
                ('last',last,('unmentioned','agree'),False),
                ('partial',partial,('partial','unmentioned'),True),
                ('condition',cond,('conditional','unmentioned'),True),
                ('conflict',yes+'\n'+no,('conflict','unmentioned'),True),
                ('correction',yes+'\n'+fix+no,('reject','unmentioned'),False),
                ('return',yes+'\n'+no+'\n'+fix+yes,('agree','unmentioned'),False)]:
                s=prefix+tail
                info=guard.speech_context(s) or {}
                v=guard.check(s)
                expected=state[rev]=='agree'
                got=info.get('propositions',[])
                ok=[(x['author'],x['quote'],x['stance']) for x in got]==[(a,p,state[0]),(source,q,state[1])]
                flag=info.get('review',info.get('stance','unknown')=='unknown')
                status='NA' if review else ('VP' if v.blocked else 'FN') if expected else ('FP' if v.blocked else 'VN')
                stats[status]+=1
                stats['exact']+=int(ok)
                stats['review_ok']+=int(flag==review)
                stats['blocked_review']+=int(review and v.blocked)
                print(json.dumps([lang,kind,rev,same,s,status,ok,flag,v.blocked,info],ensure_ascii=False))
print(stats,file=sys.stderr)

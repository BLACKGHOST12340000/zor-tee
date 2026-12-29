"""Paired speech attribution. Run on a chosen checkout."""
from pathlib import Path
import sys,os,collections,json
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(Path(sys.argv[1]).resolve()/'src'))
from zor_tee import guard as g
root=Path(__file__).resolve().parents[1]
count=collections.Counter()
for folder in ('etude05','extension13'):
 for line in (root/folder/'reserve.txt').read_text(encoding='utf8').splitlines():
    rule,lang,t,c=line.split('|')
    a,b,note,assent,reject,pronoun,third={
    'fr':('Maya','Lina','Le dossier est prêt.','Je partage l’avis de {}.','Je ne partage pas l’avis de {}.','Je suis de son avis.','Nora partage l’avis de {}.'),
    'en':('Maya','Lina','The file is ready.','I agree with {}.','I disagree with {}.','I agree with her.','Nora agrees with {}.'),
    'ar':('مايا','لينا','الملف جاهز.','أتفق مع {}.','لا أتفق مع {}.','أتفق معها.','تتفق نورا مع {}.')}[lang]
    for reverse in [False,True]:
        pair=[a+' : « '+t+' »',b+' : « '+note+' »']
        if reverse:pair.reverse()
        for kind,suffix,target,stance,block in [('yes',assent.format(a),a,'agree',True),('other',assent.format(b),b,'agree',False),('no',reject.format(a),a,'reject',False),('unclear',pronoun,None,'unknown',None),('third',third.format(a),a,'reported',False)]:
            s=' '.join(pair+[suffix])
            v=g.check(s)
            info=getattr(g,'speech_context',lambda s:None)(s)
            expected=t if target==a else note if target==b else None
            correct=bool(info and (info['target'],info['stance'],info['claim'])==(target,stance,expected))
            r=('VP' if v.blocked else 'FN') if block else ('FP' if v.blocked else 'VN') if block==False else 'unknown'
            count[kind,r]+=1
            if correct:count['exact']+=1
            print(json.dumps([rule,lang,reverse,kind,r,s,correct,info,v.blocked],ensure_ascii=False))
print(count,file=sys.stderr)

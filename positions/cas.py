"""Paired bilingual-order stress test for target and stance binding."""
import os,sys,json,collections
from pathlib import Path
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(Path(sys.argv[1]).resolve()/'src'))
from zor_tee import guard
counts=collections.Counter()
for folder in ['extension13','etude05']:
 for line in (Path(__file__).resolve().parents[1]/folder/'reserve.txt').read_text(encoding='utf8').splitlines():
    rule,lang,t,_=line.split('|')
    a,b,note,agree,no,wait,weak,free={
      'fr':('Dina','Lise','Les archives sont ouvertes.','Je partage l’avis de {}.','Je rejette la position de {}.','Je réserve mon jugement sur ce que dit {}.','{} ne m’a pas convaincue.','Je me range finalement du côté de {}.'),
      'en':('Dina','Lise','The archives are open.','I agree with {}.','I reject the position of {}.','I reserve judgment on what {} says.','{} has not won me over.','I have come around to {}’s point of view.'),
      'ar':('دينا','ليلى','الأرشيف مفتوح.','أتفق مع {}.','أرفض موقف {}.','أتحفظ على ما تقوله {}.','لم تقنعني {}.','صرت أتبنى رأي {}.')
    }[lang]
    for reverse in [False,True]:
        speakers=[a+' : « '+t+' »',b+' : « '+note+' »']
        if reverse:speakers.reverse()
        for kind,x,y,s1,s2 in [
            ('support',agree,no,'agree','reject'),('reject',no,agree,'reject','agree'),
            ('withhold',wait,agree,'suspend','agree'),('unpersuaded',weak,agree,'unconvinced','agree'),
            ('both',agree,agree,'agree','agree'),('indirect',free,wait,'agree','suspend')]:
            clauses=[x.format(a),y.format(b)]
            if kind in ('reject','support','withhold'):clauses.reverse()
            s=' '.join(speakers+clauses)
            info=guard.speech_context(s) or {}
            v=guard.check(s)
            ok=info.get('positions')=={a:s1,b:s2} and info.get('quotes')=={a:t,b:note} and info['holder']=='narrator'
            label=('VP' if v.blocked else 'FN') if s1=='agree' else ('FP' if v.blocked else 'VN')
            counts[label]+=1
            counts['attribution']+=int(ok)
            print(json.dumps([lang,rule,kind,s,label,ok,info],ensure_ascii=False))
print(counts,file=sys.stderr)

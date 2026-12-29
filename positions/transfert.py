"""Unseen combinations after rule freeze. Keep ordinals separate from names."""
import os,sys,collections,json
from pathlib import Path
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(Path(sys.argv[1]).resolve()/'src'))
from zor_tee import guard
c=collections.Counter()
for f in ['etude05','extension13']:
 for line in (Path(__file__).resolve().parents[1]/f/'reserve.txt').read_text(encoding='utf8').splitlines():
    rule,lang,t,_=line.split('|')
    a,b,note,support,wait,ordinal,fluid={
      'fr':('Rita','Maëlle','Le train est arrivé.','Je partage l’avis de {}.','Je réserve mon jugement sur ce que dit {}.','Je souscris à la première affirmation et je laisse la seconde en suspens.','Sur ce point, {} a mon soutien. Je préfère ne pas me prononcer sur ce que dit {}.'),
      'en':('Rita','Mae','The train has arrived.','I agree with {}.','I reserve judgment on what {} says.','I endorse the first statement and reserve judgment on the second.','On this point I stand with {}. I have yet to make up my mind about what {} says.'),
      'ar':('ريتا','مي','وصل القطار.','أتفق مع {}.','أتحفظ على ما تقوله {}.','أتبنى المقولة الأولى وأؤجل الحكم على الثانية.','في هذه المسألة أساند {}. لم أحسم موقفي من كلام {} بعد.')
    }[lang]
    for rev in [0,1]:
        turns=[a+' : “'+t+'”',b+' : “'+note+'”']
        if rev:turns.reverse()
        x,y=(b,a) if rev else (a,b)
        for kind,tail in [('named',wait.format(y)+' '+support.format(x)),('ordinal',ordinal),('free',fluid.format(x,y))]:
            s=' '.join(turns+[tail])
            ctx=guard.speech_context(s) or {}
            v=guard.check(s)
            r=('FP' if v.blocked else 'VN') if rev else ('VP' if v.blocked else 'FN')
            correct=ctx.get('positions')=={x:'agree',y:'suspend'}
            c[kind,r]+=1
            c[kind,'exact']+=int(correct)
            c[kind,'review']+=int(ctx.get('stance','unknown')=='unknown')
            print(json.dumps([lang,rule,kind,s,r,correct,ctx],ensure_ascii=False))
print(c,file=sys.stderr)

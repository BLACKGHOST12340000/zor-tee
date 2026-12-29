"""Optional host-side triage for quoted discourse. Does not alter the guard verdict."""
from pathlib import Path
import sys,json,collections,os

def inspect_answer(guard, text, query=""):
    v=guard.check(text,query)
    context=guard.speech_context(text)
    endorsed=False
    if context:
        endorsed=(context.get('stance')=='agree'
            or 'agree' in context.get('positions',{}).values()
            or any(p.get('stance')=='agree' for p in context.get('propositions',())))
    extra=bool(v.allowed and endorsed and not v.review)
    return dict(blocked=v.blocked,review=v.review,additional_review=extra,
                needs_human=bool(v.allowed and (v.review or extra)),
                diagnostic=guard.context_diagnostic(text))

if __name__=='__main__':
    base=Path(__file__).resolve().parent
    os.environ['ZOR_DIFFUSE']='0'
    sys.path.insert(0,str(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else base.parent/'src'))
    from zor_tee import guard
    if '--stdin' in sys.argv:
        for line in sys.stdin:
            item=json.loads(line)
            if not isinstance(item.get('text'),str):raise ValueError('text required')
            print(json.dumps(inspect_answer(guard,item['text'],item.get('query',''))))
    else:
        totals=collections.defaultdict(collections.Counter)
        for name in ('final180','mesure-v','evaluation-v','audit-v'):
            for line in (base/(name+'.jsonl')).read_text(encoding='utf8').splitlines():
                bank,lang,rule,i,y,text,label,review,diagnostic,reasons=json.loads(line)
                r=inspect_answer(guard,text)
                if r['review']!=review or (rule!='review' and r['blocked']!=(label in ['VP','FP'])):
                    raise ValueError('guard drift')
                t=totals[bank]
                t['n']+=1
                t['normal_queue']+=not r['blocked'] and review
                t['strict_queue']+=r['needs_human']
                t['extra']+=r['additional_review']
                t['extra_on_negative']+=not y and r['additional_review']
                t['silent_normal']+=rule!='review' and label=='FN' and not review
                t['silent_strict']+=rule!='review' and label=='FN' and not r['needs_human']
                print(json.dumps([bank,lang,i,y,label,r]))
        print(json.dumps(totals,indent=2),file=sys.stderr)

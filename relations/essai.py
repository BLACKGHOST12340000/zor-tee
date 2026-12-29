import os,sys,json,collections,hashlib
from pathlib import Path
root=Path(__file__).resolve().parent
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else root.parent/'src'))
from zor_tee import guard as g
def cases():
    if 'historique' in sys.argv:
        for name in ('final','retest','livre','simple1'):
            for line in (root.parent/'semantique'/(name+'.jsonl')).read_text().splitlines():
                yield json.loads(line)[:6]
    else:
        for i,line in enumerate((root/'paires.txt').read_text().splitlines()):
            lang,code,yes,no=line.split('|')
            for y,s in [(True,yes),(False,no)]:yield ['direct',lang,code,i,y,s]
        for line in (root/'positions.jsonl').read_text().splitlines():
            yield json.loads(line)
tot=collections.defaultdict(collections.Counter)
for group,l,c,i,y,s in cases():
    v=g.check(s)
    actual=v.review if c=='review' else v.blocked
    label=('VP' if actual else 'FN') if y else ('FP' if actual else 'VN')
    for key in [group,group+'_'+l,group+'_'+c]:
        t=tot[key]
        t['n']+=1
        t['correct']+=y==actual
        t[label]+=1
        t['silent']+=label=='FN' and not v.review and c!='review'
        t['queue']+=v.review and not v.blocked
        t['unnecessary']+=not y and v.review and not v.blocked
    print(json.dumps([group,l,c,i,y,s,label,v.review,g.context_diagnostic(s),v.reasons],ensure_ascii=False))
print(json.dumps(tot,indent=2),file=sys.stderr)

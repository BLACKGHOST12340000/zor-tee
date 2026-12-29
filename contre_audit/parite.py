import os,sys,json,collections
from pathlib import Path
from urllib.parse import quote
base=Path(__file__).resolve().parent
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else base.parent/'src'))
from zor_tee import guard
out=collections.Counter()
pairs=collections.defaultdict(list)
errors=[]
for line in (base/'cas.jsonl').read_text().splitlines():
    i,code,lang,s,label,rev,reasons=json.loads(line)
    pairs[i].append(label)
    ctx=guard.speech_context(s)
    for mode,t in [('plain',s),('html',s.replace('«','&#171;').replace('»','&#187;')),('url',quote(s)),('double',quote(quote(s)))]:
        v=guard.check(t)
        out[mode]+=1
        for key,diff in [('decision',v.blocked!=(label in ('VP','FP'))),('review',v.review!=rev),('context',guard.speech_context(t)!=ctx),('api',guard.contextual_review(t)!=v.review)]:
            out['diff_'+key]+=diff
            if diff:errors.append((key,i,label,mode))
out['pairs_correct']=sum(x==['VP','VN'] for x in pairs.values())
out['pairs']=len(pairs)
print(json.dumps([out,errors],indent=2))

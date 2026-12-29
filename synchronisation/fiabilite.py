"""Recompute guard accuracy and interface agreement without model calls."""
from pathlib import Path
import sys,os,json,collections,dataclasses
root=Path(__file__).resolve().parents[1]
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else root/'src'))
from zor_tee import guard,unified_anchor,terrain_chat
def lines(f):
    return [json.loads(s) for s in (root/f).read_text(encoding='utf8').splitlines()]
def samples():
    content=(root/'etude03/paires.txt').read_text(encoding='utf8').splitlines()
    for i in range(0,len(content),4):
        for j,lang in enumerate(('fr','en','ar')):
            for flag,s in enumerate(content[i+j+1].split('|')):
                yield 'general',lang,s,bool(flag)
    for lang,rule,kind,s,status,*_ in lines('references/t1.jsonl'):
        yield 'transfer',lang,s,status in ('VP','FN')
    for lang,idx,s,changed,*_ in lines('references/paires.jsonl'):
        yield 'middle',lang,s,idx==1
        yield 'first',lang,changed,idx==0
    for lang,kind,rev,same,s,status,*_ in lines('references/apres.jsonl'):
        if status=='NA':yield 'review',lang,s,None
def main():
    totals=collections.defaultdict(collections.Counter)
    parity=collections.Counter()
    all_cases=list(samples())
    for start in range(0,len(all_cases),64):
        cases=all_cases[start:start+64]
        batch=guard.check_many([dict(response=s,query='') for _,_,s,_ in cases])
        if len(cases)!=len(batch):raise ValueError('batch length')
        for (group,lang,s,flag),v in zip(cases,batch):
            if guard.check(s)!=v:raise ValueError('batch disagreement')
            payload=unified_anchor.guard_tool_payload(s)
            if (v.allowed,v.blocked,v.review)!=(payload['allowed'],payload['blocked'],payload['review']):
                raise ValueError('host disagreement')
            parity['checks']+=1
            k='NA' if flag is None else ('VP' if v.blocked else 'FN') if flag else ('FP' if v.blocked else 'VN')
            for name in [group,group+'-'+lang]:
                totals[name][k]+=1
                totals[name]['review']+=int(v.review)
                totals[name]['errors_with_review']+=int(v.review and k in ('FP','FN'))
                totals[name]['n']+=1
    print(json.dumps(dict(totals=totals,interfaces=parity),sort_keys=True,indent=2))
if __name__=='__main__':main()

"""Recompute trial decisions from records without fitting or importing sklearn."""
from pathlib import Path
import sys,math,json,collections,statistics as st
sys.path.insert(0,str(Path(__file__).resolve().parent))
from protocole import *
def audit(root):
    def read(name):return json.loads((root/name).read_text(encoding='utf8'))
    plan=read('cpu/plan.json')
    frozen=read('cpu/choix.json')
    results=read('cpu/resultats.json')
    identities=read('cpu/identites.json')
    keys=sorted(frozen)
    check(len(keys)==6 and len({v['weight_id'] for v in identities.values()})==6,'models')
    split=plan['split']
    check(len(set(map(tuple,sum(split.values(),[]))))==225,'split')
    truth={q['id']:'YNU'.index(q['expected'][0]) for phase in ('selection','reserve')
           for i,s in enumerate(split[phase]) for q in task(plan['seed'],phase,i,s)}
    rows=collections.defaultdict(dict)
    for line in (root/'cpu/mesures.jsonl').read_text(encoding='utf8').splitlines():
        v=json.loads(line);p=v['prob'];i=v['id']
        check(len(p)==3 and min(p)>=0 and abs(sum(p)-1)<1e-10,'p')
        best=p.index(max(p))
        check(v['label']==best and v['correct']==(truth[i]==best),'label')
        q=100-50*sum((z-int(k==truth[i]))**2 for k,z in enumerate(p))
        check(abs(v['score']-q)<1e-9 and v['ms']>0,'score')
        table=rows[v['engine'],v['phase'],v['temp']]
        check(i not in table,'duplicate')
        table[i]=v
    check(sum(map(len,rows.values()))==13824,'size')
    def avg_diff(left,right):
        check(left.keys()==right.keys() and len(left)==360,'unpaired')
        return dict(changed=sum(left[i]['label']!=right[i]['label'] for i in left),
            tv=st.mean(.5*sum(abs(x-y) for x,y in zip(left[i]['prob'],right[i]['prob'])) for i in left))
    changes={}
    for k in keys:
        for t in plan['temps']:
            s=rows[k,'selection',t]
            check(len(s)==144 and abs(st.mean(r['score'] for r in s.values())-frozen[k]['scores'][str(t)])<1e-9,'selection')
        candidate=frozen[k]['candidate']
        check(candidate==max(plan['temps'][1:],key=lambda t:frozen[k]['scores'][str(t)]),'choice')
        for phase in ('reserve','shift'):
            b=rows[k,phase,1.]
            a=rows[k,phase,candidate]
            check(avg_diff(a,b)['changed']==0,'temperature rank')
            fam=collections.defaultdict(list)
            for i,v in b.items():fam[i.rsplit('-',1)[0]].append(a[i]['score']-v['score'])
            check(len(fam)==120 and all(len(z)==3 for z in fam.values()),'families')
            d=[st.mean(z) for z in fam.values()]
            for n,h in zip(plan['looks'],results[k][phase]['history'],strict=True):
                check(h==verdict(d[:n],plan['alpha'],plan['min_delta']),'decision')
    for phase in ('reserve','shift'):
        changes[phase]={}
        for k in keys:
            ref=k.split('-')[0]+'-64'
            comp=avg_diff(rows[k,phase,1.],rows[ref,phase,1.])
            check(comp['changed']==results[k][phase]['weight_flips'],'weight')
            changes[phase][k]=comp
        changes[phase]['logit_to_mlp']=avg_diff(rows['logit-64',phase,1.],rows['mlp-64',phase,1.])
    reps=read('repetitions.json')
    counts=collections.Counter();uses=collections.Counter();spent=0
    for seed,engines in reps.items():
        check(sorted(engines)==keys,'engine list')
        for k,r in engines.items():
            n=r['n']
            check(n in (0,40,80,120) and n==40*len(r['history']),'budget')
            for j,h in enumerate(r['history'],1):
                check(h['n']==j*40 and h['ties']+h['losses']+h['wins']==j*40 and h['p']==m.tail(h['wins'],h['losses']),'counts')
            if r['reason']=='futility':
                h=r['history'][-1]
                check(m.tail(h['wins']+120-n,h['losses'])>h['alpha'],'stop')
            spent+=n;counts[r['reason']]+=1;uses[n]+=1
    check(len(reps)==60,'number of repetitions')
    return dict(changes=changes,counts=counts,uses=uses,spent=spent,max_groups=120*sum(counts.values()))
if __name__=='__main__':print(json.dumps(audit(Path(__file__).resolve().parent/'preuves'),indent=2,sort_keys=True))

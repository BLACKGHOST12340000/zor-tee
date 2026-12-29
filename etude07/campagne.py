"""Simulations, not measured latencies, token counts or model rankings."""
import sys,random,json,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import calibration as c
from precision_requise import satisfies
import ancrage as a
PROFILES={'base':(1,1),'express':(.29,.45),'refus':(.7,.86),'vague':(.51,.68),
          'partiel':(.58,.8),'erreur_source':(.65,.65),'instable':(.66,.8),
          'pic':(.6,.9),'jetons':(.92,.55),'equilibre':(.79,.82),'domine':(.89,.94)}
def sample(seed,profiles=PROFILES,n=60):
    rng=random.Random(seed)
    rows=[]
    for i in range(n):
        intent=['exact','threshold','both'][i%3]
        available=i%5!=0
        value=rng.randint(12,59)
        duration=rng.uniform(870,1150)
        base_tokens=rng.randint(140,200)
        for lang,(units,ops) in a.LEX.items():
            site='Atlas' if seed==1701 else 'Orion' if seed==4261 else 'Lyra'
            day='2026-03-04' if seed==1701 else '2025-11-18'
            text=f'{site} | {day} | '
            def fact(num,i=0,op=0):return f'{text}{ops[op][0]} {num} {units[i]}'
            db={'D1':fact(value),'D2':fact(8,1)} if available else {}
            key=(site,day,0)
            req={key:('threshold',10) if intent=='threshold' else ('exact',None)}
            if intent=='both':req[(*key[:2],1)]=('exact',None)
            for k in profiles:
                speed,tok=PROFILES[k]
                response=fact(value)+' [D1].'
                if k=='vague':response=fact(0,0,1)+' [D1].'
                if k=='erreur_source' and i%11==1:response=fact(value+2)+' [D1].'
                if intent=='both' and k!='partiel':response+='\n'+fact(8,1)+' [D2].'
                if k=='pic' and i%10==1:speed=2.4
                refused=(not available or k=='express' and i%4!=0 or
                         k=='refus' and i%2==0 or k=='instable' and lang=='ar' and i%7==1)
                show=not refused
                faithful=show and all(a.classify(db[r],t,lang)==a.YES for _,_,t,r in a.split(response))
                complete=show and a.covered(response,lang,tuple(req))
                precise=show and satisfies(response,lang,req)
                rows.append(dict(profile=k,family=f'{seed}-{i:03d}',lang=lang,intent=intent,
                  answerable=available,action='kept' if show else 'withheld',
                  ms=round(duration*speed*rng.uniform(.98,1.02),3),tokens=round(base_tokens*tok),
                  faithful=faithful,complete=complete,precise=precise))
    return rows
def write(rows,dest):
    with dest.open('w',encoding='utf8') as f:
        for r in rows:print(json.dumps(r,separators=(',',':'),sort_keys=True),file=f)
def run(dest=None):
    rows=sample(1701)
    report=c.shortlist(rows)
    best=report['finalist']
    if dest:write(rows,dest/'selection.jsonl')
    def reserve(seed):
        block=sample(seed,['base',best])
        if dest:write(block,dest/f'reserve{seed-4260}.jsonl')
        return block
    report['confirmation']=c.confirm(rows,lambda:reserve(4261),lambda:reserve(4262))
    groups=c.index(rows)
    report['diagnostics']={k:c.decision(groups['base'],g,.005)['reasons'] for k,g in groups.items() if k!='base'}
    report['languages']={k:{lang:c.summary({i:v for i,v in group.items() if i[1]==lang}) for lang in c.LANG}
                         for k,group in groups.items()}
    return report
if __name__=='__main__':
    dest=Path(sys.argv[1]) if len(sys.argv)>1 else None
    if dest:dest.mkdir(exist_ok=False)
    print(json.dumps(run(dest),indent=2,sort_keys=True,allow_nan=False))

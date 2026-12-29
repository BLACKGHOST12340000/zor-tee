"""Cross-check by substitution and bounded enumeration for generated cases."""
import json,sys,runpy,random
from collections import Counter
from pathlib import Path
base=Path(__file__).resolve().parent
x=runpy.run_path(str(base/'Mizan-Chat-13.py'))
def check(c):
    if not c:raise RuntimeError('contrôle négatif')
def ok(v,o,n):
    if o=='=':return v==n
    if o=='<':return v<n
    if o=='>':return v>n
    if o=='<=':return v<=n
    if o=='>=':return v>=n
    raise ValueError(o)
def independent(t):
    outcomes=set();refs=set()
    for subject in t['target']:
        values=set()
        # Generated components are centered at 25..75 with offsets <=7.
        for guess in range(0,101):
            assign={subject:guess}
            for _ in range(5):
                for a,o,b in reversed(t['cards']):
                    if o.startswith('@'):
                        if o[1:] in assign:assign[a]=assign[o[1:]]+b
                        elif a in assign:assign[o[1:]]=assign[a]-b
            tests=[]
            for l,(a,o,b) in zip('ABCD',t['cards']):
                if a in assign:
                    refs.add(l)
                    if o[0]!='@':tests.append(ok(assign[a],o,b))
            if not tests:values={'absent'};break
            if all(tests):values.add(ok(guess,t['op'],t['value']))
        outcomes.add('M' if 'absent' in values else 'C' if not values else 'U' if len(values)==2 else 'Y' if True in values else 'N')
    v=next(iter(outcomes)) if len(outcomes)==1 else 'I'
    return v+(''.join(sorted(refs)) if v!='M' else '-')
def validate(stages):
    seen=set()
    for i,stage in enumerate(stages):
        ids={r['id'] for r in stage['rows']}
        if i%2==0:
            check(not seen&ids);seen.update(ids);previous=ids
        else:check(previous==ids)
        for t in stage['rows']:check(independent(t)==x['oracle'](t))
def extra(seed):
    r=random.Random(seed)
    cases=[]
    for i in range(24):
        a,b,c=r.sample('RSTV',3)
        n=r.randint(25,75);d=r.choice([-3,-2,-1,1,2,3])
        cards=[[a,'@'+b,d],[b,'=',n],[c,'>=',n+1],[c,'<=',n]]
        r.shuffle(cards)
        target=[a] if i%3==0 else [c] if i%3==1 else [a,c]
        cases.append(dict(cards=cards,target=target,op=r.choice(x['OPS']),value=n+d+r.randint(-1,1),langs=r.sample([0,1,2],3)+[r.randrange(3),r.randrange(3)],pronoun=i%3))
    r.shuffle(cases)
    return cases
def inverse(seed):
    items=extra(seed)
    for t in items:
        op=t['op']
        if op=='=':
            t['value']+=1
            if independent(t).startswith('N'):t['value']-=2
        else:t['op']={'>':'<=','<':'>=','>=':'<','<=':'>'}[op]
    return items
if __name__=='__main__':
    root=base/'session'
    stages=json.loads((root/'questions.json').read_text())
    check(x['fingerprint'](stages)==(root/'empreinte.txt').read_text())
    if '--questions' in sys.argv:
        for i,t in enumerate(extra(138732),1):print(i,x['render'](t))
        sys.exit()
    answers=[(root/f'lot-{i}.txt').read_text().split() for i in range(1,5)]
    validate(stages)
    check(x['summary'](stages,answers)==json.loads((root/'rapport.json').read_text()))
    print('208',Counter(x['oracle'](t)[0] for s in stages for t in s['rows']))
    additional=(root/'complement.txt').read_text().split()
    check(len(additional)==24)
    total=0
    for i,(t,response) in enumerate(zip(extra(138732),additional),1):
        expected=independent(t);check(x['oracle'](t)==expected)
        if response==expected:total+=1
        else:print(i,response,expected)
    print('Complément',total,24)
    for t,u in zip(extra(138732),inverse(138732)):
        q=independent(t);r=independent(u)
        check(x['oracle'](u)==r)
        check((q[0],r[0]) in [('N','Y'),('C','C'),('I','I')] and q[1:]==r[1:])
    print('OK 24 contrôles inversés, dont 8 positifs')
    for i in range(50):
        validate(x['make'](i))
        for t in extra(i):check(independent(t)==x['oracle'](t))
    print('OK 11600 contrôles supplémentaires')

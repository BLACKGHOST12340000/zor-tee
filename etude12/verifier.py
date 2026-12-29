import sys,json,runpy
from pathlib import Path
base=Path(__file__).resolve().parent
x=runpy.run_path(str(base/'Mizan-Chat-12.py'))
def check(c):
    if not c:raise RuntimeError('validation')
def bounds(token):
    _,op,n=x['parse'](token)
    return {'=':(n,n),'<':(0,n-1),'>':(n+1,100),'<=':(0,n),'>=':(n,100)}[op]
def independent(q):
    cards,query=q.split(' ?')
    i=next(i for i,t in enumerate(cards.split()) if t[0]==query[0])
    a,b=bounds(cards.split()[i]);c,d=bounds(query)
    return ('Y' if c<=a and b<=d else 'N' if b<c or d<a else 'U')+'ABC'[i]
def validate(stages):
    seen=set()
    for i,stage in enumerate(stages):
        ids={idx for idx,q in stage['rows']}
        if i%2==0:
            check(not seen&ids);seen.update(ids);previous=ids
        else:check(previous==ids)
        for idx,q in stage['rows']:check(independent(q)==x['oracle'](q))
for seed in range(100):validate(x['make'](seed))
root=base/'session'
stages=json.loads((root/'questions.json').read_text())
check(x['fingerprint'](stages)==(root/'empreinte.txt').read_text())
validate(stages)
answers=[(root/f'lot-{i}.txt').read_text().split() for i in range(1,5)]
check(x['summary'](stages,answers)==json.loads((root/'rapport.json').read_text()))
for s,a in zip(stages,answers):
    check(len(s['rows'])==len(a))
    for (_,q),v in zip(s['rows'],a):check(independent(q)==v)
print('OK 208 réponses, 20 800 contrôles de génération')

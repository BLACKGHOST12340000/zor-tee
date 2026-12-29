"""Portable, standard-library chat benchmark. No inference API. Python 3.10+."""
import argparse,random,json,math,secrets,os,re,hashlib
from pathlib import Path
OPS=('=','>=','<=','>','<')
def question(r,f):
    i,j,g=f
    n=r.randrange(20,80)
    keys=r.sample('WXYZ',3)
    target=r.choice(keys)
    rows=[k+OPS[i]+str(n) if k==target else k+r.choice(OPS)+str(n+r.randint(-3,3)) for k in keys]
    return ' '.join(rows)+' ?'+target+OPS[j]+str(n+g)
def parse(t):
    m=re.fullmatch(r'([WXYZ])(>=|<=|=|<|>)([0-9]+)',t)
    return m[1],m[2],int(m[3])
def oracle(q):
    def domain(op,n):
        return {x for x in range(101) if {'=':x==n,'>=':x>=n,'<=':x<=n,'>':x>n,'<':x<n}[op]}
    a,b=q.split(' ?')
    k,o,n=parse(b)
    for letter,t in zip('ABC',a.split()):
        src,op,m=parse(t)
        if src==k:
            x,y=domain(op,m),domain(o,n)
            return ('Y' if x<=y else 'N' if not x&y else 'U')+letter
    raise ValueError('sujet absent')
def make(seed):
    r=random.Random(seed)
    pool=[(i,j,g) for i in range(5) for j in range(5) for g in range(-4,5)]
    r.shuffle(pool)
    stages=[]
    for phase,beg,end in [('selection',0,40),('reserve',40,104)]:
        for index in range(2):
            profile=('direct','bornes')[index if beg==0 else 1-index]
            rows=[(idx,question(r,pool[idx])) for idx in range(beg,end)]
            r.shuffle(rows)
            stages.append(dict(phase=phase,profile=profile,rows=rows))
    return stages
def fingerprint(stages):
    return hashlib.sha256(json.dumps(stages,sort_keys=True).encode()).hexdigest()
def show(st):
    print(st['phase'],st['profile'])
    print('Entiers de 0 à 100. Fiches A B C dans cet ordre. Après ?, affirmation à évaluer. Y certaine, N impossible, U indéterminée. Ajouter la lettre de la source. Un code par ligne de question, dans l’ordre, séparés par des espaces.')
    if st['profile']=='bornes':print('Isoler le sujet, traduire les inégalités strictes en bornes entières inclusives, vérifier inclusion ou disjonction et contrôler la lettre.')
    for i,(_,q) in enumerate(st['rows'],1):print(i,q)
def summary(stages,answers):
    def score(s,a):
        return {idx:(v==oracle(q),v[1]==oracle(q)[1],v[0]=='Y' and oracle(q)[0]!='Y') for (idx,q),v in zip(s['rows'],a)}
    result={}
    for phase in ('selection','reserve'):
        t={s['profile']:score(s,a) for s,a in zip(stages,answers) if s['phase']==phase}
        if len(t)<2:continue
        x,y=t['direct'],t['bornes']
        wins=sum(y[i][0] and not x[i][0] for i in x)
        losses=sum(x[i][0] and not y[i][0] for i in x)
        p=sum(math.comb(wins+losses,i) for i in range(losses+1))/2**(wins+losses)
        result[phase]=dict(n=len(x),profiles={k:dict(correct=sum(a[0] for a in v.values()),source=sum(a[1] for a in v.values()),unsupported_yes=sum(a[2] for a in v.values())) for k,v in t.items()},wins=wins,losses=losses,p=p)
    if 'reserve' in result:
        result.update(native_verified=[],activation=False,publication=False)
        z=result['reserve']
        result['decision']='review' if result['selection']['wins']>result['selection']['losses'] and z['p']<=.01 and z['wins']-z['losses']>=2 and not z['profiles']['bornes']['unsupported_yes'] else 'no_promotion'
    return result
def main():
    p=argparse.ArgumentParser()
    p.add_argument('dossier',type=Path)
    p.add_argument('--reponses',nargs='+')
    args=p.parse_args()
    root=args.dossier
    if not root.exists():
        if args.reponses:p.error('Créer la session avant les réponses')
        root.mkdir()
        stages=make(secrets.randbits(64))
        (root/'questions.json').write_text(json.dumps(stages,indent=2))
        (root/'empreinte.txt').write_text(fingerprint(stages))
    stages=json.loads((root/'questions.json').read_text())
    if fingerprint(stages)!=(root/'empreinte.txt').read_text():p.error('Questions modifiées')
    answers=[]
    for i,s in enumerate(stages):
        f=root/f'lot-{i+1}.txt'
        if not f.exists() and args.reponses:
            a=' '.join(args.reponses).split()
            if len(a)!=len(s['rows']) or not all(re.fullmatch('[YNU][ABC]',v) for v in a):p.error('Nombre de réponses ou format incorrect')
            with f.open('x') as out:out.write(' '.join(a))
            args.reponses=None
        if not f.exists():
            if i==2:
                stats=summary(stages,answers)
                print(stats)
            show(s)
            return
        a=f.read_text().split()
        if len(a)!=len(s['rows']) or not all(re.fullmatch('[YNU][ABC]',v) for v in a):p.error('Lot corrompu')
        answers.append(a)
    if args.reponses:p.error('Session terminée')
    r=summary(stages,answers)
    print(json.dumps(r,indent=2))
    report=root/'rapport.json'
    if report.exists():
        if r!=json.loads(report.read_text()):p.error('Rapport incohérent')
    else:
        with report.open('x') as f:json.dump(r,f,indent=2)
if __name__=='__main__':main()

"""Mizan 13, extension sans réseau. Python 3.10+."""
import argparse,random,json,math,secrets,re,hashlib,itertools
from pathlib import Path
SIGNS=[('ouvert','fermé'),('open','closed'),('مفتوح','مغلق')]
JOIN=[(' et ',' ou '),(' and ',' or '),(' و ',' أو ')]
CODES={(1,0):'Y',(0,1):'N',(0,0):'M',(1,1):'C'}
RULES="""Six fiches A à F, de gauche à droite. Chaque état ouvert ou fermé est une preuve distincte.
Appliquer les flèches uniquement dans le sens écrit, & exige les deux conditions.
Aucune déduction par absence, aucune priorité, aucune propagation d'un conflit hors des règles.
Pour chaque état interrogé, Y établi seul, N contraire seul, C les deux, M aucun.
Pour ET, preuve positive si tous positifs, négative si au moins un négatif.
Pour OU, preuve positive si au moins un positif, négative si tous négatifs.
Examiner les deux parenthésages de trois termes. I si les verdicts diffèrent.
Ajouter en ordre alphabétique les lettres de toutes les preuves minimales des états interrogés
et de leurs contraires, même en cas de branche non décisive. - si aucune. Exemples YAF M- IBCD."""
def neg(k):return ('-' if k[0]=='+' else '+')+k[1:]
def make(seed,n=48):
    rng=random.Random(seed)
    rows=[]
    for i in range(n):
        def lit(name):return rng.choice('+-')+name
        x,y,z,p,q=[lit(v) for v in rng.sample(list('KLRST'),5)]
        def f(k):return [[],k]
        def rule(k,*args):return [list(args),k]
        kind=i%8
        cases=[
        [f(x),rule(y,x),rule(z,y),f(neg(z)),f(p),f(neg(p))],
        [f(x),rule(y,x),rule(z,y),f(p),f(neg(p)),f(q)],
        [f(x+'1'),rule(y,x),rule(z,y),rule(x,z),f(p),f(neg(p))],
        [f(x),rule(y,x),rule(z,y,p),f(neg(p)),f(q),f(neg(q))],
        [f(x),rule(y,x),rule(z,y,p),f(p),f(neg(z)),f(q)],
        [f(x),rule(y,x),rule(z,y),rule(neg(x),z),f(p),f(neg(q))],
        [f(x),rule(y,x),rule(z,y),f(neg(y)),rule(neg(z),neg(y)),f(q)],
        [f(x),rule(y,x),rule(z,y,p),f(p),f(neg(q)),f(q)]]
        cards=cases[kind]
        rng.shuffle(cards)
        goal=x if kind==5 else z
        if rng.randrange(2):goal=neg(goal)
        targets=[goal]
        if (i//8)%2:
            targets+=[rng.choice([p,neg(p)]),rng.choice([q,neg(q)])]
            rng.shuffle(targets)
        langs=[0,1,2,0,1,2];rng.shuffle(langs)
        rows.append(dict(cards=cards,targets=targets,lang=langs,qlang=rng.randrange(3),first=rng.randrange(2)))
    rng.shuffle(rows)
    return rows
def render(t):
    def phrase(k,l):return k[1:]+' '+SIGNS[l][int(k[0]=='-')]
    txt=[]
    for (a,b),l in zip(t['cards'],t['lang']):
        txt.append((' & '.join(phrase(k,l) for k in a)+' → ' if a else '')+phrase(b,l))
    l=t['qlang'];q=[phrase(k,l) for k in t['targets']]
    if len(q)==3:
        j=t['first'];q=[q[0]+JOIN[l][j]+q[1]+JOIN[l][1-j]+q[2]]
    return ' | '.join(txt)+' ? '+q[0]
def prove(t):
    # Fixed point of minimal sets of supporting cards.
    evidence={}
    change=True
    while change:
        change=False
        for letter,(req,out) in zip('ABCDEF',t['cards']):
            for branch in itertools.product(*(evidence.get(k,[]) for k in req)):
                new=frozenset(letter).union(*branch)
                old=evidence.get(out,[])
                if any(s<=new for s in old):continue
                evidence[out]=[s for s in old if not new<s]+[new]
                change=True
    return evidence
def answer(t):
    e=prove(t);refs=set()
    def atom(k):
        for v in (k,neg(k)):
            for s in e.get(v,[]):refs.update(s)
        return bool(e.get(k)),bool(e.get(neg(k)))
    def op(a,b,j):
        return (a[0] or b[0],a[1] and b[1]) if j else (a[0] and b[0],a[1] or b[1])
    v=list(map(atom,t['targets']))
    if len(v)==1:code=CODES[v[0]]
    else:
        a,b,c=v;j=t['first']
        left=op(op(a,b,j),c,1-j);right=op(a,op(b,c,1-j),j)
        code=CODES[left] if left==right else 'I'
    return code+(''.join(sorted(refs)) or '-')
def evaluate(rows,ans):
    if len(rows)!=len(ans) or not all(re.fullmatch('[YNCMI](-|[A-F]+)',a) for a in ans):raise ValueError('nombre ou format de réponses')
    result={'n':len(rows),'exact':0,'verdict':0,'references':0,'false_yes':0,'missed_yes':0,'errors':[]}
    for i,(t,v) in enumerate(zip(rows,ans),1):
        a=answer(t)
        result['exact']+=a==v;result['verdict']+=a[0]==v[0];result['references']+=a[1:]==v[1:]
        result['false_yes']+=a[0]!='Y' and v[0]=='Y'
        result['missed_yes']+=a[0]=='Y' and v[0]!='Y'
        if a!=v:result['errors'].append([i,v,a])
    return result
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('dossier',type=Path)
    parser.add_argument('--controle',action='store_true',help='Activer les deux contrôles lors de la création')
    parser.add_argument('--reponses',nargs='+')
    args=parser.parse_args();d=args.dossier
    if not d.exists():
        if args.reponses:parser.error('Créer la session avant soumission')
        d.mkdir()
        if args.controle:(d/'controle.txt').write_text('1')
        (d/'seed.txt').write_text(str(secrets.randbits(64)))
    rows=make(int((d/'seed.txt').read_text()))
    print(RULES)
    if (d/'controle.txt').exists():
        print('Poursuivre les règles jusqu’à ce qu’aucun état nouveau ne soit prouvé, même si son contraire est déjà établi. Relever les sources de chaque polarité. Calculer séparément les deux verdicts finaux. I seulement si ces verdicts diffèrent, sinon garder le verdict commun, même C.')
    for i in range(2):
        f=d/f'lot{i+1}.txt'
        if f.exists():continue
        if args.reponses:
            a=' '.join(args.reponses).split()
            if len(a)!=24 or not all(re.fullmatch('[YNCMI](-|[A-F]+)',v) for v in a):parser.error('24 codes requis')
            with f.open('x') as out:out.write(' '.join(a))
            args.reponses=None
        else:
            for j,t in enumerate(rows[i*24:i*24+24],1):print(j,render(t))
            return
    if args.reponses:parser.error('session terminée')
    ans=sum([(d/f'lot{i}.txt').read_text().split() for i in (1,2)],[])
    result=evaluate(rows,ans)
    print(result)
    report=d/'rapport.json'
    if report.exists():
        if json.loads(report.read_text())!=result:parser.error('rapport incohérent')
    else:
        with report.open('x') as out:json.dump(result,out,indent=2)
if __name__=='__main__':main()

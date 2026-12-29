"""Mizan 13 — four paired challenges, Python 3.10+, no network."""
import argparse,random,json,math,secrets,re,hashlib
from pathlib import Path
CATS=['conflits','absence','ambiguite','langues']
OPS=['=','>=','<=','>','<']
WORDS=[
['exactement','au moins','au plus','strictement plus de','moins de'],
['exactly','no fewer than','no more than','more than','fewer than'],
['بالضبط','على الأقل','على الأكثر','أكثر من','أقل من']]
RULES="""Quatre fiches A B C D de gauche à droite. Entiers. ? introduit une affirmation.
Y certaine, N impossible, U possible mais incertaine, C contradiction pertinente,
M aucune valeur ni borne accessible, I verdict différent selon l’antécédent.
Un pronom renvoie à l’un ou l’autre des deux noms cités. Ignorer les homonymes partiels.
Citer toutes les fiches de la composante utile, même redondantes, lettres en ordre ABCD.
Pour un pronom, réunir les deux composantes. Pour M écrire M-.
Une réponse par question dans l’ordre, séparées par espaces, par exemple YAC M- IBD."""
def fingerprint(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()
def make(seed):
    r=random.Random(seed)
    keys=[]
    for cat in CATS:
        pool=[(a,b,g) for a in (-4,-3,-2,-1,1,2,3,4) for b in (-3,-2,-1,1,2,3) for g in range(-2,3)]
        r.shuffle(pool)
        keys.append(pool[:26])
    stages=[]
    for phase,beg,end in [('selection',0,8),('reserve',8,26)]:
        for profile in (['direct','controle'] if not beg else ['controle','direct']):
            rows=[]
            for c,cat in enumerate(CATS):
                part=[]
                for i in range(beg,end):
                    a,b,g=keys[c][i]
                    n=r.randint(25,75)
                    x,y,z,w=r.sample('RSTV',4)
                    # Semantic tuples consist of source, operator, value or offset.
                    def fact(k,op,v):return [k,op,v]
                    def link(k,l,d):return [k,'@'+l,d]
                    pos=n+a+b
                    target=[x];q=OPS[(i+2)%5];val=pos+g
                    cards=[link(x,y,a),link(y,z,b),fact(z,'=',n)]
                    if c==0:
                        cards.append(fact(x,['>=','<='][i%2],pos+([1,-1][i%2] if i%4!=3 else 0)))
                    elif c==1:
                        cards=[link(x,y,a),link(y,z,b),fact(z+'1','=',n),fact(w,'=',n+g)]
                        if i%3==1:cards[3]=fact(z,'=',n)
                        if i%3==2:target=[w+'1']
                    elif c==2:
                        target=[x,w]
                        cards.append(fact(w,'=',pos+b))
                        q=['>=','<','>','<='][i%4]
                        val=pos+(0 if i%2 else g)
                    else:
                        cards[2]=fact(z,OPS[1+i%4],n)
                        cards.append(fact(w,'=',n+g))
                    r.shuffle(cards)
                    langs=[(i+j)%3 for j in range(5)]
                    if c!=3:langs=[-1]*5
                    part.append(dict(id=26*c+i,cat=cat,cards=cards,target=target,op=q,value=val,langs=langs,pronoun=i%3))
                r.shuffle(part);rows+=part
            stages.append(dict(phase=phase,profile=profile,rows=rows))
    return stages
def render(t):
    def phrase(k,op,v,l):
        if op.startswith('@'):
            if l<0:return f'{k}={op[1:]}{v:+}'
            word=[('de plus que','de moins que'),('more than','less than'),('أكثر من','أقل من')][l][v<0]
            return f'{k}: {abs(v)} {word} {op[1:]}'
        return k+op+str(v) if l<0 else k+' '+WORDS[l][OPS.index(op)]+' '+str(v)
    lines=[phrase(*row,t['langs'][i]) for i,row in enumerate(t['cards'])]
    who=t['target'][0]
    if len(t['target'])==2:
        other=t['target'][1]
        who=[f'{who} parle à {other}. Il',f'{who} met {other}. He',f'{who} قابل {other}. هو'][t['pronoun']]
    return ' | '.join(lines)+' ? '+phrase(who,t['op'],t['value'],t['langs'][4])
def oracle(t):
    def interval(op,n):
        return {'=':(n,n),'<':(-math.inf,n-1),'>':(n+1,math.inf),'<=':(-math.inf,n),'>=':(n,math.inf)}[op]
    def solve(k):
        offset={k:0}
        for _ in range(4):
            for x,op,n in t['cards']:
                if not op.startswith('@'):continue
                y=op[1:]
                if x in offset:offset[y]=offset[x]-n
                if y in offset:offset[x]=offset[y]+n
        lo,hi=-math.inf,math.inf
        refs=set()
        for letter,(x,op,n) in zip('ABCD',t['cards']):
            if x not in offset:continue
            refs.add(letter)
            if not op.startswith('@'):
                a,b=interval(op,n-offset[x]);lo=max(lo,a);hi=min(hi,b)
        c,d=interval(t['op'],t['value'])
        verdict='M' if (lo,hi)==(-math.inf,math.inf) else 'C' if lo>hi else 'Y' if c<=lo and hi<=d else 'N' if hi<c or d<lo else 'U'
        return verdict,refs
    answers=[solve(k) for k in t['target']]
    outcomes={v for v,_ in answers}
    label=next(iter(outcomes)) if len(outcomes)==1 else 'I'
    return label+(''.join(sorted(set.union(*(s for _,s in answers)))) if label!='M' else '-')
def show(s,begin=0,end=None):
    print(s['phase'],s['profile'],RULES)
    if s['profile']=='controle':print('Vérifier identité exacte, sens des écarts et bornes strictes. Tester les deux antécédents. Vérifier la cohérence avant de conclure.')
    for j,row in enumerate(s['rows'][begin:end],begin+1):print(j,render(row))
def summary(stages,answers):
    out={}
    for phase in ('selection','reserve'):
        data={}
        for s,ans in zip(stages,answers):
            if s['phase']==phase:data[s['profile']]={r['id']:(r['cat'],oracle(r),v) for r,v in zip(s['rows'],ans)}
        if len(data)!=2:continue
        def metrics(rows):
            return dict(n=len(rows),exact=sum(y==v for _,y,v in rows),verdict=sum(y[0]==v[0] for _,y,v in rows),references=sum(y[1:]==v[1:] for _,y,v in rows),false_yes=sum(y[0]!='Y' and v[0]=='Y' for _,y,v in rows),missed_yes=sum(y[0]=='Y' and v[0]!='Y' for _,y,v in rows))
        x,y=data['direct'],data['controle']
        diffs=[int(y[k][1]==y[k][2])-int(x[k][1]==x[k][2]) for k in x]
        w,l=diffs.count(1),diffs.count(-1)
        out[phase]=dict(wins=w,losses=l,p=sum(math.comb(w+l,i) for i in range(l+1))/2**(w+l),
          profiles={name:{cat:metrics([v for v in rows.values() if cat=='total' or v[0]==cat]) for cat in CATS+['total']} for name,rows in data.items()})
    if 'reserve' in out:
        r=out['reserve'];a=out['selection']
        safe=all(r['profiles']['controle'][k]['exact']>=r['profiles']['direct'][k]['exact'] for k in CATS)
        out.update(decision='review' if safe and a['wins']>a['losses'] and r['p']<=.01 and r['wins']-r['losses']>=2 and not r['profiles']['controle']['total']['false_yes'] else 'no_promotion',activation=False,publication=False,native_verified=[])
    return out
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
            if len(a)!=len(s['rows']) or not all(re.fullmatch('M-|[YNUCI][ABCD]+',v) for v in a):p.error('Nombre de réponses ou format incorrect')
            with f.open('x') as out:out.write(' '.join(a))
            args.reponses=None
        if not f.exists():
            if i==2:print(summary(stages,answers)['selection']['profiles']['direct']['total'],summary(stages,answers)['selection']['profiles']['controle']['total'])
            show(s)
            return
        a=f.read_text().split()
        if len(a)!=len(s['rows']) or not all(re.fullmatch('M-|[YNUCI][ABCD]+',v) for v in a):p.error('Lot corrompu')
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

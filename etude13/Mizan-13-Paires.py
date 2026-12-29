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
def pairs(seed,n=32):
    rng=random.Random(seed)
    rows=[]
    for i in range(n):
        def lit(s):return rng.choice('+-')+s
        a,b,c,d,e=map(lit,rng.sample('KLRST',5))
        f=lambda k:[[],k]
        r=lambda out,*xs:[list(xs),out]
        flip=neg
        j=i%8
        # The changed card is designated before shuffling, never chosen by score.
        variants=[
          ([f(a),r(b,a),r(c,b),r(neg(a),c),f(d),f(neg(d))],3,r(neg(a),neg(c)),[a]),
          ([f(a),r(b,a),r(c,b),r(neg(a),c),f(d),f(neg(d))],0,f(a+'1'),[a]),
          ([f(a),r(b,a),r(c,b,d),f(d+'1'),f(e),f(neg(e))],3,f(d),[c]),
          ([f(a),r(b,a),r(c,b,d),f(neg(d)),f(neg(c)),f(e)],3,f(d),[c]),
          ([f(a),f(neg(a)),f(c),r(neg(c),d),f(d),f(e)],4,f(neg(d)),[a,b,c]),
          ([f(a),r(b,a),r(c,b),r(neg(a),c),f(d),f(neg(e))],5,f(e),[a,d,e]),
          ([f(a),r(b,a),r(c,b),f(d),f(neg(d)),f(e)],2,r(neg(c),b),[c]),
          ([f(a),r(b,a),r(c,b),f(d),f(neg(d)),f(e)],4,f(neg(e)),[c])]
        cards,idx,alt,targets=variants[j]
        if len(targets)==1 and rng.randrange(2):targets=[neg(targets[0])]
        if j==4:first=1
        elif j==5:first=0
        else:first=rng.randrange(2)
        langs=[0,1,2]*2;rng.shuffle(langs)
        if j==6:langs[idx]=2
        order=rng.sample(range(6),6)
        k=order.index(idx)
        obj=dict(cards=[cards[u] for u in order],lang=langs,qlang=rng.randrange(3),targets=targets,first=first)
        other=dict(obj,cards=obj['cards'].copy())
        other['cards'][k]=alt
        group=[obj,other];rng.shuffle(group)
        rows.append((j,k,group))
    rng.shuffle(rows)
    return rows
def display(row):
    j,k,(a,b)=row
    return render(a)+'  // '+ 'ABCDEF'[k]+' devient '+render(b).split(' ? ')[0].split(' | ')[k]
def unpack(rows):return [t for _,_,g in rows for t in g]
def report(rows,values):
    ts=unpack(rows)
    result=evaluate(ts,values)
    expected=[answer(t) for t in ts]
    result['pairs_exact']=sum(values[i:i+2]==expected[i:i+2] for i in range(0,len(values),2))
    result['missed_changes']=sum(expected[i]!=expected[i+1] and values[i]==values[i+1] for i in range(0,len(values),2))
    result['spurious_changes']=sum(expected[i]==expected[i+1] and values[i]!=values[i+1] for i in range(0,len(values),2))
    result['by_group']={}
    for j,key in enumerate(('cycles','absence','ambiguite','langues')):
        indices=[i for i,(kind,_,_) in enumerate(rows) if kind//2==j]
        result['by_group'][key]=sum(expected[2*i:2*i+2]==values[2*i:2*i+2] for i in indices)
    result.update(publication=False,activation=False)
    return result
"""Parse the visible cards, not the generator's internal representation."""
import re
def literal(s):
    v=re.fullmatch(r'([KLRST]1?) (ouvert|fermé|open|closed|مفتوح|مغلق)',s.strip())
    if not v:raise ValueError('état illisible '+s)
    return ('+' if v[2] in {'open','مفتوح','ouvert'} else '-')+v[1]
def read(text):
    cards,query=text.split(' ? ')
    entries=cards.split(' | ')
    if len(entries)!=6:raise ValueError('six fiches attendues')
    items=[]
    for part in entries:
        x=part.split(' → ')
        if len(x)>2:raise ValueError('règle illisible')
        items.append([[literal(p) for p in x[0].split(' & ')] if len(x)>1 else [],literal(x[-1])])
    terms=re.split(' (and|or|et|ou|و|أو) ',query)
    if len(terms) not in (1,5):raise ValueError('question illisible')
    joins=[int(j in {'or','ou','أو'}) for j in terms[1::2]]
    if joins and joins[0]==joins[1]:raise ValueError('deux opérateurs distincts requis')
    return dict(cards=items,targets=list(map(literal,terms[::2])),first=joins[0] if joins else 0)
def both(text):
    left,delta=text.split('  // ')
    letter,card=delta.split(' devient ')
    cards,q=left.split(' ? ')
    fields=cards.split(' | ')
    fields['ABCDEF'.index(letter)]=card
    return read(left),read(' | '.join(fields)+' ? '+q)

def independent(t):
    closure=[]
    for mask in range(64):
        facts=set()
        for i in range(6):
            for j,(prem,end) in enumerate(t['cards']):
                if mask&(1<<j) and set(prem)<=facts:facts.add(end)
        closure.append(facts)
    letters=set()
    def atom(a):
        b=('-' if a[0]=='+' else '+')+a[1:]
        for item in [a,b]:
            for mask,store in enumerate(closure):
                if item not in store:continue
                indices=[j for j in range(6) if mask&(1<<j)]
                if all(item not in closure[mask^(1<<j)] for j in indices):
                    letters.update('ABCDEF'[j] for j in indices)
        return a in closure[-1],b in closure[-1]
    def label(positive,negative):
        return ('C' if negative else 'Y') if positive else ('N' if negative else 'M')
    terms=[atom(tar) for tar in t['targets']]
    if len(terms)==1:v=label(*terms[0])
    else:
        if t['first']:terms.reverse()
        (a,x),(b,y),(c,z)=terms
        l=label((a and b) or c,(x or y) and z)
        r=label(a and (b or c),x or (y and z))
        v=l if l==r else 'I'
    return v+(''.join(sorted(letters)) or '-')

def audit(row):
    seen=both(display(row))
    values=[independent(q) for q in seen]
    if values!=[answer(t) for t in row[2]]:raise ValueError("Écart entre le texte et les règles, correction suspendue")
    return values
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('dossier',type=Path)
    parser.add_argument('--reponses',nargs='+')
    args=parser.parse_args();d=args.dossier
    if not d.exists():
        if args.reponses:parser.error('Créer une session')
        d.mkdir()
        (d/'seed.txt').write_text(str(secrets.randbits(64)))
    rows=pairs(int((d/'seed.txt').read_text()))
    print(RULES)
    print('Donner deux codes par ligne, avant puis après remplacement. Revérifier les deux polarités, y compris les boucles. مفتوح = ouvert, مغلق = fermé.')
    for i in range(2):
        f=d/f'lot{i+1}.txt'
        if f.exists():continue
        if args.reponses:
            a=' '.join(args.reponses).split()
            if len(a)!=32 or not all(re.fullmatch('[YNCMI](-|[A-F]+)',v) for v in a):parser.error('32 codes requis')
            with f.open('x') as out:out.write(' '.join(a))
            args.reponses=None
        else:
            for j,t in enumerate(rows[i*16:i*16+16],1):print(j,display(t))
            return
    if args.reponses:parser.error('session terminée')
    vals=sum([(d/f'lot{i}.txt').read_text().split() for i in (1,2)],[])
    for row in rows:audit(row)
    result=report(rows,vals)
    print(result)
    if not (d/'relecture.md').exists():
        with (d/'relecture.md').open('x',encoding='utf8') as out:
            print('# Relecture des paires',file=out)
            for i,row in enumerate(rows):
                observed=vals[2*i:2*i+2];expected=audit(row)
                print(f'\n## Paire {i+1}\n\n{display(row)}\n',file=out)
                print('Reçu '+' / '.join(observed)+' · Attendu '+' / '.join(expected),file=out)
    path=d/'rapport.json'
    if path.exists():
        if json.loads(path.read_text())!=result:parser.error('rapport incohérent')
    else:
        with path.open('x') as f:json.dump(result,f,indent=2)
if __name__=='__main__':main()

"""Enumerate all subsets and test support by deletion, independent from proof construction."""
import itertools,runpy,json
from pathlib import Path
base=Path(__file__).resolve().parent
m=runpy.run_path(str(base/'Mizan-13-Mixte.py'))
def check(v):
    if not v:raise RuntimeError('incohérence')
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
def main():
    d=base/'mixte'
    rows=m['make'](int((d/'seed.txt').read_text()))
    a=sum([(d/f'lot{i}.txt').read_text().split() for i in (1,2)],[])
    check(m['evaluate'](rows,a)==json.loads((d/'rapport.json').read_text()))
    c=base/'controle'
    other=m['make'](int((c/'seed.txt').read_text()))
    a2=sum([(c/f'lot{i}.txt').read_text().split() for i in (1,2)],[])
    check(m['evaluate'](other,a2)==json.loads((c/'rapport.json').read_text()))
    check(not set(map(m['render'],other)) & set(map(m['render'],rows)))
    count=0
    for s in [rows,other]+[m['make'](i) for i in range(50)]:
        for t in s:
            check(m['answer'](t)==independent(t))
            count+=1
    print(count,'dossiers',64*count,'sous-ensembles')
    for i,(t,p) in enumerate(zip(rows,a),1):
        if independent(t)!=p:print(i,m['render'](t),p,independent(t))
    for i,(t,p) in enumerate(zip(other,a2),1):
        if independent(t)!=p:print('controle',i,m['render'](t),p,independent(t))
if __name__=='__main__':main()

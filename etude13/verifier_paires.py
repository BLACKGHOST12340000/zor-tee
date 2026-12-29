import sys,json,runpy,itertools,collections
from pathlib import Path
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base))
from lecteur import read,both
from verifier_mixte import independent,check
x=runpy.run_path(str(base/'Mizan-13-Paires.py'))
def cross(row):
    j,k,g=row
    seen=both(x['display'](row))
    check([i for i in range(6) if seen[0]['cards'][i]!=seen[1]['cards'][i]]==[k])
    for t,u in zip(g,seen):
        check(t['cards']==u['cards'] and t['targets']==u['targets'])
        if len(t['targets'])>1:check(t['first']==u['first'])
        check(independent(u)==x['answer'](t))
    return list(map(independent,seen))
def main():
    d=base/'paires'
    rows=x['pairs'](int((d/'seed.txt').read_text()))
    a=sum([(d/f'lot{i}.txt').read_text().split() for i in (1,2)],[])
    check(x['report'](rows,a)==json.loads((d/'rapport.json').read_text()))
    counts=collections.Counter()
    for i,r in enumerate(rows):
        v,w=cross(r)
        check([v,w]==a[2*i:2*i+2])
        counts['change' if v!=w else 'stable']+=1
    print('Chat',dict(counts))
    for seed in range(32):
        for row in x['pairs'](seed):
            v,w=cross(row)
            check((v==w)==(row[0]==7))
    print('OK 1024 paires supplémentaires')
    # Exhaust all triples of four evidence states in both operator orders and three idioms.
    states=[[],['+'],['-'],['+','-']]
    n=0;labels=collections.Counter()
    for combination in itertools.product(states,repeat=3):
        cards=[[[],v+k] for k,signs in zip('KLR',combination) for v in signs]
        cards+=[[[],'+T']]*(6-len(cards))
        for first in (0,1):
            t=dict(cards=cards,targets=['+K','+L','+R'],first=first)
            correct=independent(t);labels[correct[0]]+=1
            for lang in range(3):
                u=read(x['render'](dict(t,lang=[lang]*6,qlang=lang)))
                check(x['answer'](u)==correct);n+=1
    print('Lectures',n,dict(labels))
    failures=0
    for name in ['mixte','controle']:
        folder=base/name
        prior=x['make'](int((folder/'seed.txt').read_text()))
        ans=sum([(folder/f'lot{i}.txt').read_text().split() for i in (1,2)],[])
        for r,v in zip(prior,ans):
            expected=independent(read(x['render'](r)))
            check(expected==x['answer'](r))
            failures+=int(v!=expected)
    check(failures==4)
    print('OK quatre erreurs historiques reproduites sur le texte affiché')
if __name__=='__main__':main()

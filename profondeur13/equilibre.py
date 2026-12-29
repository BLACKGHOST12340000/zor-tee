"""Balanced diagnostic after development. No score until both batches are submitted."""
import argparse,sys,random,json,collections,secrets
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import dossiers as d
def make(seed):
    rng=random.Random(seed)
    pool=collections.defaultdict(list)
    for k in range(120):
        for v in d.rows(seed+k):
            pool[d.label(v)[-1],v['j']%3].append(v)
    out=[]
    for verdict,total in zip('IYNCM',(18,6,6,3,3)):
        for lang in range(3):
            values=pool[verdict,lang]
            rng.shuffle(values)
            out+=values[:total//3]
    if len(out)!=36:raise ValueError('incomplete')
    rng.shuffle(out)
    return out
def render(t):
    return d.display(t).replace('A15/30','A15/3(retrait)')
def main():
    p=argparse.ArgumentParser()
    p.add_argument('dossier',type=Path)
    p.add_argument('--reponses',nargs='+')
    args=p.parse_args()
    root=args.dossier
    if not root.exists():
        if args.reponses:p.error('Créer la session')
        root.mkdir()
        (root/'seed.txt').write_text(str(secrets.randbits(64)))
    rows=make(int((root/'seed.txt').read_text()))
    print(d.rules)
    for i in range(2):
        f=root/f'lot{i}.txt'
        if f.exists():continue
        if not args.reponses:
            for j,t in enumerate(rows[i*18:i*18+18],1):print(j,render(t))
            return
        a=' '.join(args.reponses).split()
        if len(a)!=18 or not all(len(s)==3 and s[0] in 'YNCM' and s[1] in 'YNCM' and s[-1] in 'YNCMI' for s in a):p.error('18 codes')
        with f.open('x') as out:out.write(' '.join(a))
        args.reponses=None
    if args.reponses:p.error('session terminée')
    vals=sum([(root/f'lot{i}.txt').read_text().split() for i in range(2)],[])
    if len(vals)!=36:raise ValueError('incomplete')
    saved=[dict(question=render(t),depth=len(t['links']),given=v,expected=d.label(t)) for t,v in zip(rows,vals)]
    for i,r in enumerate(saved):
        if r['given']!=r['expected']:print(i+1,r)
    path=root/'rapport.json'
    if path.exists():
        if saved!=json.loads(path.read_text()):p.error('rapport modifié')
    else:
        with path.open('x',encoding='utf8') as f:json.dump(saved,f,indent=2,ensure_ascii=False)
    print(sum(r['given']==r['expected'] for r in saved),len(saved))
if __name__=='__main__':main()

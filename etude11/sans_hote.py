"""One-command local run with parameter checks and conditional probabilities."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import autonome as a
def execute(n):
    report=a.compare_models(n)
    model=a.fit(a.samples('train',report['split']['train']))
    tables=a.samples('anchor',report['split']['anchor'])
    def spread(raw,opt):
        labels,cdf=a.profile(raw,*opt)
        return {key:v-(cdf[i-1] if i else 0.) for i,(key,v) in enumerate(zip(labels,cdf))}
    effects={}
    for k,opt in report['profiles'].items():
        diff=[]
        for q in tables:
            raw=a.logits(model,q)
            base=spread(raw,report['profiles']['reference'])
            p=spread(raw,opt)
            diff.append(sum(abs(p.get(x,0)-base.get(x,0)) for x in sorted(base.keys()|p.keys()))/2)
        effects[k]=dict(changed=sum(v>1e-12 for v in diff),total=len(diff),mean_distance=sum(diff)/len(diff))
    report['effects']=effects
    return report
if __name__=='__main__':
    dest=Path(sys.argv[1] if len(sys.argv)>1 else 'resultats-mizan.json')
    if dest.exists():raise SystemExit('Choisir un nouveau fichier de sortie')
    report=execute(300)
    with dest.open('x',encoding='utf8') as f:json.dump(report,f,indent=2)
    print('Réserve',report['reserve'])
    print('Effets',report['effects'])
    print('Simulation locale sur classificateur spécialisé. Validation sur modèle de chat en attente.')

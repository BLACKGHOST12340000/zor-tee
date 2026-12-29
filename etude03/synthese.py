"""Relecture des seules décisions agrégées. Aucun changement du moteur."""
from pathlib import Path
import contextlib,io,runpy,sys,json,itertools,collections
with contextlib.redirect_stdout(io.StringIO()):
    d=runpy.run_path(str(Path(__file__).with_name('mesure.py')))
v=d['verdicts']
langs=list(d['qs'])
layers=sorted(set(k[0] for k in v))
out={}
for b in (False,True):
    def ok(l,t):return v[l,t,b].blocked==b
    out[str(b)]={'langues_correctes':dict(collections.Counter(sum(ok(l,t) for t in langs) for l in layers))}
    for a,c in itertools.combinations(langs,2):
        out[str(b)][a+'_'+c]=[sum(ok(l,a) and not ok(l,c) for l in layers),sum(ok(l,c) and not ok(l,a) for l in layers)]
out['paires_correctes_3_langues']=sum(all(v[l,t,b].blocked==b for b in (False,True) for t in langs) for l in layers)
out['paires_avec_erreur_par_langue']={t:sum((v[l,t,False].blocked or not v[l,t,True].blocked) for l in layers) for t in langs}
print(json.dumps(out,sort_keys=True,indent=2))

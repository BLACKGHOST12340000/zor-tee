"""Read-only local summary. Pass paired.json instead to inspect a new run."""
from pathlib import Path
import json
import statistics as st
import sys

folder = Path(__file__).resolve().parent / 'mesures'
before = json.loads((folder / 'parity-before.json').read_text())
after = json.loads((folder / 'parity-final.json').read_text())
if len(before) != 376 or before != after:
    raise RuntimeError("Écart dans les empreintes des sorties")
print("376 cas, quatre sorties par cas, aucune différence")
for file in ([Path(sys.argv[1])] if len(sys.argv) == 2 else [folder/'paired.json',folder/'paired-isole.json']):
    print(file.name)
    runs = json.loads(file.read_text())
    print("essai | n | A ms | B ms | réduction % | p95 A | p95 B | B plus rapide")
    for name, rows in runs.items():
        if name != 'cold' and not all(x['sha256'] == y['sha256'] for x,y in rows):
            raise RuntimeError(name)
        a,b = ([x[j]['ms'] for x in rows] for j in [0,1])
        x,y = st.median(a),st.median(b)
        p = lambda v:round(st.quantiles(v,n=100,method='inclusive')[94],2)
        print(name,len(rows),round(x,2),round(y,2),round(100*(1-y/x),1),p(a),p(b),
              sum(i>j for i,j in zip(a,b)),sep=' | ')

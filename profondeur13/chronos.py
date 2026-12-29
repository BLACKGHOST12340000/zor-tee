"""Reproduce the timing spread across complete alternating evaluation runs."""
from pathlib import Path
import tempfile,json,subprocess,sys,statistics
root=Path(__file__).resolve().parent
runs=[json.loads((root/'mesures/bilan.json').read_text())]
for _ in range(4):
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'study'
        subprocess.run([sys.executable,'-I','-B','-S',str(root/'Mizan-13-Profondeur.py'),str(path)],check=True,stdout=subprocess.DEVNULL)
        if (path/'traces.jsonl').read_text()!=(root/'mesures/traces.jsonl').read_text():
            raise ValueError('inconsistent answers')
        runs.append(json.loads((path/'bilan.json').read_text()))
for depth in runs[0]:
    ratios=[r[depth]['ratio'] for r in runs]
    print(depth,min(ratios),statistics.median(ratios),max(ratios),flush=True)
with Path(sys.argv[1]).open('x') as out:json.dump(runs,out,indent=2)

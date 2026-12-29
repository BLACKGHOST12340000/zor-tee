"""Reproduce the selection, JSONL round trip, noise and stress experiments."""
from pathlib import Path
import tempfile,subprocess,sys,json
folder=Path(__file__).resolve().parent
def run(script,*args):
    return subprocess.check_output([sys.executable,'-I','-B','-S',str(folder/(script+'.py')),*args])
def compare(data,path):
    if json.loads(data)!=json.loads((folder/path).read_text(encoding='utf8')):raise RuntimeError(path)
    print('Reproduit',path,flush=True)
run('tests')
with tempfile.TemporaryDirectory() as tmp:
    export=Path(tmp)/'mesures'
    campaign=run('campagne',export)
    compare(campaign,'resultats.json')
    report=run('calibration',export/'selection.jsonl',export/'reserve1.jsonl',export/'reserve2.jsonl')
    if json.loads(report)!=json.loads(campaign)['confirmation']:raise RuntimeError('export')
    if (export/'reserve2.jsonl').exists():raise RuntimeError('second lot inattendu')
for script in ('bruit','contraste'):compare(run(script),script+'.json')
if '--hote' in sys.argv:
    for label,flags in [('avant',[]),('apres',['--precision'])]:
        if run('passage',*flags).decode().splitlines()!=(folder/(label+'.jsonl')).read_text().splitlines():raise RuntimeError(label)
        print('Hôte',label,flush=True)
else:print('48 traces vérifiées. Ajouter --hote pour relancer les appels locaux.')

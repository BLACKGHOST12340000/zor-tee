"""Reproduce the numeric, scope and transfer studies. Optional full host replay."""
import subprocess,json,sys
from pathlib import Path
from collections import Counter
folder=Path(__file__).resolve().parent
def run(script):
    return subprocess.check_output([sys.executable,'-I','-B','-S',str(folder/(script+'.py'))]).decode('utf8')
def check(ok,label):
    if not ok:raise RuntimeError(label)
for name in ('grille','preuves','reserve','precision'):
    saved=json.loads((folder/(name+'.json')).read_text(encoding='utf8'))
    check(json.loads(run(name))==saved,name)
    print('Reproduit',name,flush=True)
rows=list(map(json.loads,(folder/'hote.jsonl').read_text(encoding='utf8').splitlines()))
states={'supported':'unchanged','contradiction':'invalid_replacement','unknown':'source_unverified',
        'missing_part':'coverage_unconfirmed','complete':'unchanged','wrong_reference':'source_unverified',
        'missing_source':'source_unverified','conflict':'coverage_unconfirmed','compatible':'unchanged',
        'repair':'suggestion_reviewed','unproven_repair':'revision_unverified',
        'changed_source':'revision_outline_unverified','prose0':'unchanged',
        'prose1':'invalid_replacement','prose2':'source_unverified'}
check(Counter((r['lang'],r['case']) for r in rows)==Counter((l,k) for l in ('en','fr','ar') for k in states),'matrice')
for r in rows:
    check(r['ok'] and states[r['case']]==r['status'],r['case'])
    if r['case']=='repair':check(r['checks']==['contradiction','supported'],'seconde vérification')
print('Journal de référence contrôlé',dict(Counter(r['action'] for r in rows)),flush=True)
if '--hote' in sys.argv:
    check(list(map(json.loads,run('hote').splitlines()))==rows,'hôte')
    print('45 appels MIZAN reproduits')
else:print('Ajouter --hote pour réexécuter le circuit MIZAN.')

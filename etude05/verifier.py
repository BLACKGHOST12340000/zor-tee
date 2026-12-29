"""Reproduce the pilot 05 experimental results with local data and no model."""
import json,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
def check(script,reference,*args):
    raw=subprocess.check_output([sys.executable,'-I','-B','-S',script,*args],cwd=root)
    def load(text):
        return list(map(json.loads,text.splitlines())) if reference.endswith('.jsonl') else json.loads(text)
    actual=load(raw.decode('utf8'))
    if reference=='etude05/grille03.jsonl':
        expected=load((root/'synchronisation/grille-avec-relecture.jsonl').read_text(encoding='utf8'))
        extended=[dict(context=r['context'],result=r['result'],sha256=r.pop('sha256_with_review')) for r in actual]
        if extended!=expected:
            raise SystemExit('Écart sur les verdicts avec relecture')
    if actual!=load((root/reference).read_text(encoding='utf8')):
        raise SystemExit('Écart à la référence '+reference)
    print('Reproduit',reference,flush=True)
for part in ['apprentissage','transfert','reserve']:
    check('etude05/essai.py',('extension13/nouvelle.json' if part=='reserve' else f'etude05/recherche5-{part}.json'),'.',part)
check('pilote/qualification_04.py','pilote/resultat04.json')
check('pilote/transfert_04.py','etude05/ancien-transfert.json')
check('pilote/mesurer_gardes.py','pilote/gardes-pilote2.json')
check('etude03/controle.py','etude03/controle2.json','.')
check('etude03/synthese.py','etude05/synthese03.json','.')
check('etude03/mesure.py','etude05/grille03.jsonl','.')
if '--hote' in sys.argv:check('etude05/hote.py','etude05/hote.json')
print('Réserve corrigée du Pilote 13 vérifiée, ancienne mesure conservée.')

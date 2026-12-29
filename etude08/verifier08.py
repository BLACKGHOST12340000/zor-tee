"""Recompute the evidence in a fresh directory, no model server required."""
from pathlib import Path
import tempfile,sys,subprocess,json
root=Path(__file__).resolve().parent
proof=root/'preuves'
def execute(name,*args,cpu=False):
    return subprocess.check_output([sys.executable,'-I','-B',*([] if cpu else ['-S']),str(root/name),*args],cwd=root)
def check(test,name):
    if not test:raise RuntimeError(name)
    print('OK',name,flush=True)
def load(p):return json.loads(p.read_text(encoding='utf8'))
execute('tests.py')
for script,result in [('audit.py','audit.json'),('decode.py','decodage.json')]:
    check(json.loads(execute(script))==load(proof/result),result)
if '--cpu' in sys.argv:
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)/'cpu'
        execute('cpu.py',d,cpu=True)
        a,b=[load(p/'resultats.json') for p in [d,proof/'cpu']]
        for report in (a,b):
            for v in report.values():v.pop('median_ms')
        check(a==b,'CPU hors temps, même environnement numérique')
        execute('repetitions.py',Path(tmp)/'rep.json',cpu=True)
        check(load(Path(tmp)/'rep.json')==load(proof/'repetitions.json'),'360 comparaisons CPU')

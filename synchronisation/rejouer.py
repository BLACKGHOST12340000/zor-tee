"""Use the Python environment containing pytest, outside the project tree."""
import json,sys,tempfile,subprocess,os,shutil
from pathlib import Path
root=Path(__file__).resolve().parents[1]
batches=json.loads((root/'synchronisation/preuves/lots.json').read_text())
if sorted(x for batch in batches for x in batch)!=sorted(p.relative_to(root).as_posix() for p in (root/'tests').glob("test_*.py")):
    raise SystemExit('Liste de tests modifiée')
failed=[]
with tempfile.TemporaryDirectory(dir=root.parent) as d:
    work=Path(d)
    for index,batch in enumerate(batches):
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            code=shutil.copytree(root,Path(tmp)/'code')
            env=dict(os.environ,ZOR_DIFFUSE='0',PYTHONDONTWRITEBYTECODE='1',PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',
                     PYTHONPATH=str(code/'src'),TMPDIR=tmp,TEMP=tmp,TMP=tmp)
            r=subprocess.run([sys.executable,'-B','-m','pytest','-p','no:cacheprovider','-q','-rs',*batch],cwd=code,env=env)
            if r.returncode:failed.append(index)
if failed:raise SystemExit('Lots à examiner '+str(failed))

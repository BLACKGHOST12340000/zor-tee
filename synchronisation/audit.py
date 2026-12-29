"""Local structural and runtime consistency. Run on a clean extract with Python >=3.11."""
import hashlib,importlib,os,sys,zipfile,tomllib,json,re
from pathlib import Path
root=Path(__file__).resolve().parents[1]
src=root/'src'
pkg=src/'zor_tee'
os.environ['ZOR_DIFFUSE']='0'
location=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else src
sys.path.insert(0,str(location))
from zor_tee import __version__,policy_anchor,unified_anchor,tawhid,guard,mizan,universal,axiome
def check(ok,label):
    if not ok:raise ValueError(label)
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
meta=tomllib.loads((root/'pyproject.toml').read_text())['project']
check(__version__==meta['version'] and __version__ in (root/'README.md').read_text() and __version__ in (root/'LIRE-DABORD.md').read_text(),'versions')
modules=sorted(pkg.glob('*.py'))
data=sorted(pkg.glob('*.json'))
for path in modules+data:
    live=location/'zor_tee'/path.name
    check(sha(path)==sha(live),path.name)
    if path in data:
        json.loads(path.read_bytes())
    else:
        name='zor_tee'+('' if path.stem=='__init__' else '.'+path.stem)
        mod=importlib.import_module(name)
        check(Path(mod.__file__).resolve()==live.resolve(),name)
for entry in meta['scripts'].values():
    name,func=entry.split(':')
    check(callable(getattr(importlib.import_module(name),func)),entry)
for f in ('antiamnesia','seed','diffuse','cascade','rag','multilingue','universal'):
    check('return "'+__version__+'"' in (pkg/(f+'.py')).read_text(),f)
m=json.loads((pkg/'documentary_1627_manifest.json').read_text())
ids=[]
for row in m['files']:
    path=pkg/row['name']
    check(sha(path)==row['sha256'],path.name)
    rows=json.loads(path.read_bytes())
    check(len(rows)==row['count'],path.name)
    ids.extend(o['id'] for o in rows)
check(len(set(ids))==len(ids)==m['count'],'documentary')
archives={'Mizan-13-Profondeur.pyz':('profondeur13',{'graphes.py':'Mizan-13-Profondeur.py','__main__.py':'lanceur.py','dossiers.py':'dossiers.py','equilibre.py':'equilibre.py'}),
'Mizan-Sans-Hote-11.pyz':('etude11',{'__main__.py':'sans_hote.py','mizan_auto.py':'../auto/mizan_auto.py',**{x:x for x in ['derive.py','ancien.py','autonome.py','protocole.py']}})}
for archive,(folder,files) in archives.items():
    with zipfile.ZipFile(root/archive) as z:
        check(sorted(z.namelist())==sorted(files),archive)
        for name,file in files.items():check(z.read(name)==(root/folder/file).read_bytes(),name)
checks={}
for file in ['MANIFEST-LOCAL.sha256','MIZAN.sha256','auto/SHA256SUMS.txt','etude11/final.sha256','etude11/protocole.sha256','etude03/gel.sha256','extension13/gel.sha256','contexte13/gel.sha256']:
    p=root/file
    base=p.parent if p.parent.name in ('auto','etude11') else root
    lines=p.read_text().splitlines()
    for line in lines:
        want,f=line.split('  ',1)
        check(sha(base/f)==want,f)
    checks[file]=len(lines)
plan=universal.plan(90,repo_root=str(root))
groups=[[a for a in s['cmd'] if a.startswith('tests/test_')] for s in plan if s['kind']=='pytest']
actual=sorted(x for group in groups for x in group)
expected=sorted(str(p.relative_to(root)) for p in (root/'tests').glob('test_*.py'))
check(actual==expected and max(map(len,groups))<=24 and len(plan)<=20,'plan')
check(axiome.verify_core() and axiome.verify_piliers(),'axiome')
link=unified_anchor.compute_unified_digest()
check(link['policy_sha256']==policy_anchor.policy_sha256() and link['tawhid_digest']==tawhid.tawhid_digest(),'anchors')
check(mizan._release_files()==mizan._START_FILES,'mizan')
v=guard.check('Une note.')
check(len(guard._LAYERS)==19 and len(v.layers)==20,'layers')
print(json.dumps(dict(version=__version__,python=sys.version.split()[0],modules=len(modules),documents=len(data),commands=len(meta['scripts']),documentary_ids=len(ids),archives=len(archives),checks=checks,plan=len(plan),batches=list(map(len,groups)),test_files=len(actual),layers=len(v.layers),policy=link['policy_sha256'],anchor=link['unified_sha256'],mizan=len(mizan._START_FILES)),indent=2))

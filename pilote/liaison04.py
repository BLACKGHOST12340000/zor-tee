"""Run with the old and new extracted roots as arguments. Temporary profiles only."""
import subprocess,os,tempfile,json,sys,secrets
from pathlib import Path
if len(sys.argv)==3:
    roots=[str(Path(r).resolve()) for r in sys.argv[1:]]
    with tempfile.TemporaryDirectory() as folder:
        key=secrets.token_hex(32)
        def run(root,receipt=''):
            return json.loads(subprocess.check_output([sys.executable,'-I','-B','-S',str(Path(__file__).resolve()),root,folder,receipt],input=key.encode()))
        previous,current=map(run,roots)
        if previous['binding']==current['binding']:raise RuntimeError('liaison inchangée')
        for i,root in enumerate(roots):
            for j,r in enumerate((previous,current)):
                result=run(root,r['receipt'])
                expected='ok' if i==j else 'identity_or_key'
                if result!=expected:raise RuntimeError('restauration inattendue')
                print(i,j,result)
elif len(sys.argv)==4:
    root=Path(sys.argv[1])
    sys.path.insert(0,str(root/'src'))
    os.environ['ZOR_DIFFUSE']='0'
    from zor_tee import mizan as m
    key=bytes.fromhex(sys.stdin.read())
    e,grid=m.decode_plan((root/'mizan/universel.json').read_bytes())
    folder=Path(sys.argv[2])
    if not sys.argv[3]:
        print(json.dumps(dict(binding=m.binding(e),receipt=m.save(folder,e,grid[0],key=key))))
    else:
        try:
            if m.restore(folder,e,sys.argv[3],key=key)!=grid[0]:raise RuntimeError('profil différent')
            print(json.dumps('ok'))
        except m.Refusal as ex:print(json.dumps(str(ex)))
else:raise SystemExit('deux racines requises')

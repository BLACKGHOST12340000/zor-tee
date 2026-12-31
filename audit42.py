"""Direct runner for the Guard subset only, without the pytest engine."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys,os,runpy,inspect,tempfile

def parametrize(keys,values,**options):
    if isinstance(keys,str):keys=keys.replace(" ","").split(",")
    def wrap(f):
        f.rows=[dict(old,**dict(zip(keys,[v] if len(keys)==1 else v,strict=True)))
                for old in getattr(f,'rows',[{}]) for v in values]
        return f
    return wrap

def execute(paths=None):
    total=bad=0
    for path in sorted(Path("tests").glob("test_guard*.py") if paths is None else paths):
        namespace=runpy.run_path(str(path))
        funcs=[]
        for name,obj in namespace.items():
            if name.startswith("test_"):funcs.append(obj)
            if name.startswith("Test") and inspect.isclass(obj):
                funcs.extend(getattr(obj(),k) for k in dir(obj) if k.startswith("test_"))
        n=0
        for f in funcs:
            for row in getattr(f,"rows",[{}]):
                n+=1
                try:
                    if "monkeypatch" in inspect.signature(f).parameters:
                        with patch.dict(os.environ):
                            f(**row,monkeypatch=SimpleNamespace(setenv=os.environ.__setitem__))
                    elif "tmp_path" in inspect.signature(f).parameters:
                        with tempfile.TemporaryDirectory(dir=".") as folder:
                            f(**row,tmp_path=Path(folder).resolve())
                    else:f(**row)
                except Exception as e:
                    bad+=1
                    print("FAIL",path,f.__name__,n,type(e).__name__,str(e)[:150])
        total+=n
        print(path,n,flush=True)
    print(total,"cases",bad,"failures")
    return bad

if __name__=="__main__":
    if not __debug__:raise RuntimeError("enable assertions")
    with patch.dict(sys.modules,pytest=SimpleNamespace(mark=SimpleNamespace(parametrize=parametrize))):
        sys.exit(bool(execute()))

"""Banc Linux isolé pour les tests ciblés du pilote 2. Utiliser sur une copie temporaire."""
import sys,os,ctypes as ct,errno,socket,tempfile,time,json
from pathlib import Path
kit=Path(__file__).resolve().parent
root=Path(sys.argv[1]).resolve()
mode=sys.argv[2]
out=kit/'results'
out.mkdir(exist_ok=True)
os.chdir(root)
home=tempfile.TemporaryDirectory(dir=kit)
os.environ.clear()
os.environ.update(HOME=home.name,TMPDIR=home.name,PATH='/usr/bin:/bin',PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',ZOR_DIFFUSE='0',LANG='C.UTF-8')
tempfile.tempdir=home.name
lib=ct.CDLL("libseccomp.so.2")
lib.seccomp_init.restype=ct.c_void_p
ctx=ct.c_void_p(lib.seccomp_init(0x7fff0000))
if not ctx: raise RuntimeError("seccomp_init")
for syscall in 'socket socketpair connect bind listen accept accept4 sendto sendmsg sendmmsg recvmsg recvfrom recvmmsg io_uring_setup'.split():
    nr=lib.seccomp_syscall_resolve_name(syscall.encode())
    if nr<0 or lib.seccomp_rule_add(ctx,0x50000|errno.EPERM,nr,0)!=0:raise RuntimeError(syscall)
if lib.seccomp_load(ctx)!=0: raise RuntimeError('seccomp_load')
lib.seccomp_release(ctx)
try: socket.socket()
except PermissionError: pass
else: raise RuntimeError("network isolation failed")
sys.path.insert(0,str(root))
sys.path.insert(0,str(root/'src'))
os.environ.update(PYTHONPATH=str(root/"src")+os.pathsep+str(root/"tests"),PYTHONDONTWRITEBYTECODE="1")
import inspect,importlib,contextlib,io,re,types,unittest.mock as mock,traceback
sys.path.insert(0,str(root/'tests'))
def param(names,rows,**kw):
 def wrap(f):
  keys=names if isinstance(names,tuple) else [x.strip() for x in names.split(',')]
  f.cases=[dict(a,**dict(zip(keys,(r,) if len(keys)==1 else r,strict=True))) for a in getattr(f,'cases',[{}]) for r in rows]
  return f
 return wrap
@contextlib.contextmanager
def raises(err,match=None):
 obj=types.SimpleNamespace()
 try:yield obj
 except err as e:
  obj.value=e
  if match:assert re.search(match,str(e)),str(e)
 else:raise AssertionError('expected '+str(err))
def fail(*args):raise AssertionError(args)
class MP(contextlib.ExitStack):
 def setattr(self,o,k,v,raising=True):self.enter_context(mock.patch.object(o,k,v,create=not raising))
 def delenv(self,k,raising=True):
  self.enter_context(mock.patch.dict(os.environ,{}))
  if raising:del os.environ[k]
  else:os.environ.pop(k,None)
 def setenv(self,k,v):self.enter_context(mock.patch.dict(os.environ,{k:v}))
 def chdir(self,p):self.enter_context(contextlib.chdir(p))
 def context(self):return MP()
sys.modules['pytest']=types.SimpleNamespace(mark=types.SimpleNamespace(parametrize=param),fixture=lambda f=None,**kw:f or (lambda f:f),raises=raises,fail=fail,skip=fail)
if mode!='tests':
 exec((kit/mode).read_text())
 sys.exit()
import collections
from zor_tee import guard
orig=guard.check
hits=collections.Counter()
seen=collections.Counter()
def counted(*a,**kw):
 v=orig(*a,**kw)
 for name,item in v.layers.items():
  seen[name]+=1
  if not item.passed:hits[name]+=1
 return v
guard.check=counted
for path in sorted(set(p for pat in sys.argv[3:] for p in Path('tests').glob(pat))):
 try:mod=importlib.import_module(path.stem)
 except Exception:traceback.print_exc();continue
 for name,C in list(vars(mod).items()):
  if name.startswith("Test") and inspect.isclass(C):
   for method in vars(C):
    if method.startswith("test_"):setattr(mod,"test_"+name+"_"+method,getattr(C(),method))
 for k,f in vars(mod).copy().items():
  if not k.startswith('test_') or not callable(f):continue
  for j,row in enumerate(getattr(f,'cases',[{}])):
   tag=f'{path.stem}.{k}.{j}'
   try:
    with MP() as mp,tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()) as buf:
     args=dict(row,monkeypatch=mp,tmp_path=Path(d),capsys=types.SimpleNamespace(readouterr=lambda:types.SimpleNamespace(out=buf.getvalue())))
     if "terrain_review_fixture" in inspect.signature(f).parameters:args["terrain_review_fixture"]=importlib.import_module("conftest").terrain_review_fixture()
     if hasattr(mod,'clean_cache'):mod.clean_cache(mp)
     f(**{a:args[a] if a in args else getattr(mod,a)(mp) for a in inspect.signature(f).parameters})
    print('OK',tag,flush=True)
   except Exception:print('ERR',tag,flush=True);traceback.print_exc()

print(json.dumps({k:[seen[k],hits[k]] for k in sorted(seen)}))

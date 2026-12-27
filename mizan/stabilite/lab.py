"""Linux, libseccomp. Use only on a temporary copy. See qualification_locale/README.md."""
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
if mode=='tests':
    sys.path.insert(1,str(kit.parent/'offline'))
    import pytest
    files=sys.argv[3:] or ['tests']
    sys.exit(pytest.main(['-p','no:cacheprovider','--color=no','-rfEs','-q','--tb=short']+files))
import runpy
assert mode in ('longrun','drift','profile_turn','timing','core','host','repeat','bench')
runpy.run_path(str(kit/(mode+'.py')),init_globals={'root':root,'kit':kit,'out':out,'tmp':Path(home.name)})

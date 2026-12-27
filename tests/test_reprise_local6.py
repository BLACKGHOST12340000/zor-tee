"""Three abrupt process exits on disposable local state."""
import os,sys,secrets,subprocess
from pathlib import Path
import pytest
import inspecter_reprise
from zor_tee import mizan as m

@pytest.mark.parametrize("phase",["flush","before","after"])
def test_exit_and_retry(phase,tmp_path):
    root=Path(m.__file__).parents[2]
    key=secrets.token_bytes(32)
    script="""
import os,sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/"src"))
from zor_tee import mizan as m
e,p=m.decode_plan(Path("mizan/universel.json").read_bytes())
phase=sys.argv[1]
original=m.disk.SnapshotWriter.replace
def swap(self,*args):
    if phase=="before":os._exit(77)
    original(self,*args)
    os._exit(77)
if phase=="flush":m.disk.flush_file=lambda *_:os._exit(77)
else:m.disk.SnapshotWriter.replace=swap
m.save(sys.argv[2],e,p[0],key=sys.stdin.buffer.read(32))
"""
    r=subprocess.run([sys.executable,"-I","-B","-S","-c",script,phase,str(tmp_path)],
                     input=key,cwd=root,timeout=120)
    assert r.returncode==77
    files=set(tmp_path.iterdir())
    info=inspecter_reprise.inspect(tmp_path)
    assert set(tmp_path.iterdir())==files
    assert info["temporary"]==int(phase!="after")
    assert info["receipts"]==int(phase=="after")
    e,p=m.decode_plan((root/"mizan/universel.json").read_bytes())
    receipt=m.save(tmp_path,e,p[0],key=key)
    assert m.restore(tmp_path,e,receipt,key=key)==p[0]
    assert inspecter_reprise.inspect(tmp_path)["receipts"]==1


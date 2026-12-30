import pytest
from concurrent.futures import ThreadPoolExecutor
from zor_tee import update_notice as u
REAL_FETCH = u._fetch


def raw(v):
    return f'[project]\nname = "zor-tee"\nversion = "{v}"\n'.encode()


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    monkeypatch.delenv("ZOR_NOTICE_ACK", raising=False)
    monkeypatch.delenv("ZOR_NOTICE_DIR", raising=False)
    monkeypatch.setenv("ZOR_UPDATE_CHECK","1")
    monkeypatch.setattr(u, "_fetch", lambda: (u._read("mock"), "a"*40))
    monkeypatch.setattr(u,"__version__","11.21.0")
    monkeypatch.setattr(u,"_announced",None)
    monkeypatch.setattr(u,"_cache",None)
    monkeypatch.setattr(u,"_until",0)


@pytest.mark.parametrize("v,status",[("11.9.0","local_ahead"),("11.21.0","current"),("11.22.0","available")])
def test_versions(v,status):
    assert u._parse(raw(v))["status"]==status


@pytest.mark.parametrize("data",[b"bad",b"\xff",raw("12.1.0")+b'version="12.2.0"',raw("12.0.0-rc"),raw("12.0.0").replace(b"zor-tee",b"other"),b"X"*65537])
def test_invalid(monkeypatch,data):
    monkeypatch.setattr(u,"_read",lambda url:data)
    assert u.check()["status"]=="unavailable"


def test_once(monkeypatch):
    calls=[]
    monkeypatch.setattr(u,"_read",lambda url:calls.append(1) or raw("11.22.0"))
    with ThreadPoolExecutor(12) as pool:
        rows=list(pool.map(lambda _:u.check(once=True),range(300)))
    assert len(calls)==1 and sum("message" in x for x in rows)==1
    monkeypatch.setattr(u,"_until",0)
    monkeypatch.setattr(u,"_read",lambda url:raw("11.23.0"))
    assert "11.23.0" in u.check(once=True)["message"]


def test_retry(monkeypatch):
    clock=[0]
    monkeypatch.setattr(u.time,"monotonic",lambda:clock[0])
    monkeypatch.setattr(u,"_read",lambda url:1/0)
    assert u.check()["status"]=="unavailable"
    monkeypatch.setattr(u,"_read",lambda url:raw("12.0.0"))
    clock[0]=299
    assert u.check()["status"]=="unavailable"
    clock[0]=300
    assert u.check()["status"]=="available"


def test_mcp(monkeypatch,tmp_path):
    import sys,types
    from zor_tee import terrain_chat as t
    class Stub:
        def __init__(self,*a,**kw): self.tools={}
        def tool(self):
            def add(f):
                self.tools[f.__name__]=f
                return f
            return add
    for name in ("mcp","mcp.server","mcp.server.fastmcp"):
        monkeypatch.setitem(sys.modules,name,types.ModuleType(name))
    sys.modules["mcp.server.fastmcp"].FastMCP=Stub
    monkeypatch.setattr(u,"_read",lambda url:raw("11.22.0"))
    start=t.mcp_server().tools["terrain_start"]
    assert "message" in start("historical",1)["update"]
    assert "message" not in start("historical",1)["update"]
    monkeypatch.setenv("ZOR_NOTICE_DIR",str(tmp_path))
    monkeypatch.setenv("ZOR_NOTICE_ACK","1")
    tools=t.mcp_server().tools
    latest=tools["terrain_start"]("historical",1)["update"]["latest"]
    assert tools["terrain_ack_update"](latest)["acknowledged"]
    assert "message" not in tools["terrain_start"]("historical",1)["update"]
    monkeypatch.delenv("ZOR_UPDATE_CHECK")
    monkeypatch.setattr(u,"_read",lambda url:pytest.fail("network"))
    assert "update" not in start("historical",1)


def test_persistent_notice(tmp_path,monkeypatch):
    monkeypatch.setenv("ZOR_NOTICE_DIR",str(tmp_path))
    monkeypatch.setattr(u,"_read",lambda url:raw("11.22.0"))
    assert "message" in u.check(once=True)
    monkeypatch.setattr(u,"_announced",None)
    assert "message" not in u.check(once=True)
    monkeypatch.setattr(u,"_until",0)
    monkeypatch.setattr(u,"_read",lambda url:raw("11.23.0"))
    assert "message" in u.check(once=True)
    assert (tmp_path/"zor-announced.txt").read_text()=="11.23.0"


def test_corrupt_state(tmp_path,monkeypatch):
    monkeypatch.setenv("ZOR_NOTICE_DIR",str(tmp_path))
    (tmp_path/"zor-announced.txt").write_text("bad")
    monkeypatch.setattr(u,"_read",lambda url:raw("12.0.0"))
    r=u.check(once=True)
    assert "message" in r and r["persistence"]=="unavailable"


def test_claim_concurrent(tmp_path):
    with ThreadPoolExecutor(8) as pool:
        assert sum(pool.map(lambda _:u._claim(tmp_path,"12.0.1"),range(100)))==1


def test_receipt_across_restarts(monkeypatch,tmp_path):
    monkeypatch.setenv("ZOR_NOTICE_DIR",str(tmp_path))
    monkeypatch.setenv("ZOR_NOTICE_ACK","1")
    monkeypatch.setattr(u,"_read",lambda url:raw("11.22.0"))
    assert u.pending()["ack_required"]
    monkeypatch.setattr(u,"_cache",None)
    assert u.pending()["ack_required"]
    assert not u.acknowledge("99.0.0")["acknowledged"]
    assert u.acknowledge("11.22.0")["acknowledged"]
    monkeypatch.setattr(u,"_cache",None)
    assert "message" not in u.pending()
    monkeypatch.setattr(u,"_cache",None)
    monkeypatch.setattr(u,"_read",lambda url:raw("11.23.0"))
    assert u.pending()["ack_required"]
    assert not u.acknowledge("11.22.0")["acknowledged"]
    assert u.pending()["ack_required"]


def test_no_directory(monkeypatch):
    monkeypatch.setenv("ZOR_NOTICE_ACK","1")
    monkeypatch.setattr(u,"_read",lambda url:raw("11.22.0"))
    assert u.pending()["persistence"]=="unavailable"
    assert not u.acknowledge("11.22.0")["acknowledged"]


def test_300_disrupted_deliveries(monkeypatch,tmp_path):
    monkeypatch.setenv("ZOR_NOTICE_DIR",str(tmp_path))
    monkeypatch.setenv("ZOR_NOTICE_ACK","1")
    for i in range(300):
        version=f"12.0.{i}"
        monkeypatch.setattr(u,"_read",lambda url:raw(version))
        u._cache=None
        assert u.pending()["ack_required"]
        u._cache=None
        assert u.pending()["latest"]==version
        assert not u.acknowledge(f"13.0.{i}")["acknowledged"]
        assert u.acknowledge(version)["acknowledged"]
        u._cache=None
        assert "message" not in u.pending()


def test_pinned_terminal(monkeypatch,tmp_path):
    import io,json
    class Console(io.StringIO):
        def isatty(self):return True
    stream=Console()
    monkeypatch.setenv("ZOR_NOTICE_DIR",str(tmp_path))
    monkeypatch.setenv("ZOR_NOTICE_ACK","1")
    monkeypatch.setattr(u,"_fetch",REAL_FETCH)
    sha="b"*40
    data={u.HEAD:json.dumps({"ref":"refs/heads/master","object":{"type":"commit","sha":sha}}).encode(),
          u.RAW+sha+"/pyproject.toml":raw("11.22.0")}
    monkeypatch.setattr(u,"_read",data.__getitem__)
    u.terminal_notice(stream)
    u.terminal_notice(stream)
    assert stream.getvalue().count(u.REPO+"/archive/"+sha+".zip")==1
    assert (tmp_path/"zor-ack.txt").read_text()=="11.22.0"


@pytest.mark.parametrize("value",["bad", "f"*39, "f"*41, "a"*40+"/bad"])
def test_bad_ref(monkeypatch,value):
    import json
    monkeypatch.setattr(u,"_fetch",REAL_FETCH)
    def read(url):
        assert url==u.HEAD
        return json.dumps({"ref":"refs/heads/master","object":{"type":"commit","sha":value}}).encode()
    monkeypatch.setattr(u,"_read",read)
    assert u.check()["status"]=="unavailable"


def test_noninteractive(monkeypatch):
    import io
    monkeypatch.setattr(u,"_read",lambda url:pytest.fail("no network"))
    u.terminal_notice(io.StringIO())


def test_only_offered_version_for_same_agent(monkeypatch,tmp_path):
    monkeypatch.setenv("ZOR_NOTICE_ACK","1")
    monkeypatch.setenv("ZOR_NOTICE_DIR",str(tmp_path))
    monkeypatch.setattr(u,"_read",lambda url:raw("12.0.0"))
    assert u.check()["status"]=="available"
    assert not u.acknowledge("12.0.0")["acknowledged"]
    assert u.pending()["ack_required"]
    other=tmp_path/"agent2"
    other.mkdir()
    monkeypatch.setenv("ZOR_NOTICE_DIR",str(other))
    assert not u.acknowledge("12.0.0")["acknowledged"]
    assert not (other/"zor-ack.txt").exists()
    assert u.pending()["ack_required"]
    assert u.acknowledge("12.0.0")["acknowledged"]


def test_ref_duplicate(monkeypatch):
    monkeypatch.setattr(u,"_fetch",REAL_FETCH)
    monkeypatch.setattr(u,"_read",lambda url:b'{"ref":"other","ref":"refs/heads/master","object":{"type":"commit","sha":"'+b'a'*40+b'"}}' if url==u.HEAD else raw("12.0.0"))
    assert u.check()["status"]=="unavailable"


def test_false_project_in_string(monkeypatch):
    monkeypatch.setattr(u,"_read",lambda url:b'note = """\n'+raw("12.0.0")+b'"""\n')
    assert u.check()["status"]=="unavailable"


def test_terminal_closed():
    import io
    stream=io.StringIO()
    stream.close()
    u.terminal_notice(stream)


def test_expired_confirmation(monkeypatch,tmp_path):
    monkeypatch.setenv("ZOR_NOTICE_ACK","1")
    monkeypatch.setenv("ZOR_NOTICE_DIR",str(tmp_path))
    monkeypatch.setattr(u,"_read",lambda url:raw("12.0.0"))
    assert u.pending()["ack_required"]
    monkeypatch.setattr(u,"_until",0)
    assert not u.acknowledge("12.0.0")["acknowledged"]
    assert u.check()["status"]=="available"
    assert not u.acknowledge("12.0.0")["acknowledged"]

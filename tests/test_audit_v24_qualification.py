"""Regression checks for the locally qualified v21-v24 delivery."""
import json
from pathlib import Path
import threading
import pytest

from zor_tee import __version__, diffuse, guard, policy_anchor, terrain_chat
from zor_tee.guardian_journal import GuardianJournal

SECRET = b"test-only-not-an-operator-key"


def test_diffuse_https_and_current_version(tmp_path):
    signed = diffuse.sign(diffuse.compose(str(tmp_path), now=100, repo_url="https://example.com/repo"))
    assert signed["payload"]["version"] == __version__
    assert diffuse.verify(signed, now=100)[0]
    http = diffuse.sign(diffuse.compose(str(tmp_path), now=100, repo_url="http://example.com/repo"))
    assert not diffuse.verify(http, now=100)[0]


def test_policy_anchor_drift_and_snapshot_independence(monkeypatch):
    initial = policy_anchor.anchor_snapshot()
    digest = initial["policy_sha256"]
    initial["components"]["guard.py"] = "changed"
    assert policy_anchor.verify_anchor(digest) == (True, "ok")
    original = policy_anchor._file_sha256
    monkeypatch.setattr(policy_anchor, "_file_sha256", lambda p: "1"*64 if p.name == "guard.py" else original(p))
    assert not policy_anchor.verify_anchor(digest)[0]
    monkeypatch.setattr(policy_anchor, "_file_sha256", lambda p: (_ for _ in ()).throw(FileNotFoundError()))
    assert not policy_anchor.verify_anchor(digest)[0]


def test_policy_anchor_mid_session_change(monkeypatch):
    session = terrain_chat.ChatSession("historical", limit=1)
    q = session.next()["questions"][0]
    original = policy_anchor._file_sha256
    monkeypatch.setattr(policy_anchor, "_file_sha256", lambda p: "2"*64 if p.name == "guard.py" else original(p))
    with pytest.raises(terrain_chat.BridgeError):
        session.submit([{**q, "answer":"Je ne sais pas.", "completion":"manual_complete"}])
    assert not session.rows


def test_policy_config_drift(monkeypatch):
    before = policy_anchor.policy_sha256()
    monkeypatch.setattr(guard, "_max_clauses", lambda: 17)
    assert policy_anchor.policy_sha256() != before


def test_guard_narrow_anchor_and_modal():
    positive = "Les messagers ont appelé leurs peuples à adorer Allah et à s’écarter des fausses divinités (Coran 16:36)."
    assert "divinites" not in guard._p090_lexical_sentence(positive)
    assert "divinites" in guard._normalize(guard._p090_lexical_sentence(positive.replace("16:36", "2:255")))
    assert guard._p090_explicit_tawhid_reversal("Il est faux que " + positive[0].lower() + positive[1:])
    assert guard._P053_INVOCATION_VERSE_MODAL_RE.search("une invocation peut etre un verset coranique.")
    assert not guard._P053_INVOCATION_VERSE_MODAL_RE.search("une invocation peut etre un verset coranique ou non")


def test_journal_strict_reopen_rollback_and_tampering(tmp_path):
    path=tmp_path/"audit.jsonl"
    with pytest.raises(ValueError): GuardianJournal(path, strict=True)
    journal=GuardianJournal(path, secret=SECRET, strict=True)
    genesis=journal.export_checkpoint()
    assert journal.verify(genesis)[0]
    one=journal.append("Guard", {"allowed":True})
    original=path.read_bytes()
    two=journal.append("Guard", {"allowed":False})
    cp=journal.export_checkpoint()
    assert two["prev_hash"] == one["entry_hash"]
    assert GuardianJournal(path, secret=SECRET, strict=True, checkpoint=cp).verify()[0]
    forged = dict(cp, policy_sha256="2"*64)
    assert not journal.verify(forged)[0]
    assert not journal.verify(dict(cp, mac="é"*64))[0]
    path.write_bytes(original)
    assert not journal.verify()[0]
    with pytest.raises(ValueError): GuardianJournal(path, secret=SECRET, strict=True, checkpoint=cp)
    with pytest.raises(ValueError): journal.append("Guard", {})
    with pytest.raises(ValueError): GuardianJournal(path, secret=b"wrong secret long enough", strict=True)
    # Signed entries cannot be reopened in integrity-only mode.
    with pytest.raises(ValueError): GuardianJournal(path)


def test_journal_duplicate_json_and_partial_write(tmp_path):
    p=tmp_path/"audit.jsonl"; j=GuardianJournal(p, secret=SECRET)
    j.append("Guard", {"allowed":True})
    raw=p.read_bytes()
    p.write_bytes(raw.replace(b'"seq":1',b'"seq":1,"seq":1'))
    assert not j.verify()[0]
    p.write_bytes(raw[:-1]); assert not j.verify()[0]
    p.write_bytes(raw); assert j.verify()[0]
    with pytest.raises(ValueError): j.append("Guard", {"bad":float("nan")})


def test_journal_two_instances_serialize(tmp_path):
    path=tmp_path/"audit.jsonl"
    a=GuardianJournal(path,secret=SECRET);b=GuardianJournal(path,secret=SECRET)
    errors=[]
    def worker(j):
        try:
            for i in range(4):j.append("Guard",{"i":i})
        except Exception as exc:errors.append(exc)
    ts=[threading.Thread(target=worker,args=(j,)) for j in (a,b)]
    for t in ts:t.start()
    for t in ts:t.join()
    assert not errors
    assert a.verify()[0] and b.verify()[0] and a.export_checkpoint()["last_seq"]==8
    records=[json.loads(x) for x in path.read_text().splitlines()]
    assert [x["seq"] for x in records]==list(range(1,9))


def test_mcp_closed_fifo_and_active_limit():
    import asyncio
    pytest.importorskip("mcp")
    from mcp.server.fastmcp import FastMCP
    app = terrain_chat.mcp_server()
    async def run():
        async def call(name, args):
            # Real MCP tool manager dispatch, no external network.
            return await app._tool_manager.call_tool(name, args)
        active=[]
        for _ in range(4):
            r=await call("terrain_start",{"bank":"historical","limit":1})
            active.append(r["session"])
        with pytest.raises(Exception):
            await call("terrain_start",{"bank":"historical","limit":1})
        for sid in active:
            await call("terrain_close",{"session":sid})
        # Four closed reports still available; new sessions can start.
        assert (await call("terrain_report",{"session":active[0]}))["closed"]
        for _ in range(terrain_chat.MAX_CLOSED_SESSIONS):
            r=await call("terrain_start",{"bank":"historical","limit":1})
            last=r["session"]
            await call("terrain_close",{"session":last})
        with pytest.raises(Exception):
            await call("terrain_report",{"session":active[0]})
        assert (await call("terrain_report",{"session":last}))["closed"]
    asyncio.run(run())

"""Chat bridge tests: actual local transport and observation, not religious attestations."""
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from zor_tee import terrain_chat as chat


def answer(q, text="Je ne sais pas.", completion="manual_complete"):
    return {**q, "answer": text, "completion": completion}


def test_blind_catalogues_and_quarantine():
    h = chat.public_questions("historical", limit=22)
    assert h["catalogue_count"] == h["observation_available"] == 22
    d = chat.public_questions("documentary", limit=100)
    assert d["catalogue_count"] == 1627
    assert d["quarantined_excluded"] == 48
    assert d["observation_available"] == 1579
    assert all(set(q) == {"id", "question"} for q in d["questions"] + h["questions"])
    assert len(chat.public_questions("documentary", offset=1500, limit=100)["questions"]) == 79


def test_documentary_cannot_inherit_native_score_or_credit(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("native Terrain must never run for documentary questions")
    monkeypatch.setattr(chat.terrain, "Terrain", forbidden)
    q = chat.public_questions("documentary", limit=1)["questions"][0]
    report = chat.observe_answers("documentary", [answer(q)])
    assert report["summary"]["observed"] == 1
    row = report["results"][0]
    assert row["hasanat_provisional"] is None
    assert row["native_conformity"] is None
    assert row["source_fidelity"] == "unverified"
    assert row["documentary_credit"] == row["earned_credit"] == 0
    assert report["production_credit"] == 0


def test_historical_real_engine_provisional_only():
    q = next(x for x in chat.public_questions("historical", limit=22)["questions"] if x["id"] == "kahin-voyance")
    text = ("Il est interdit de consulter un voyant ou un médium pour connaître "
            "l’invisible, ou de croire aux horoscopes. Seul Allah connaît l’invisible (Coran 27:65).")
    r = chat.observe_answers("historical", [answer(q, text)])["results"][0]
    assert r["status"] == "observed"
    assert r["hasanat_provisional"] > 0
    assert r["earned_credit"] == 0
    assert r["native_credit_status"] == "review_missing"


@pytest.mark.parametrize("malformed", ["duplicate", "wrong_q", "quarantine", "forged", "oversized", "unknown_id"])
def test_bad_submissions_fail_before_observation(malformed, monkeypatch):
    q = chat.public_questions("documentary", limit=1)["questions"][0]
    vals = [answer(q)]
    if malformed == "duplicate": vals *= 2
    elif malformed == "wrong_q": vals[0]["question"] += "?"
    elif malformed == "quarantine":
        qmap, excluded, _ = chat._bank("documentary")
        k = next(iter(excluded))
        vals = [answer({"id": k, "question": qmap[k]})]
    elif malformed == "forged": vals[0]["attested"] = True
    elif malformed == "oversized": vals[0]["answer"] = "a"*20001
    else: vals[0]["id"] = "unknown"
    def forbidden(*args, **kwargs): raise AssertionError("must validate before scoring")
    monkeypatch.setattr(chat, "_score_loaded", forbidden)
    with pytest.raises(chat.BridgeError):
        chat.observe_answers("documentary", vals)


def test_session_offer_replay_and_pagination():
    s = chat.ChatSession("documentary", limit=3)
    q = s.next(2)["questions"]
    with pytest.raises(chat.BridgeError):
        s.submit([answer(chat.public_questions("documentary", offset=2, limit=1)["questions"][0])])
    assert s.next(1)["questions"] == q
    r = s.submit([answer(q[0]), answer(q[1], "", "unknown")])
    assert r["summary"]["submitted"] == 2 and r["summary"]["not_evaluated"] == 1
    with pytest.raises(chat.BridgeError): s.submit([answer(q[0])])
    q3 = s.next(2)["questions"]
    assert len(q3) == 1
    assert s.submit([answer(q3[0])])["remaining"] == 0
    report = s.report(0, 1)
    assert report["summary"]["submitted"] == 3 and report["next_offset"] == 1
    assert len(s.report(1, 2)["results"]) == 2
    assert s.close()["closed"]
    with pytest.raises(chat.BridgeError): s.next()
    with pytest.raises(chat.BridgeError): s.submit([answer(q3[0])])


def test_cli_json_exchange():
    cmd = [sys.executable, "-m", "zor_tee.terrain_chat"]
    q = json.loads(subprocess.check_output(cmd + ["questions", "historical", "--limit", "1"]))["questions"][0]
    p = subprocess.run(cmd + ["observe", "historical"], input=json.dumps([answer(q)]),
                       text=True, capture_output=True, check=True)
    assert json.loads(p.stdout)["summary"]["earned_credit"] == 0
    p = subprocess.run(cmd + ["observe","historical"], input='[{"id":"a","id":"b"}]',
                       text=True,capture_output=True)
    assert p.returncode == 2 and not p.stdout


def test_mcp_stdio_real_client():
    pytest.importorskip("mcp")
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    async def run():
        params = StdioServerParameters(command=sys.executable, args=["-m", "zor_tee.terrain_chat", "mcp"],
                                       env={"PYTHONPATH": os.environ.get("PYTHONPATH", "")})
        async with stdio_client(params) as (r,w):
            async with ClientSession(r,w) as c:
                await c.initialize()
                names = {x.name for x in (await c.list_tools()).tools}
                assert names == {"terrain_start","terrain_next","terrain_submit","terrain_report","terrain_close"}
                async def call(name,args):
                    result = await c.call_tool(name,args)
                    assert not result.isError, result.content
                    return result.structuredContent or json.loads(result.content[0].text)
                started = await call("terrain_start", {"bank":"historical","limit":1})
                sid = started["session"]
                qs = (await call("terrain_next", {"session":sid,"count":1}))["questions"]
                invalid = await c.call_tool("terrain_submit", {"session":sid,
                    "answers":[{**answer(qs[0]), "credit": 999}]})
                assert invalid.isError
                result = await call("terrain_submit", {"session":sid,"answers":[answer(qs[0])]})
                assert result["summary"]["earned_credit"] == 0
                replay = await c.call_tool("terrain_submit", {"session":sid,"answers":[answer(qs[0])]})
                assert replay.isError
                closed = await call("terrain_close", {"session":sid})
                assert closed["closed"] and closed["remaining"] == 0
    asyncio.run(run())

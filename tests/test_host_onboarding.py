import copy
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from zor_tee import host_onboarding as ob

def make(sample="generation", **changes):
    data = copy.deepcopy(ob.SAMPLES[sample])
    data.update(changes)
    return data

def test_first_start_gives_ordered_actionable_gaps():
    profile = make()
    original = copy.deepcopy(profile)
    r = ob.plan(profile)
    assert r["status"] == "integration_gaps"
    assert profile == original
    assert [n["capability"] for n in r["next_steps"]] == ["evidence", "claims", "review", "revision"]
    assert [n["role"] for n in r["next_steps"]] == ["host", "model_proposal", "independent_reviewer", "model_proposal"]
    assert r["active"] is r["runtime_verified"] is False

@pytest.mark.parametrize("profile,status", [("manual_chat","manual_only"), ("unknown","unknown_host")])
def test_chat_or_unknown_cannot_claim_live_hook(profile,status):
    r=ob.plan(make("declared_all",profile=profile))
    assert r["status"]==status and r["capabilities"]["before_display"] != "declared"
    assert r["active"] is r["runtime_verified"] is False

def test_all_declared_still_requires_independent_canary():
    r = ob.plan(make("declared_all"))
    assert r["status"] == "observation_candidate"
    assert r["next_steps"][0]["capability"] == "host_canary"
    assert r["active"] is r["runtime_verified"] is False

@pytest.mark.parametrize("manifest,status", [
    (None,"invalid_manifest"), ([],"invalid_manifest"), ({},"invalid_manifest"),
    (make(contract=True),"invalid_manifest"), (make(contract=2),"unsupported_contract"),
    (make(diagnostic=False),"diagnostic_disabled"), (make(diagnostic=1),"invalid_manifest"),
    (make(profile="openai"),"invalid_manifest"), (make(profile=[]),"invalid_manifest"),
    (make(capabilities={"review":"verified"}),"invalid_manifest"),
    (make(capabilities={"before_display":True}),"invalid_manifest"),
    (make(capabilities={"review":{"approved":True}}),"invalid_manifest"),
    (make(capabilities={"input":"untrusted"}),"invalid_manifest"),
    (make(capabilities=None),"invalid_manifest"),
    (make(api_key="DO_NOT_ECHO"),"invalid_manifest"),
])
def test_strict_versioned_input(manifest,status):
    r=ob.plan(manifest)
    assert r["status"]==status and r["next_steps"]==[]
    assert r["active"] is r["runtime_verified"] is False
    assert "DO_NOT_ECHO" not in json.dumps(r)

def test_all_2916_profiles_only_explicit_host_with_all_hooks_may_be_candidate():
    for profile, states in itertools.product(sorted(ob.PROFILES), itertools.product(sorted(ob.VALUES), repeat=6)):
        caps = dict(zip((x[0] for x in ob.STEPS), states))
        r=ob.plan(make(profile=profile, capabilities=caps))
        expected=profile in ("api_wrapper","local_service") and set(states)=={"declared"}
        assert (r["status"]=="observation_candidate") is expected
        assert r["active"] is r["runtime_verified"] is False

def cli(tmp_path, data, args=()):
    env={**os.environ,"HOME":str(tmp_path),"PYTHONDONTWRITEBYTECODE":"1"}
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1]/"src")
    return subprocess.run([sys.executable,"-m","zor_tee.host_onboarding",*args],input=data,
                          cwd=tmp_path,env=env,capture_output=True,timeout=10)

@pytest.mark.parametrize("sample,status", [
    ("chat","manual_only"),("generation","integration_gaps"),("declared_all","observation_candidate")])
def test_demo_cli_is_passive(tmp_path,sample,status):
    p=cli(tmp_path,b"",("--demo",sample))
    assert p.returncode==0 and not p.stderr and json.loads(p.stdout)["status"]==status
    assert list(tmp_path.iterdir())==[]

@pytest.mark.parametrize("body,status", [
    (b"{", "invalid_manifest"),
    (b'{"contract":1,"contract":2}', "invalid_manifest"),
    (b"\xff", "invalid_manifest"),
    (b"["*2000+b"]"*2000, "invalid_manifest"),
    (b"NaN","invalid_manifest"),
    (b" "*(ob.MAX_BYTES+1),"manifest_too_large"),
])
def test_bad_file_cli_returns_controlled_error_without_side_effect(tmp_path,body,status):
    p=cli(tmp_path,body)
    assert p.returncode==2 and not p.stderr and json.loads(p.stdout)["status"]==status
    assert list(tmp_path.iterdir())==[]

def test_stdin_cli_matches_python_api(tmp_path):
    p=cli(tmp_path,json.dumps(make()).encode("utf-8"))
    assert p.returncode==0 and not p.stderr and json.loads(p.stdout)==ob.plan(make())
    assert list(tmp_path.iterdir())==[]

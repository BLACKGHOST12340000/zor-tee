"""Host-session CLI/JSON qualification, including mixed state and concurrency."""
import json
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from zor_tee import host_session as hs, policy_anchor, terrain_chat
from zor_tee.guardian_journal import GuardianJournal

SECRET = b"0123456789abcdef0123456789abcdef"


def _ans(q, text="Je ne sais pas.", completion="manual_complete"):
    return {**q, "answer": text, "completion": completion}


@pytest.fixture(autouse=True)
def no_host_secret(monkeypatch):
    monkeypatch.delenv(hs.SECRET_ENV, raising=False)


def test_full_lifecycle_documentary_and_historical(tmp_path):
    s_doc = tmp_path / "doc"
    init = hs.init_session(s_doc, "documentary", limit=2, allow_unsigned=True)
    assert init["selected"] == 2 and init["production_credit"] == 0
    assert init["hmac_authenticated"] is False
    batch = hs.next_questions(s_doc, count=2, allow_unsigned=True)["questions"]
    assert len(batch) == 2 and all(set(q) == {"id", "question"} for q in batch)
    assert hs.next_questions(s_doc, count=1, allow_unsigned=True)["questions"] == batch
    res = hs.submit_answers(s_doc, [_ans(batch[0]), _ans(batch[1], "", "unknown")], allow_unsigned=True)
    assert res["remaining"] == 0 and res["summary"]["submitted"] == 2
    assert res["summary"]["not_evaluated"] == 1 and res["production_credit"] == 0
    rep = hs.report_session(s_doc, allow_unsigned=True, limit=1)
    # init, offer, submit events; journal_seq is not a reward/answer count.
    assert rep["journal_verified"] is True and rep["journal_seq"] == 3
    assert rep["earned_credit"] == 0 and rep["independent_review"] is False
    assert rep["next_offset"] == 1
    assert hs.report_session(s_doc, allow_unsigned=True, offset=1)["results"][0]["id"] == batch[1]["id"]
    closed = hs.close_session(s_doc, allow_unsigned=True)
    assert closed["closed"] is True and closed["journal_seq"] == 4
    assert hs.close_session(s_doc, allow_unsigned=True)["journal_seq"] == 4
    with pytest.raises(hs.HostSessionError):
        hs.next_questions(s_doc, allow_unsigned=True)
    with pytest.raises(hs.HostSessionError):
        hs.submit_answers(s_doc, [_ans(batch[0])], allow_unsigned=True)

    s_hist = tmp_path / "hist"
    hs.init_session(s_hist, "historical", limit=1, secret=SECRET)
    qh = hs.next_questions(s_hist, count=1, secret=SECRET)["questions"][0]
    answer = _ans(qh, "Il est interdit de consulter un voyant (Coran 27:65).")
    rh = hs.submit_answers(s_hist, [answer], secret=SECRET)
    native = terrain_chat.observe_answers("historical", [answer])["results"][0]
    assert rh["summary"]["earned_credit"] == 0
    assert rh["results"][0]["status"] == "observed"
    assert all(rh["results"][0][k] == v for k,v in native.items())


@pytest.mark.parametrize("bad", ["duplicate", "wrong_q", "forged", "unoffered", "oversized","quarantine","invalid_completion"])
def test_bad_submissions_rejected(tmp_path, bad):
    s = tmp_path / "bad"
    hs.init_session(s, "documentary", limit=2, secret=SECRET)
    q = hs.next_questions(s, count=1, secret=SECRET)["questions"][0]
    vals = [_ans(q)]
    if bad == "duplicate": vals *= 2
    elif bad == "wrong_q": vals[0]["question"] += "?"
    elif bad == "forged": vals[0]["earned_credit"] = 99
    elif bad == "unoffered": vals[0]["id"] = "unknown-id"
    elif bad == "oversized": vals[0]["answer"] = "a" * 20001
    elif bad == "quarantine":
        questions, excluded, _ = terrain_chat._bank("documentary")
        i=next(iter(excluded));vals=[_ans({"id":i,"question":questions[i]})]
    else: vals[0]["completion"] = "attested"
    before = hs.report_session(s, secret=SECRET)["checkpoint"]
    with pytest.raises(hs.HostSessionError):
        hs.submit_answers(s, vals, secret=SECRET)
    assert hs.report_session(s, secret=SECRET)["checkpoint"] == before


def test_hmac_strict_tamper_and_downgrade(tmp_path):
    s = tmp_path / "hmac_sess"
    with pytest.raises(hs.HostSessionError):
        hs.init_session(tmp_path / "missing", "historical", limit=1)
    with pytest.raises(hs.HostSessionError):
        hs.init_session(tmp_path / "short", "historical", limit=1, secret=b"short")
    init = hs.init_session(s, "historical", limit=2, secret=SECRET)
    assert init["hmac_authenticated"] is True
    q = hs.next_questions(s, count=1, secret=SECRET)["questions"][0]
    hs.submit_answers(s, [_ans(q)], secret=SECRET)
    for kwargs in ({},{"secret":b"fedcba9876543210fedcba9876543210"},{"allow_unsigned":True}):
        with pytest.raises(hs.HostSessionError): hs.report_session(s, **kwargs)
    path=s/"session_meta.json"; original=path.read_bytes()
    meta=json.loads(original)
    path.write_text(json.dumps(hs._wrap(meta["payload"],None,"meta")))
    with pytest.raises(hs.HostSessionError): hs.report_session(s,secret=SECRET)
    path.write_bytes(original)
    jp=s/"journal.jsonl";jp.write_bytes(jp.read_bytes()+b"{}\n")
    with pytest.raises(hs.HostSessionError): hs.report_session(s,secret=SECRET)


def test_partial_and_full_rollback(tmp_path):
    s=tmp_path/"state"
    hs.init_session(s,"documentary",limit=2,secret=SECRET)
    batch=hs.next_questions(s,count=1,secret=SECRET)["questions"]
    progress=s/"progress.json";cp=s/"checkpoint.json"
    stale_progress=progress.read_bytes();stale_cp=cp.read_bytes()
    backup=tmp_path/"backup";shutil.copytree(s,backup)
    result=hs.submit_answers(s,[_ans(batch[0])],secret=SECRET)
    current=progress.read_bytes(); checkpoint=result["checkpoint"]
    progress.write_bytes(stale_progress)
    with pytest.raises(hs.HostSessionError):hs.report_session(s,secret=SECRET)
    progress.write_bytes(current)
    cp.write_bytes(stale_cp)
    with pytest.raises(hs.HostSessionError):hs.report_session(s,secret=SECRET)
    # Whole state snapshot rollback is detectable with a retained checkpoint.
    with pytest.raises(hs.HostSessionError):hs.report_session(backup,secret=SECRET,expected_checkpoint=checkpoint)
    assert hs.report_session(backup,secret=SECRET)["summary"]["submitted"]==0


def test_symlink_and_policy_drift_blocked(tmp_path, monkeypatch):
    s=tmp_path/"drift";hs.init_session(s,"historical",limit=1,secret=SECRET)
    monkeypatch.setattr(hs,"verify_anchor",lambda _sha:(False,"policy_sha256 mismatch"))
    with pytest.raises(hs.HostSessionError,match="policy drift"):hs.next_questions(s,secret=SECRET)
    real=tmp_path/"real";real.mkdir()
    link=tmp_path/"link";link.symlink_to(real,target_is_directory=True)
    with pytest.raises(hs.HostSessionError):hs.init_session(link,"historical",limit=1,secret=SECRET)
    with pytest.raises(hs.HostSessionError):hs.init_session(link/"child","historical",secret=SECRET)
    with pytest.raises(ValueError):policy_anchor._file_sha256(link/"x")
    with pytest.raises(ValueError):GuardianJournal(link/"j.jsonl",secret=SECRET)
    j=GuardianJournal(real/"j.jsonl",secret=SECRET)
    j.append("Guard",{"allowed":True})
    alias=tmp_path/"alias";alias.symlink_to(j.path)
    with pytest.raises(ValueError):GuardianJournal(alias,secret=SECRET)
    lock=real/"j.jsonl.lock";lock.unlink();lock.symlink_to(j.path)
    assert not j.verify()[0]


def test_mid_score_drift_no_state_write(tmp_path, monkeypatch):
    s=tmp_path/"state";hs.init_session(s,"documentary",limit=1,secret=SECRET)
    q=hs.next_questions(s,count=1,secret=SECRET)["questions"][0]
    before={name:(s/name).read_bytes() for name in ("progress.json","journal.jsonl","checkpoint.json")}
    orig=hs._evaluate_batch
    def change(*args):
        rows=orig(*args)
        monkeypatch.setattr(hs,"verify_anchor",lambda _: (False,"policy drift"))
        return rows
    monkeypatch.setattr(hs,"_evaluate_batch",change)
    with pytest.raises(hs.HostSessionError):hs.submit_answers(s,[_ans(q)],secret=SECRET)
    assert all((s/name).read_bytes()==value for name,value in before.items())


def test_cli_end_to_end_duplicate_json_and_concurrency(tmp_path):
    s=tmp_path/"cli"
    cmd=[sys.executable,"-m","zor_tee.host_session"]
    env={**os.environ,hs.SECRET_ENV:SECRET.decode()}
    def call(args,**kw):
        return subprocess.run(cmd+args+["--state",str(s)],env=env,capture_output=True,text=True,**kw)
    assert call(["init","--bank","historical","--limit","1"]).returncode==0
    q=json.loads(call(["next","--count","1"]).stdout)["questions"][0]
    for raw in ('[{"id":"a","id":"b"}]','[NaN]'):
        bad=call(["submit"],input=raw)
        assert bad.returncode==2 and not bad.stdout
    p=[subprocess.Popen(cmd+["submit","--state",str(s)],env=env,
                        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) for _ in range(2)]
    data=json.dumps([_ans(q)])
    with ThreadPoolExecutor(max_workers=2) as pool:
        out=list(pool.map(lambda x:x.communicate(data,timeout=60),p))
    assert sorted(x.returncode for x in p)==[0,2]
    for x,(stdout,_) in zip(p,out):
        if x.returncode==0:assert json.loads(stdout)["summary"]["earned_credit"]==0
    rep=json.loads(call(["report"]).stdout)
    assert rep["summary"]["submitted"]==1 and rep["journal_seq"]==3

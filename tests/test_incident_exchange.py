import hashlib,json
from pathlib import Path
import pytest
from zor_tee import incident_exchange as i
PIN="a"*64;SECRET=b"local-test-secret-only-32bytes-123"
def make(tmp):
    p=tmp/"bank.json";rows=[dict(context="Contexte fictif public.",proposition=f"Proposition {n}",expected="supported",language="fr") for n in range(4)]
    raw=json.dumps(dict(schema="zor-tee-public-incident-bank-v1",cases=rows)).encode();p.write_bytes(raw)
    bank=i.PublicFixtureBank(p,expected_sha256=hashlib.sha256(raw).hexdigest())
    return i.IncidentExchange(bank,public_releases=[PIN])
def export(ex,**kwargs):
    opts=dict(fixture=0,release=PIN,family="qwen",observed="contradicted",consent=True);opts.update(kwargs)
    return ex.export(**opts)
def test_consent_and_no_raw_text(tmp_path):
    ex=make(tmp_path)
    with pytest.raises(ValueError):export(ex,consent=False)
    with pytest.raises(ValueError):export(ex,consent=1)
    raw=export(ex)
    assert b"Contexte" not in raw and b"Proposition" not in raw and b"expected" not in raw
    assert len(raw)<i.MAX_PACKET and ex.parse(raw)["fixture"]==0
@pytest.mark.parametrize("kw",[{"release":"b"*64},{"fixture":True},{"fixture":4},{"family":"secret user"},{"observed":"supported"},{"observed":"invented"}])
def test_bad_public_report(tmp_path,kw):
    with pytest.raises(ValueError):export(make(tmp_path),**kw)
def test_duplicate_json_and_extra_fields(tmp_path):
    ex=make(tmp_path);raw=export(ex);p=json.loads(raw);p["user"]="private"
    with pytest.raises(ValueError):ex.parse(json.dumps(p).encode())
    with pytest.raises(ValueError):ex.parse(raw[:-1]+b',"fixture":0}')
    with pytest.raises(ValueError):ex.parse(b"x"*1025)
def test_replay_never_passes_gold_or_reported_result(tmp_path):
    ex=make(tmp_path);seen=[]
    def evaluate(*args):seen.append(args);return "contradicted"
    assert ex.replay(export(ex),evaluate=evaluate).status=="reproduced"
    assert seen==[(0,"Contexte fictif public.","Proposition 0","fr",PIN,"qwen")]
@pytest.mark.parametrize("result,expected",[("supported","not_reproduced"),("unclear","different_failure"),("error","inconclusive"),("forged","inconclusive")])
def test_replay_outcomes(tmp_path,result,expected):
    ex=make(tmp_path);assert ex.replay(export(ex),evaluate=lambda *_:result).status==expected
def test_replay_exception(tmp_path):
    def fail(*_):raise IOError("secret")
    ex=make(tmp_path);assert ex.replay(export(ex),evaluate=fail)==i.ReplayResult("inconclusive")
def test_duplicate_inbox_and_no_votes(tmp_path):
    ex=make(tmp_path);box=i.IncidentInbox(tmp_path/"local",exchange=ex,secret=SECRET)
    raw=export(ex);status,key=box.ingest(raw)
    assert status=="quarantined" and box.packet(key)==raw
    for _ in range(12):assert box.ingest(raw)==("duplicate",key)
    assert box.summary()=={"unique_unverified_reports":1}
    again=i.IncidentInbox(tmp_path/"local",exchange=ex,secret=SECRET)
    assert again.summary()==box.summary()
def test_inbox_quota_and_tamper(tmp_path,monkeypatch):
    monkeypatch.setattr(i,"MAX_REPORTS",2)
    ex=make(tmp_path);box=i.IncidentInbox(tmp_path/"local",exchange=ex,secret=SECRET)
    for n in range(2):box.ingest(export(ex,fixture=n))
    with pytest.raises(ValueError):box.ingest(export(ex,fixture=2))
    assert box.summary()["unique_unverified_reports"]==2
    p=box.directory/"inbox.json";b=json.loads(p.read_bytes());next(iter(b["reports"].values()))["family"]="llama";p.write_text(json.dumps(b))
    with pytest.raises(ValueError):box.summary()
def test_unknown_bank_and_pin(tmp_path):
    ex=make(tmp_path);b=json.loads(export(ex));b["bank"]="f"*64
    with pytest.raises(ValueError):ex.parse(json.dumps(b).encode())
    with pytest.raises(ValueError):i.PublicFixtureBank(tmp_path/"bank.json",expected_sha256="b"*64)

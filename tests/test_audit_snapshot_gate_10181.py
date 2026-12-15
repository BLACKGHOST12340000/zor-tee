"""Prevent publication of DPO snapshots failing the declared constraints."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

def _script():
    path=Path(__file__).resolve().parents[1]/"scripts"/"snapshot_gravure.py"
    spec=importlib.util.spec_from_file_location("snapshot_audit_test",path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    return m

def _fake_report(chosen):
    class Report:
        n_lignes=1;n_conformes_avant=1;n_ecartees=0
        par_sonde={};par_langue={};digest="demo"
        jsonl=json.dumps({"prompt":"Tawhid","chosen":chosen,"rejected":"bad"})+"\n"
        def to_dict(self):return {"n_lignes":1}
    return Report()

def _prepare(m,monkeypatch,chosen):
    monkeypatch.setattr(m.T,"dataset_from_reports",lambda _: _fake_report(chosen))
    monkeypatch.setattr(m.T,"match_sonde",lambda _: object())
    monkeypatch.setattr(m.T,"probe",lambda _,text: SimpleNamespace(conforme=text!="bad"))

def test_snapshot_blocked_chosen_preserves_prior_files(tmp_path,monkeypatch):
    m=_script()
    _prepare(m,monkeypatch,"")
    journal=tmp_path/"journal.jsonl";journal.write_text('{"question":"Tawhid"}\n')
    out=tmp_path/"snapshot.candidate.json";out.write_text("prior dataset")
    report=tmp_path/"report.json";report.write_text("prior report")
    assert m.main([str(journal),str(out),str(report)])==1
    assert out.read_text()=="prior dataset" and report.read_text()=="prior report"
    q=json.loads((tmp_path/"report_quarantine.json").read_text())
    assert q["validation"]["chosen_guard_ok"]==0
    assert q["validation"]["human_review_required"]

def test_snapshot_guard_accepted_has_version_and_gate(tmp_path,monkeypatch):
    m=_script()
    _prepare(m,monkeypatch,"Allah est Unique (Coran 112:1).")
    j=tmp_path/"journal.jsonl";j.write_text('{"question":"Tawhid"}\n')
    out=tmp_path/"snapshot.candidate.json";report=tmp_path/"report.json"
    assert m.main([str(j),str(out),str(report)])==0
    d=json.loads(report.read_text())
    assert d["version"] and d["validation"]["valid"] and d["validation"]["chosen_guard_ok"]==1
    assert d["validation"]["human_review_required"] and not d["validation"]["quarantine_review_required"]
    assert d["training_ready"] is False
    envelope = json.loads(out.read_text())
    assert envelope["training_ready"] is False and len(envelope["candidates"]) == 1

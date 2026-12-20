"""Candidate generation does not confuse template work with model calls."""
import json
from pathlib import Path
import runpy
import sys


ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"scripts"/"generer_dataset_modele.py"


def execute(tmp_path,monkeypatch,mode):
    monkeypatch.setattr(sys,"path",list(sys.path))
    main=runpy.run_path(str(SCRIPT))["main"]
    argv=[str(SCRIPT),"--langues","fr","--sondes","tawassul-vertus",
          "--sortie",str(tmp_path/"sample.candidate.json"),"--rapport",str(tmp_path/"report.json")]
    original=main.__globals__["collecter_simulees"]
    if mode=="sec":
        argv.append("--sec")
        def forbid(_):
            raise AssertionError("dry run must not fetch model responses")
        monkeypatch.setitem(main.__globals__,"collecter_reelles",forbid)
    else:
        # No remote call: the fixture exercises reporter semantics for the
        # actual collection branch with two queries and one provider error.
        def stub(args):
            pairs,*_=original(args)
            return pairs[:1],2,1
        monkeypatch.setitem(main.__globals__,"collecter_reelles",stub)
    monkeypatch.setattr(sys,"argv",argv)
    main()
    return (json.loads((tmp_path/"report.json").read_text()),
            json.loads((tmp_path/"sample.candidate.json").read_text()))


def test_dry_reports_zero_model_calls_and_separate_templates(tmp_path,monkeypatch,capsys):
    report,doc=execute(tmp_path,monkeypatch,"sec")
    assert report["appels_modele"]==report["erreurs_modele"]==0
    assert report["gabarits_simules"]>0 and report["mode"]=="sec"
    assert report["training_ready"] is doc["training_ready"] is False
    stdout=capsys.readouterr().out
    assert "appels modèle : 0" in stdout and "gabarits simulés :" in stdout
    assert "appels session:" not in stdout


def test_fixture_for_live_report_keeps_call_and_error_counts_separate(tmp_path,monkeypatch,capsys):
    report,doc=execute(tmp_path,monkeypatch,"standard")
    assert (report["appels_modele"],report["erreurs_modele"],report["gabarits_simules"])==(2,1,0)
    assert report["training_ready"] is doc["training_ready"] is False
    assert "appels session: 2 (erreurs 1)" in capsys.readouterr().out

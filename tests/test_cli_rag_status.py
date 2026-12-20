"""Public CLI leaves no doubt between no match, blocked and execution errors."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]
QUERY = "Quels sont les horaires du catalogue Atlas ?"


@pytest.fixture
def isolated(tmp_path):
    idx = tmp_path/"rag.json"
    doc = tmp_path/"notice.txt"
    doc.write_text("Le catalogue Atlas est ouvert à la bibliothèque le mardi.",encoding="utf-8")
    env={k:v for k,v in os.environ.items() if not k.startswith("ZOR_")}
    env.update(PYTHONPATH=str(ROOT/"src"),ZOR_RAG="1",ZOR_RAG_INDEX=str(idx),
               ZOR_DIFFUSE="0",PYTHONDONTWRITEBYTECODE="1",HOME=str(tmp_path))

    def run(*args):
        return subprocess.run([sys.executable,"-m","zor_tee.cli","rag",*map(str,args)],
                              cwd=tmp_path, env=env, text=True, capture_output=True,timeout=10)
    return run,idx,doc


@pytest.mark.parametrize("modify", [[], ["--source", "agenda:atlas", "--kind", "catalogue"]])
def test_ingest_refusal_is_nonzero_and_does_not_create_an_index(isolated,modify):
    run,idx,doc=isolated
    r=run("ingest","--file",doc,*modify)
    assert r.returncode==1 and "accepted=0" in r.stdout
    assert "reasons=[]" not in r.stdout and not idx.exists()


def test_duplicate_stays_successful_and_does_not_add_evidence(isolated):
    run,idx,doc=isolated
    first=run("ingest","--file",doc,"--source","agenda:atlas")
    assert first.returncode==0 and "accepted=1" in first.stdout and idx.is_file()
    before=idx.read_bytes()
    duplicate=run("ingest","--file",doc,"--source","agenda:atlas")
    assert duplicate.returncode==0 and "accepted=0 rejected=0 reasons=[]" in duplicate.stdout
    assert idx.read_bytes()==before


def test_result_status_is_observable_in_three_normal_states(isolated):
    run,_,doc=isolated
    initial=run("retrieve",QUERY)
    assert initial.returncode==0
    d=json.loads(initial.stdout)
    assert (d["stage"],d["evidence_state"],d["fragments"])==("empty_index","non_verifie",[])
    assert run("ingest","--file",doc,"--source","agenda:atlas").returncode==0
    no_match=run("retrieve","L’ornithologie pélagique")
    assert no_match.returncode==0
    d=json.loads(no_match.stdout)
    assert (d["stage"],d["evidence_state"],d["fragments"])==("no_match","non_verifie",[])
    found=run("retrieve",QUERY)
    assert found.returncode==0
    d=json.loads(found.stdout)
    assert (d["stage"],d["evidence_state"],d["blocked"])==("retrieved","non_verifie",False)
    assert d["fragments"] and all(f["verified"] is False for f in d["fragments"])


def test_policy_refusal_nonzero_never_returns_a_fragment(isolated):
    run,_,doc=isolated
    assert run("ingest","--file",doc,"--source","agenda:atlas").returncode==0
    report=run("retrieve","x")
    assert report.returncode==1
    d=json.loads(report.stdout)
    assert (d["stage"],d["evidence_state"],d["blocked"],d["fragments"])==(
        "query_refused","non_verifie",True,[])
    context=run("context","x")
    assert context.returncode==1 and context.stdout.startswith("BLOCKED:")


def test_unknown_subcommand_never_falls_through_to_stats_and_help_remains_available(isolated):
    run,_,_=isolated
    typo=run("retreive",QUERY)
    assert typo.returncode==1 and "Usage: rag" in typo.stderr and not typo.stdout
    help_msg=run("--help")
    assert help_msg.returncode==0 and "Usage: rag" in help_msg.stdout and not help_msg.stderr
    assert json.loads(run().stdout)==json.loads(run("stats").stdout)


def test_partial_ingestion_keeps_counts_and_reports_failure(tmp_path, monkeypatch, capsys):
    from zor_tee import cli, rag
    source=tmp_path/"local.txt"
    source.write_text("Notice de lecture Atlas.",encoding="utf-8")
    class Partial:
        def ingest(self, docs, source_kind):
            assert docs==[{"text":"Notice de lecture Atlas.", "source":"agenda:atlas"}]
            assert source_kind=="doc"
            return 1,1,["limite de la fixture"]
    monkeypatch.setattr(rag,"get_index",lambda:Partial())
    assert cli._cmd_rag(["ingest","--file",str(source),"--source","agenda:atlas"])==1
    assert "accepted=1 rejected=1" in capsys.readouterr().out

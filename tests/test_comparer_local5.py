import json
import pytest
import comparer_modeles as cm


@pytest.mark.parametrize("content,reason",[("x"*24001,"character_limit"),("文"*24000,"byte_limit")])
def test_technical_only(tmp_path,monkeypatch,content,reason):
    path=tmp_path/"data.jsonl"
    path.write_text(json.dumps({"id":"1","question":"Q","response":content}))
    monkeypatch.setattr(cm.guard,"check",lambda *_:pytest.fail("technical refusal before scoring"))
    monkeypatch.setattr(cm.unified_anchor,"compute_unified_digest",lambda:{"unified_sha256":"fixed"})
    row=cm.compare([path])["models"][0]
    assert row[reason]==row["blocked"]==row["technical_refusals"]==1
    assert row["guard_checks"]==row["paired_cases"]==row["guard_blocked"]==0
    assert row["guard_median_ms"] is row["replay_median_ms"] is None


def test_question_balancing(tmp_path,monkeypatch):
    path=tmp_path/"data.jsonl"
    rows=[{"id":str(i),"question":q,"response":"texte","generation_ms":t}
          for i,(q,t) in enumerate([("Q",10),("q?",10),("X",100)])]
    path.write_text("".join(json.dumps(r)+"\n" for r in rows))
    monkeypatch.setattr(cm.unified_anchor,"compute_unified_digest",lambda:{"unified_sha256":"fixed"})
    row=cm.compare([path])["models"][0]
    assert row["distinct_questions"]==2 and row["generation_median_ms"]==55
    assert row["guard_checks"]==6 and row["generation_samples"]==3

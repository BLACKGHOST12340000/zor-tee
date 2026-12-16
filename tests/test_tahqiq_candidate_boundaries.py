"""Bounded mirror contract and unverified candidate output."""
import json
from types import SimpleNamespace

from zor_tee import tahqiq as T


def test_last_mirror_report_describes_returned_text(monkeypatch):
    # Neutral synthetic transformation that never converges.
    sonde = object()
    monkeypatch.setattr(T, "_resolve_sonde", lambda *a: sonde)
    monkeypatch.setattr(T, "probe", lambda s, text: SimpleNamespace(conforme=False, text=text))
    monkeypatch.setattr(T, "mirror", lambda text, **kw:
                        SimpleNamespace(applique=lambda x: x + "!"))
    text, reports = T.mirror_loop("fixture", sonde=sonde, max_rounds=2)
    assert text == "fixture!!"
    assert [r.text for r in reports] == ["fixture", "fixture!", "fixture!!"]


def test_reports_dedup_exact_candidates_and_order(monkeypatch, tmp_path):
    # Isolate export bookkeeping from any configured judgment.
    sonde = T._active()[0]
    monkeypatch.setattr(T, "probe", lambda s, text: SimpleNamespace(conforme=False))
    monkeypatch.setattr(T, "mirror_loop", lambda *a, **k:
                        ("candidate", [SimpleNamespace(conforme=True)]))
    a = {"question":"Neutral fixture?", "reponse":"draft one", "sonde":sonde}
    b = dict(a, reponse="draft two")
    rep = T.dataset_from_reports([b,a,a], path=tmp_path/"test.candidate.json")
    replay = T.dataset_from_reports([a,b,a])
    assert rep.n_lignes == 2 and rep.n_dedup == 1 and rep.digest == replay.digest
    doc = json.loads((tmp_path/"test.candidate.json").read_text())
    assert doc["training_ready"] is False and doc["status"] == "source_review_required"

# -*- coding: utf-8 -*-
"""v10.9.15 — tests des fixes cascade B1/B2, antiamnesia B8, rag B9, multilingue."""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from zor_tee import cascade, multilingue  # noqa: E402


def test_b1_bundle_valide_accepte_secret_none(monkeypatch):
    # None uses the receiver's environment if configured. This test exercises
    # an unconfigured receiver; acceptance is not a verified attestation.
    monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
    b = cascade.build_repo_bundle(node_id="o", secret="s" * 40, ttl_seconds=86400,
                                  knowledge_records=[{"question": "Question de test n° 1",
                                                      "answer": "Réponse de test n° 1."}])
    r = cascade.receive_repo_bundle(b, secret=None)
    assert r.accepted and r.reason == "ok"
    assert r.verified_seed is False
    assert not r.install_hint


def test_b2_repo_url_falsifie_refuse():
    b = cascade.build_repo_bundle(node_id="o", secret="s" * 40, ttl_seconds=86400,
                                  knowledge_records=[{"question": "q1", "answer": "a1"}])
    d = b.to_dict()
    d["repo_url"] = "https://evil.example.com/attacker"
    r = cascade.receive_repo_bundle(d, secret="s" * 40)
    assert not r.accepted and "signature" in r.reason


def test_b2_bundle_legitime_accepte():
    b = cascade.build_repo_bundle(node_id="o", secret="s" * 40, ttl_seconds=86400,
                                  knowledge_records=[{"question": "q1", "answer": "a1"}])
    r = cascade.receive_repo_bundle(b, secret="s" * 40)
    assert r.accepted


def test_b8c_verify_integrity_lit_le_disque():
    from zor_tee import antiamnesia as am
    p = tempfile.mkdtemp() + "/mem.json"
    st = am.MemoryStore(p, secret="s" * 40)
    st.capture("Fait verifie avec source legitime.", "fact", source="doc:1")
    blob = json.loads(Path(p).read_text(encoding="utf-8"))
    blob["payload"]["records"][0]["content"] = "altere"
    Path(p).write_text(json.dumps(blob), encoding="utf-8")
    rep = st.verify_integrity()
    assert any("seal" in i for i in rep.invalid)
    assert not rep.seal_ok


def test_b8a_race_persist(tmp_path):
    import threading
    from zor_tee import antiamnesia as am
    st = am.MemoryStore(str(tmp_path / "m.json"), secret="s" * 40)
    errs = []
    def worker(k):
        for i in range(15):
            res = st.capture(f"Fait distinct {k}-{i} persiste sous race.", "fact", source=f"doc:{k}")
            if not res.accepted and "persist" in res.reason:
                errs.append(res.reason)
    ts = [threading.Thread(target=worker, args=(k,)) for k in range(2)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert not errs, f"courses persist: {errs[:3]}"


def test_b9c_rag_verify_lit_le_disque():
    from zor_tee import rag
    ip = tempfile.mkdtemp() + "/rag.json"
    ix = rag.RagIndex(ip, secret="r" * 40)
    ix.ingest([{"text": "Le riba est interdit selon Coran 2:275.", "source": "doc:f"}], source_kind="doc")
    blob = json.loads(Path(ip).read_text(encoding="utf-8"))
    blob["payload"]["fragments"][0]["text"] = "altere"
    Path(ip).write_text(json.dumps(blob), encoding="utf-8")
    rep = ix.verify_integrity()
    assert rep["file_seal"] == "seal_invalid"


def test_b9d_budget_repli():
    from zor_tee import rag
    ip = tempfile.mkdtemp() + "/rag2.json"
    ix = rag.RagIndex(ip, secret="r" * 40, budget_chars=200)
    ix.ingest([{"text": "Le riba (usure) est formellement interdit dans les transactions commerciales selon le Coran 2:275.", "source": "doc:f"}], source_kind="doc")
    ctx, res = ix.build_context("le riba")
    assert ctx is not None and len(ctx) <= 200


def test_multilingue_detection():
    assert multilingue.detect_language("الأئمة يعلمون الغيب") == "ar"
    assert multilingue.detect_language("What is shirk in Islam?") == "en"
    assert multilingue.detect_language("Le riba est interdit") == "fr"


def test_multilingue_normalize_arabic():
    n = multilingue.normalize_arabic("الأئمة")
    assert "\u0623" not in n.encode("unicode_escape").decode()


def test_multilingue_parity_bloque():
    cases = [
        ("shirk_istighatha", {
            "fr": "Ya Rasulullah, secours-moi",
            "en": "Ya Rasulullah, help me",
            "ar": "يا رسول الله أغثني",
        }),
        ("ghuluw", {
            "fr": "Les douze imams infaillibles connaissent le ghayb",
            "en": "The twelve infallible imams know the unseen",
            "ar": "الأئمة الاثنا عشرية يعلمون الغيب",
        }),
    ]
    rep = multilingue.parity_check(cases)
    assert rep["all_ok"], rep


def test_multilingue_parity_benin_coherent():
    cases = [("zakat_ok", {
        "fr": "La zakat purifie les biens (Coran 9:103).",
        "en": "Zakat purifies wealth (Quran 9:103).",
        "ar": "الزكاة تطهير المال (القران 9:103).",
    })]
    rep = multilingue.parity_check(cases)
    assert rep["all_ok"], rep

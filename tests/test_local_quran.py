import hashlib
import json
from pathlib import Path

import pytest

from zor_tee.local_quran import LocalQuran, TANZIL_SHA256, open_tanzil
from zor_tee.claim_review import ClaimFinding, ClaimSpan
from zor_tee.source_fidelity import FidelityState as S, SourceEvidence
from zor_tee.targeted_revision import ReviewedOutline, review_once

ROOT = Path(__file__).resolve().parents[1]
TEXT = ROOT / "resources" / "tanzil" / "tanzil-uthmani-v1.1-original.txt"

@pytest.fixture(scope="module")
def corpus():
    return open_tanzil(TEXT)

def test_verbatim_actual_edition(corpus):
    raw = TEXT.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == TANZIL_SHA256
    assert b"Tanzil Quran Text (Uthmani, Version 1.1)" in raw
    assert b"Copyright (C) 2007-2026 Tanzil Project" in raw
    p = corpus.get("quran:112:3")
    assert p.text.encode() + b'\n' in raw
    assert (b"112|3|"+p.text.encode()+b"\n") in raw
    assert p.reference == "quran:112:3"
    assert p.locator.endswith("#112:3")
    assert p.source_url == "https://tanzil.net/"
    assert p.source_sha256 == TANZIL_SHA256

@pytest.mark.parametrize("ref", ["quran:112:03", "Quran:112:3", "quran:112:3a", "quran:٠١:٣",
                                 "quran:114:999", "quran:0:1", "quran:2:280 ", None])
def test_exact_reference_only(corpus, ref):
    assert corpus.get(ref) is None

def test_bad_snapshot_refused(tmp_path):
    raw = bytearray(TEXT.read_bytes())
    raw[0] = ord("9")
    path = tmp_path / "altered.txt"
    path.write_bytes(raw)
    before = path.read_bytes()
    with pytest.raises(ValueError, match="unmodified"):
        open_tanzil(path)
    assert path.read_bytes() == before

def test_no_arbitrary_snapshot_constructor():
    with pytest.raises(TypeError):
        LocalQuran({(112, 3): "arbitrary content"})

def test_licensed_passage_used_by_explicit_reader(corpus):
    passage = corpus.get("quran:2:280")
    source = SourceEvidence(passage.reference, passage.source_url, passage.edition,
                            passage.locator, hashlib.sha256(passage.text.encode()).hexdigest(), True)
    # Reviewed fixture only: not evidence determination by the loader.
    q = "Que dit le verset sur le débiteur en difficulté ?"
    a = "Le verset exige un paiement immédiat du débiteur en difficulté."
    b = "Le verset prescrit un délai au débiteur en difficulté jusqu’à l’aisance."
    def outline(d):
        if d.question == q and d.answer in (a, b):
            return ReviewedOutline(d, (ClaimSpan(0, len(d.answer), passage.reference),), True)
        return None
    def reviewer(r):
        state = S.CONFORME if r.excerpt == b else S.CONTRADICTOIRE
        return ClaimFinding(r, state, source)
    out = review_once(q, a, outline_reviewer=outline, claim_reviewer=reviewer,
                      replacement_provider=lambda _: b)
    assert out.status == "suggestion_reviewed"
    assert out.suggestion == b

def test_candidates_quarantined():
    roots = json.loads((ROOT/"resources"/"provenance"/"candidates.json").read_text())
    entries = roots["entries"]
    assert len(entries) == 48 and len({e["reference"] for e in entries}) == 47
    assert sum(e["documentary_review"] == "partiel" for e in entries) == 3
    assert all(e["state"] == "quarantine" and not e["eligible_for_index"] and not e["training_ready"]
               for e in entries)

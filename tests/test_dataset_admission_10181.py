"""Admission checks; all positive attestations are synthetic test fixtures."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import json
import subprocess
import sys

import pytest

from zor_tee.dataset_admission import candidate_document, admit_preference
from zor_tee.source_fidelity import FidelityDecision, FidelityState, SourceEvidence

Q = "Qu’enseigne la sourate Al-Ikhlâs sur Allah ?"
CHOSEN = "Allah est Unique. Coran 112:1-4."
REJECTED = "Allah a un égal dans la divinité (Coran 112:1-4)."
REF = "quran:112:1"
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "snapshot_from_journal.py"


def _validator(req):
    state = FidelityState.CONFORME if req.answer == CHOSEN else FidelityState.CONTRADICTOIRE
    return FidelityDecision(req, state, SourceEvidence(req.reference, "test-fixture", "test-edition",
                                                        "test-locator", req.answer, True))


def _admit(validator=_validator, rights_review=lambda d: "rights-fixture"):
    return admit_preference(Q, CHOSEN, REJECTED, chosen_reference=REF, rejected_reference=REF,
                            validator=validator, rights_review=rights_review,
                            coverage_review=lambda q, a: (q, a) == (Q, CHOSEN))


def test_candidate_container_never_attests():
    r = SimpleNamespace(jsonl=json.dumps({"prompt": Q, "chosen": CHOSEN, "rejected": REJECTED}), n_lignes=1)
    d = candidate_document(r)
    assert d["training_ready"] is False and "chosen" not in d
    assert d["candidates"][0]["chosen"] == CHOSEN
    r.n_lignes = 2
    with pytest.raises(ValueError):
        candidate_document(r)


def test_explicit_attestation_and_rights_both_sides():
    seen = []
    def review(d):
        seen.append(d)
        return "reviewed-" + d.state.value
    p = _admit(rights_review=review)
    assert p["chosen_proof"]["request"]["answer"] == CHOSEN
    assert p["rejected_proof"]["request"]["answer"] == REJECTED
    assert p["rejected_proof"]["evidence"]["locator"] == "test-locator"
    assert p["rejected_rights_review_id"] == "reviewed-contradictoire"
    assert [d.request.answer for d in seen] == [CHOSEN, REJECTED]


@pytest.mark.parametrize("validator,rights_review", [
    (None, lambda d: "id"),
    (_validator, None),
    (_validator, lambda d: True),
    (_validator, lambda d: "id" if d.request.answer == CHOSEN else None),
    (lambda req: replace(_validator(req), request=replace(req, answer="different")), lambda d: "id"),
    (lambda req: replace(_validator(req), state=FidelityState.NON_VERIFIE)
     if req.answer == REJECTED else _validator(req), lambda d: "id"),
])
def test_unknown_missing_or_unbound_never_admits(validator, rights_review):
    assert _admit(validator, rights_review) is None


def test_journal_cli_output_format_protected(tmp_path):
    journal = tmp_path / "journal.jsonl"
    journal.write_text("", encoding="utf-8")
    training = tmp_path / "dataset.jsonl"
    training.write_text("existing", encoding="utf-8")
    denied = subprocess.run([sys.executable, str(SCRIPT), str(journal), str(training)],
                            capture_output=True, text=True)
    assert denied.returncode != 0 and training.read_text() == "existing"
    candidate = tmp_path / "dataset.candidate.json"
    ok = subprocess.run([sys.executable, str(SCRIPT), str(journal), str(candidate)],
                        capture_output=True, text=True)
    assert ok.returncode == 0, ok.stderr
    assert json.loads(candidate.read_text())["training_ready"] is False


@pytest.mark.parametrize("answer", [
    "Allah est Unique, comme indiqué dans la source.",
    CHOSEN + " muslim:55a",
])
def test_chosen_requires_its_own_exact_resolved_reference(answer):
    assert admit_preference(Q + " Coran 112:1", answer, REJECTED, chosen_reference=REF,
                            rejected_reference=REF, validator=_validator,
                            rights_review=lambda d: "id",
                            coverage_review=lambda q, a: (q, a) == (Q + " Coran 112:1", answer)) is None


def test_legacy_repair_is_read_only(tmp_path):
    file = tmp_path / "existing.jsonl"
    original = b'{"prompt":null}\n'
    file.write_bytes(original)
    repair = SCRIPT.with_name("reparer_dataset_v10_11.py")
    r = subprocess.run([sys.executable, str(repair), str(file)], capture_output=True, text=True)
    assert r.returncode == 1, r.stderr
    d = json.loads(r.stdout)
    assert d["quarantine"] == [{"line": 1, "reasons": ["ligne_invalide"]}]
    assert d["training_ready"] is False
    assert file.read_bytes() == original and list(tmp_path.iterdir()) == [file]

"""Hifz does not treat equally relevant answers as interchangeable evidence."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from zor_tee.hifz import HifzStore


QUESTION = "Quel est le code du catalogue fictif Atlas ?"
OLD = "Le code du catalogue fictif Atlas est AZ-101."
NEW = "Le code du catalogue fictif Atlas est AZ-202."


@pytest.fixture(autouse=True)
def _fixture_secret(monkeypatch):
    monkeypatch.setenv("ZOR_HIFZ_SECRET", "fixture-local-not-production-for-test-only")


def _conflicting_store(tmp_path):
    path = tmp_path / "hifz.json"
    store = HifzStore(str(path))
    assert store.learn(QUESTION, OLD)["stored"]
    assert store.learn(QUESTION, NEW)["stored"]
    return store, path


def test_lookup_abstains_across_processes(tmp_path):
    store, path = _conflicting_store(tmp_path)
    before = path.read_bytes()
    code = """
import json, sys
from zor_tee.hifz import HifzStore
r = HifzStore(sys.argv[1]).lookup(sys.argv[2])
print(json.dumps([r.hit, r.conflict, r.answer, r.sources, r.record_hash]))
"""
    src = Path(__file__).resolve().parents[1] / "src"
    for seed in (1, 2, 3, 4, 5, 6, 7, 8):
        env = dict(os.environ, PYTHONHASHSEED=str(seed), PYTHONPATH=str(src))
        output = subprocess.check_output(
            [sys.executable, "-c", code, str(path), QUESTION], env=env, text=True,
        )
        assert json.loads(output) == [False, True, "", [], ""]
    assert path.read_bytes() == before
    assert store.stats()["total_hits"] == 0


def test_conflict_preserves_records_and_never_auto_learns(tmp_path):
    store, path = _conflicting_store(tmp_path)
    original = path.read_bytes()
    called = []
    result = store.answer(QUESTION, llm_fallback=lambda q: called.append(q) or NEW)
    assert result["conflict"] and result["answer"] == ""
    assert result["reason"] == "memory_conflict"
    assert not called
    assert path.read_bytes() == original
    assert store.stats()["total_hits"] == 0
    assert store.consolidate(prune_zero_hits_after_days=1e-15)["after"] == 2
    assert HifzStore(str(path)).lookup(QUESTION).conflict


def test_tied_identical_answers_are_stable(tmp_path):
    store = HifzStore(str(tmp_path / "hifz.json"))
    assert store.learn(QUESTION, OLD)["stored"]
    assert store.learn("Est-ce que quel est le code du catalogue fictif Atlas ?", OLD)["stored"]
    hits = [store.lookup(QUESTION) for _ in range(2)]
    assert all(r.hit and not r.conflict and r.answer == OLD for r in hits)
    assert hits[0].record_hash == hits[1].record_hash
    assert store.consolidate()["after"] == 1

"""Qualify local Hifz batch persistence with synthetic records only."""
import os

import pytest

from zor_tee.hifz import HifzStore


FIRST = ("Quel est le code du catalogue fictif Atlas ?", "Le code du catalogue fictif Atlas est AZ-101.")
NEW = ("Quel est le numéro du dossier fictif Boréal ?", "Le numéro du dossier fictif Boréal est BO-202.")


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("ZOR_HIFZ_SECRET", "test-only-fixture-not-production-hifz")
    return HifzStore(str(tmp_path / "hifz.json")), tmp_path / "hifz.json"


def _snapshot(hifz):
    return (
        [r.to_dict() for r in hifz._records],
        dict(hifz._index),
        {k: r.to_dict() for k, r in hifz._by_hash.items()},
        {k: set(v) for k, v in hifz._inv.items()},
        hifz._unsaved_hits,
        hifz._load_rejected,
    )


def test_batch_fault_restores_previous_memory_and_disk(store, monkeypatch):
    hifz, path = store
    assert hifz.learn(*FIRST)["stored"]
    assert hifz.lookup(FIRST[0]).hit  # pending hit and timestamp differ from disk
    before = _snapshot(hifz)
    assert before[-2] == 1
    raw = path.read_bytes()
    replace = os.replace

    def fail_save(src, dst):
        if os.fspath(dst) == str(path):
            raise OSError("simulated local disk failure")
        return replace(src, dst)

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", fail_save)
        with pytest.raises(OSError, match="simulated local disk failure"):
            hifz.learn_many([FIRST, NEW, NEW])

    assert _snapshot(hifz) == before
    assert path.read_bytes() == raw
    assert not list(path.parent.glob(".hifz_*.tmp"))
    assert not hifz.lookup(NEW[0]).hit
    reopened = HifzStore(str(path))
    assert reopened.lookup(FIRST[0]).hit
    assert not reopened.lookup(NEW[0]).hit


def test_batch_success_merges_and_persists(store):
    hifz, path = store
    concurrent = HifzStore(str(path))
    assert concurrent.learn(*FIRST)["stored"]
    result = hifz.learn_many([FIRST, NEW, NEW, ("incomplete",)])
    assert (result["attempted"], result["stored"], result["duplicates"], result["rejected"]) == (4, 1, 2, 1)
    assert all("_prev_updated_at" not in row for row in result["results"])
    assert hifz._unsaved_hits == 0
    assert _snapshot(hifz) == _snapshot(HifzStore(str(path)))

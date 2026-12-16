"""Local persistence regressions, using temporary synthetic records only."""
import json

import pytest

from zor_tee import antiamnesia, rag


@pytest.fixture(autouse=True)
def clean_storage_environment(monkeypatch):
    for name in ("ZOR_HMAC_SECRET", "ZOR_AMNESIA_SECRET", "ZOR_RAG_SECRET",
                 "ZOR_AMNESIA", "ZOR_RAG"):
        monkeypatch.delenv(name, raising=False)


@pytest.mark.parametrize("store,error,env", [
    (antiamnesia.MemoryStore, antiamnesia.AntiAmnesiaError, "ZOR_AMNESIA_SECRET"),
    (rag.RagIndex, rag.RagError, "ZOR_RAG_SECRET"),
])
@pytest.mark.parametrize("mode", ["explicit", "dedicated", "fallback"])
def test_short_configured_key_rejected_without_touching_file(tmp_path, monkeypatch,
                                                           store, error, env, mode):
    path = tmp_path / "existing.json"
    path.write_bytes(b"original")
    kwargs = {}
    if mode == "explicit":
        kwargs["secret"] = "x"
    else:
        monkeypatch.setenv(env if mode == "dedicated" else "ZOR_HMAC_SECRET", "x")
    with pytest.raises(error, match="32 octets"):
        store(str(path), **kwargs)
    assert path.read_bytes() == b"original"
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("store,error", [
    (antiamnesia.MemoryStore, antiamnesia.AntiAmnesiaError),
    (rag.RagIndex, rag.RagError),
])
def test_minimum_key_is_measured_in_utf8_bytes_and_malformed_file_is_preserved(
        tmp_path, store, error):
    assert store(str(tmp_path / "new.json"), secret="é" * 16).stats()["sealed"]
    path = tmp_path / "bad.json"
    path.write_text("{", encoding="utf-8")
    with pytest.raises(error, match="original conservé"):
        store(str(path))
    assert path.read_text(encoding="utf-8") == "{"
    assert list(tmp_path.iterdir()) == [path]


def test_antiamnesia_stable_canonical_store_from_another_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    store = antiamnesia.MemoryStore("nested/state.json")
    assert store.capture("Le catalogue fictif contient trois fiches.",
                         source="doc:fixture").accepted
    path = tmp_path / "nested" / "state.json"
    before = path.read_bytes()
    monkeypatch.chdir(path.parent)
    reopened = antiamnesia.MemoryStore("./state.json")
    assert reopened.stats()["records"] == 1
    assert reopened.verify_integrity().seal_ok
    assert path.read_bytes() == before
    assert store.capture("Le classeur fictif est à gauche.",
                         source="doc:fixture").accepted
    assert antiamnesia.MemoryStore(str(path)).stats()["records"] == 2


def test_antiamnesia_legacy_read_requires_exact_explicit_path_and_valid_seal(tmp_path,
                                                                           monkeypatch):
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "nested" / "state.json"
    original_key = antiamnesia._store_integrity_key("nested/state.json")
    with monkeypatch.context() as legacy:
        # A legitimate historical store: the storage key was derived from the
        # literal relative spelling. Only synthetic records enter the fixture.
        legacy.setattr(antiamnesia, "_store_integrity_key", lambda _path: original_key)
        old = antiamnesia.MemoryStore(str(path))
        assert old.capture("Le catalogue fictif contient trois fiches.",
                           source="doc:fixture").accepted
    before = path.read_bytes()
    monkeypatch.chdir(path.parent)
    for legacy_path in (None, "other/state.json"):
        with pytest.raises(antiamnesia.AntiAmnesiaError, match="original conservé"):
            antiamnesia.MemoryStore("state.json", legacy_store_path=legacy_path)
        assert path.read_bytes() == before
    opened = antiamnesia.MemoryStore("state.json", legacy_store_path="nested/state.json")
    assert opened.stats()["records"] == 1
    assert opened.verify_integrity().seal_ok
    assert path.read_bytes() == before
    assert opened.capture("Le classeur fictif est à gauche.",
                          source="doc:fixture").accepted
    assert antiamnesia.MemoryStore("state.json").stats()["records"] == 2
    assert set(json.loads(path.read_bytes())) == {"seal", "payload"}

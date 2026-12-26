"""Write barriers for unconfirmed directory sync. Temporary local stores only."""
import os
import secrets

import pytest

from zor_tee import antiamnesia, hifz, rag, _local_storage


def create(kind, path, key):
    if kind == 'rag':
        return rag.RagIndex(str(path), secret=key)
    if kind == 'memory':
        return antiamnesia.MemoryStore(str(path), secret=key)
    return hifz.HifzStore(str(path))


def contents(kind, store):
    if kind == 'rag':
        return {item.text for item in store._frags.values()}
    if kind == 'memory':
        return {item.content for item in store._records.values()}
    return {item.answer for item in store._records}


def add(kind, store, number):
    text = f"La notice portant la cote D{number} figure au catalogue des ouvrages de la bibliothèque."
    if kind == 'rag':
        return store.ingest([dict(text=text, source=f'local:{number}')])[0] == 1
    if kind == 'memory':
        return store.capture(text, source='test:local', verified=True).accepted
    return store.learn_many([(f'Quel est le titre de la notice D{number} ?', text)])['stored'] == 1


def refused(kind, fn):
    if kind == 'memory':
        assert not fn()
    else:
        with pytest.raises(OSError):
            fn()


@pytest.mark.parametrize('kind', ['rag', 'memory', 'hifz'])
def test_directory_error_fences_stale_instance(tmp_path, monkeypatch, kind):
    key = secrets.token_hex(32)
    monkeypatch.setenv('ZOR_HIFZ_SECRET', key)
    p = tmp_path / 'store.json'
    store = create(kind, p, key)
    assert add(kind, store, 0)
    old = contents(kind, store)

    def no_sync(path):
        raise OSError('simulated directory sync error')

    with monkeypatch.context() as m:
        m.setattr(_local_storage, 'sync_parent', no_sync)
        refused(kind, lambda: add(kind, store, 1))
    assert contents(kind, store) == old
    after = p.read_bytes()
    refused(kind, lambda: add(kind, store, 2))
    assert p.read_bytes() == after
    fresh = create(kind, p, key)
    current = contents(kind, fresh)
    assert len(current) == 2 and old < current
    assert add(kind, fresh, 2)
    final = contents(kind, create(kind, p, key))
    assert len(final) == 3 and current < final


@pytest.mark.parametrize('kind', ['rag', 'memory', 'hifz'])
def test_pre_replace_error_remains_retryable(tmp_path, monkeypatch, kind):
    key = secrets.token_hex(32)
    monkeypatch.setenv('ZOR_HIFZ_SECRET', key)
    p = tmp_path / 'store.json'
    store = create(kind, p, key)
    assert add(kind, store, 0)
    before = p.read_bytes()

    def no_replace(*args):
        raise OSError('simulated replace error')

    with monkeypatch.context() as m:
        m.setattr(os, 'replace', no_replace)
        refused(kind, lambda: add(kind, store, 1))
    assert before == p.read_bytes()
    assert add(kind, store, 1)
    assert len(contents(kind, create(kind, p, key))) == 2


@pytest.mark.parametrize('kind', ['rag', 'hifz'])
def test_link_rejected_before_store_creation(tmp_path, monkeypatch, kind):
    key = secrets.token_hex(32)
    monkeypatch.setenv('ZOR_HIFZ_SECRET', key)
    parent = tmp_path / 'dir'
    parent.mkdir()
    link = tmp_path / 'alias'
    try:
        link.symlink_to(parent, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("directory links unavailable")
    with pytest.raises(ValueError):
        create(kind, link / 'store.json', key)
    assert not list(parent.iterdir())


def test_import_rollback_on_uncertain_commit(tmp_path, monkeypatch):
    key = secrets.token_hex(32)
    src = create('memory', tmp_path / 'src', key)
    dst = create('memory', tmp_path / 'dst', key)
    assert add('memory', src, 1)
    pack = src.export_sealed()
    def no_sync(path):
        raise OSError('simulated directory sync error')
    with monkeypatch.context() as m:
        m.setattr(_local_storage, 'sync_parent', no_sync)
        with pytest.raises(OSError):
            dst.import_sealed(pack)
    assert not contents('memory', dst)
    assert dst.import_sealed(pack)[0] == 0
    assert contents('memory', create('memory', tmp_path / 'dst', key)) == contents('memory', src)


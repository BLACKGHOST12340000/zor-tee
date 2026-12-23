import json

import pytest

from zor_tee.terrain import TerrainError, TerrainLedger


@pytest.mark.parametrize('record', [[], {'e': [], 's': 'a' * 64},
                                     {'e': {}, 's': 1},
                                     {'e': {}, 's': 'é' * 64}])
def test_malformed_ledger_is_rejected_without_rewriting(tmp_path, record):
    path = tmp_path / 'terrain_ledger.jsonl'
    body = (json.dumps(record) + '\n').encode()
    path.write_bytes(body)
    with pytest.raises(TerrainError):
        TerrainLedger(str(tmp_path), secret='fixture-local')
    assert path.read_bytes() == body


@pytest.mark.parametrize('operation', ['restore', 'repair'])
def test_failed_atomic_replacement_preserves_original(tmp_path, monkeypatch, operation):
    from zor_tee import terrain
    ledger = TerrainLedger(str(tmp_path), secret='fixture-local')
    ledger.ajouter({'type': 'fixture'})
    packet = ledger.export_etat()
    ledger.ajouter({'type': 'second-fixture'})
    path = tmp_path / 'terrain_ledger.jsonl'
    body = path.read_bytes()

    def fail_replace(*args):
        raise OSError('simulated replacement failure')

    monkeypatch.setattr(terrain.os, 'replace', fail_replace)
    with pytest.raises(OSError):
        if operation == 'restore':
            ledger.restaurer_etat(packet)
        else:
            terrain.reparer_ledger(str(tmp_path), secret='fixture-local', garder=1)
    assert path.read_bytes() == body
    assert not list(tmp_path.glob('.terrain_*'))


@pytest.mark.parametrize('record', [[], {'e': [], 's': 'a' * 64},
                                     {'e': {}, 's': 1},
                                     {'e': {}, 's': 'é' * 64}])
def test_explicit_repair_keeps_valid_prefix(tmp_path, record):
    from zor_tee import terrain
    ledger = TerrainLedger(str(tmp_path), secret='fixture-local')
    ledger.ajouter({'type': 'fixture'})
    path = tmp_path / 'terrain_ledger.jsonl'
    prefix = path.read_bytes()
    with path.open('ab') as file:
        file.write((json.dumps(record) + '\n').encode())
    assert terrain.reparer_ledger(str(tmp_path), secret='fixture-local') == {
        'tronque': 1, 'valides': 1}
    assert path.read_bytes() == prefix

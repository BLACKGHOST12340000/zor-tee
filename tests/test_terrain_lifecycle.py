"""Contrats Terrain : intégrité, budget coopératif, révocation et rejouabilité."""
from concurrent.futures import ThreadPoolExecutor
import threading
import time

import pytest

from zor_tee import tahqiq
from zor_tee.terrain import Terrain, TerrainDaemon, TerrainError, TerrainLedger


def _attendre(predicate, timeout=5):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return
        time.sleep(0.01)
    assert predicate()


def test_strict_refuse_avant_creation_registre(tmp_path, monkeypatch):
    monkeypatch.delenv('ZOR_HMAC_SECRET', raising=False)
    monkeypatch.delenv('ZOR_TERRAIN_SECRET', raising=False)
    d = tmp_path / 'neuf'
    monkeypatch.setenv('ZOR_TERRAIN_STRICT', '1')
    with pytest.raises(TerrainError, match='mode strict'):
        TerrainLedger(data_dir=str(d))
    assert not d.exists()
    monkeypatch.delenv('ZOR_TERRAIN_STRICT')
    t = Terrain(data_dir=str(d))
    monkeypatch.setenv('ZOR_TERRAIN_STRICT', '1')
    with pytest.raises(TerrainError, match='mode strict'):
        t.une_manche(reponse_forcee='')
    with pytest.raises(TerrainError, match='mode strict'):
        t.ledger.checkpoint()
    assert not list(d.iterdir())


def test_entrees_et_panne_cognitif_sans_gravure(tmp_path):
    def hors_service(_):
        raise RuntimeError('indisponible')

    t = Terrain(hors_service, secret='test-only-secret', data_dir=str(tmp_path))
    incident = t.une_manche()
    assert 'panne du callback' in incident.erreur_technique
    assert incident.hasanat == incident.dhanb == 0
    with pytest.raises(TerrainError, match='réponse forcée non textuelle'):
        t.une_manche(reponse_forcee=123)
    with pytest.raises(TerrainError, match='question non textuelle'):
        t.une_manche(question=123, reponse_forcee='')
    t.cognitif = lambda _: None
    incident = t.une_manche()
    assert 'callback cognitif non textuelle' in incident.erreur_technique
    assert incident.hasanat == incident.dhanb == 0
    assert t.solde()['manches'] == t.solde()['dhanb'] == 0
    assert not list(tmp_path.iterdir())


def test_rejeu_sans_ecriture_ni_quota_entre_deux_instances(tmp_path, monkeypatch):
    monkeypatch.setenv('ZOR_TERRAIN_DAILY_CAP', '1')
    kw = dict(secret='test-only-secret', data_dir=str(tmp_path))
    t1, t2 = Terrain(**kw), Terrain(**kw)
    q = tahqiq._active()[0].question
    rendez_vous = threading.Barrier(2)
    def manche(terrain):
        rendez_vous.wait(5)
        return terrain.une_manche(question=q, reponse_forcee='')
    with ThreadPoolExecutor(max_workers=2) as executor:
        a, b = executor.map(manche, (t1, t2))
    assert sorted([a.dhanb, b.dhanb])[0] < 0
    assert sorted([a.dhanb, b.dhanb])[1] == 0
    path = tmp_path / 'terrain_ledger.jsonl'
    avant = path.read_bytes()
    t3 = Terrain(**kw)
    replay = t3.une_manche(question=q, reponse_forcee='')
    assert replay.hasanat == replay.dhanb == 0
    assert path.read_bytes() == avant
    assert t3.solde()['manches'] == t3.ledger.manches_aujourdhui() == 1
    with pytest.raises(TerrainError, match='cap quotidien'):
        t3.une_manche(question=q, reponse_forcee='Autre réponse.')


def test_daemon_demarrage_unique_et_arret_cooperatif(tmp_path, monkeypatch):
    monkeypatch.setenv('ZOR_TERRAIN_ENABLED', '1')
    monkeypatch.setenv('ZOR_TERRAIN_ROUNDS_PER_CYCLE', '3')
    entered, release = threading.Event(), threading.Event()
    calls = []
    def modele(question):
        calls.append(question)
        entered.set()
        assert release.wait(5)
        return ''
    t = Terrain(modele, secret='test-only-secret', data_dir=str(tmp_path))
    daemon = TerrainDaemon(t)
    rendez_vous = threading.Barrier(8)
    def demarrer(_):
        rendez_vous.wait(5)
        daemon.start()
    try:
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(demarrer, range(8)))
        assert entered.wait(5)
        daemon.stop(timeout=0)
        assert daemon.status()['actif'] and daemon.status()['arret_en_cours']
        daemon.start()
        assert len(calls) == 1
    finally:
        release.set()
        daemon.stop(timeout=5)
    assert not daemon.status()['actif']
    assert not daemon.status()['arret_en_cours']
    assert len(calls) == 1


def test_daemon_revocation_pendant_callback_sans_gravure(tmp_path, monkeypatch):
    monkeypatch.setenv('ZOR_TERRAIN_ENABLED', '1')
    entered, release = threading.Event(), threading.Event()
    actif = threading.Event()
    actif.set()
    calls = []
    def modele(question):
        calls.append(question)
        entered.set()
        assert release.wait(5)
        return ''
    t = Terrain(modele, secret='test-only-secret', data_dir=str(tmp_path))
    t._ancrage_autorise = actif.is_set
    transaction = threading.RLock()
    t._ancrage_transaction = lambda: transaction
    daemon = TerrainDaemon(t)
    try:
        daemon.start()
        assert entered.wait(5)
        with t._ancrage_transaction():
            actif.clear()
        release.set()
        _attendre(lambda: not daemon.status()['actif'])
        assert 'révoqué' in daemon.status()['derniere_erreur']
        assert len(calls) == 1
        assert not list(tmp_path.iterdir())
    finally:
        release.set()
        daemon.stop()


def test_daemon_ne_demarre_pas_seconde_manche_sans_budget(tmp_path, monkeypatch):
    monkeypatch.setenv('ZOR_TERRAIN_ENABLED', '1')
    monkeypatch.setenv('ZOR_TERRAIN_ROUNDS_PER_CYCLE', '3')
    monkeypatch.setenv('ZOR_TERRAIN_MAX_MS', '200')
    calls = []
    def modele(question):
        calls.append(question)
        time.sleep(0.25)
        return ''
    t = Terrain(modele, secret='test-only-secret', data_dir=str(tmp_path))
    daemon = TerrainDaemon(t)
    try:
        daemon.start()
        _attendre(lambda: daemon.status()['cycles'] == 1)
        assert len(calls) == 1
    finally:
        daemon.stop()


@pytest.mark.parametrize("reinstaller", [False, True])
def test_daemon_ancrage_reel_revoque_sans_suite(tmp_path, monkeypatch, reinstaller):
    from zor_tee.ancrage import Ancrage

    monkeypatch.setenv('ZOR_TERRAIN_ENABLED', '1')
    a = Ancrage(secret='secret-fictif-ancrage-lifecycle-012345678901', data_dir=str(tmp_path))
    a.installer()
    entered, release = threading.Event(), threading.Event()
    calls = []
    def modele(question):
        calls.append(question)
        entered.set()
        assert release.wait(5)
        return 'Réponse de démonstration.'
    t = a.terrain_actif()
    assert t._ancrage_autorise is not None
    t.cognitif = modele
    daemon = TerrainDaemon(t)
    try:
        daemon.start()
        assert entered.wait(5)
        a.desinstaller()
        assert daemon.status()['arret_en_cours']
        if reinstaller:
            assert a.installer()['nouvelle_installation']
            assert a.terrain_actif() is not t
        release.set()
        _attendre(lambda: not daemon.status()['actif'])
        assert daemon.status()['arret_en_cours'] is False
        assert len(calls) == 1
        assert not t.ledger.entries
        assert not (tmp_path / 'terrain_ledger.jsonl').exists()
        with pytest.raises(TerrainError, match='ancrage inactif'):
            daemon.start()
    finally:
        release.set()
        daemon.stop()

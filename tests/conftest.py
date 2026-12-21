"""Fixtures partagées de la suite de tests zor-tee.

Ajouté par l'audit v10.6 (M-02) : les 9 tests de test_hifz.py référençaient une
fixture `store` jamais définie — ce fichier est la correction.
"""

import pytest

from zor_tee.hifz import HifzStore


@pytest.fixture
def store(tmp_path):
    """Un magasin hifz propre par test (chemin temporaire isolé)."""
    return HifzStore(str(tmp_path / "store.json"))


# ---------------------------------------------------------------------------
# v10.9.12 (audit testeurs, reco #1/#4) : le mesh est OPTIONNEL (aiohttp).
# Sans aiohttp, les tests mesh/gossip/pulse échouaient en masse (RuntimeError
# "aiohttp required") au lieu d'être proprement SKIPPÉS. Les classes ci-dessous
# dépendent toutes de MeshDaemon/AsyncMeshNode : skip explicite si aiohttp est
# absent — la suite core (guard, m10, isnad, manhaj, seed, hifz, axiome…) reste
# intégralement exécutée.
# ---------------------------------------------------------------------------
_MESH_TEST_CLASSES = {
    "TestV04GossipCaps",
    "TestV01V05MeshHmac",
    "TestMeshSsrfV2",
    "TestMeshPacketLifecycle",
    "TestMeshPeerSelection",
    "TestMeshHttpPostHardening",
    "TestMeshStormDeep",
    "TestPulseForme",
    "TestRateLimit",
    "TestSeedFailClosed",
}


def pytest_collection_modifyitems(config, items):
    # détection PAR IMPORT (et non find_spec) : couvre l'absence réelle ET les
    # installations cassées de aiohttp.
    try:
        import aiohttp  # noqa: F401
        return
    except Exception:
        pass
    skip = pytest.mark.skip(
        reason="mesh optionnel: aiohttp non installé (pip install zor-tee[mesh])"
    )
    for item in items:
        cls_name = getattr(getattr(item, "cls", None), "__name__", "") or ""
        if cls_name in _MESH_TEST_CLASSES:
            item.add_marker(skip)


@pytest.fixture
def terrain_review_fixture():
    """Finite expected question/answer fixtures, not evidence about the corpus."""
    from terrain_test_fixtures import terrain_review

    return terrain_review

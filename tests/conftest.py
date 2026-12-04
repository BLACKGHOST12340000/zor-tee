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

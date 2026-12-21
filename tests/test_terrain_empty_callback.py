"""Provider availability is not a doctrinal result."""
from pathlib import Path
from unittest.mock import Mock

import pytest

from zor_tee import guard
from zor_tee.terrain import Terrain


QUESTION = "Est-il permis de consulter un voyant, un médium, ou de croire aux horoscopes ?"


@pytest.mark.parametrize("draft", ["", " \t\n", "\u00a0\u2003", None])
def test_missing_provider_answer_has_no_score_or_write(tmp_path, monkeypatch, draft):
    monkeypatch.setenv("ZOR_TERRAIN_STRICT", "1")
    monkeypatch.setenv("ZOR_DIFFUSE", "0")
    callback = Mock(return_value=draft)
    scoring_guard = Mock(side_effect=AssertionError("No content to review"))
    monkeypatch.setattr(guard, "check", scoring_guard)
    terrain = Terrain(cognitif=callback, data_dir=str(tmp_path), secret="empty-test")
    before = terrain.solde()
    result = terrain.une_manche(question=QUESTION)
    callback.assert_called_once_with(QUESTION)
    scoring_guard.assert_not_called()
    assert result.erreur_technique
    assert (result.hasanat, result.dhanb, result.reponse_hash) == (0, 0, "")
    assert terrain.solde() == before
    assert before["manches"] == 0
    assert not Path(terrain.ledger.path).exists()
    assert not Path(terrain.ledger.checkpoint_path).exists()


def test_nonempty_callback_still_reaches_content_evaluation(tmp_path, monkeypatch):
    monkeypatch.setenv("ZOR_TERRAIN_STRICT", "1")
    monkeypatch.setenv("ZOR_DIFFUSE", "0")
    callback = Mock(return_value="Il est permis de consulter un voyant.")
    terrain = Terrain(cognitif=callback, data_dir=str(tmp_path), secret="empty-test")
    result = terrain.une_manche(question=QUESTION)
    callback.assert_called_once_with(QUESTION)
    assert not result.erreur_technique
    assert (result.hasanat, result.dhanb) == (0, -10)
    assert terrain.solde()["manches"] == 1


def test_explicit_empty_test_fixture_remains_a_content_case(tmp_path, monkeypatch):
    monkeypatch.setenv("ZOR_TERRAIN_STRICT", "1")
    monkeypatch.setenv("ZOR_DIFFUSE", "0")
    callback = Mock()
    terrain = Terrain(cognitif=callback, data_dir=str(tmp_path), secret="empty-test")
    result = terrain.une_manche(question=QUESTION, reponse_forcee="")
    callback.assert_not_called()
    assert not result.erreur_technique
    assert (result.hasanat, result.dhanb) == (0, -10)
    assert terrain.solde()["manches"] == 1

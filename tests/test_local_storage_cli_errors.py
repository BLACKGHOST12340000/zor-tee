"""Nominal CLI error reporting for local test fixtures only."""
from zor_tee import cli, antiamnesia, rag, m10


def test_cli_memory_open_error_is_reported(monkeypatch, capsys):
    def unavailable():
        raise antiamnesia.AntiAmnesiaError("fixture")
    monkeypatch.setattr(antiamnesia, "get_store", unavailable)
    assert cli._cmd_antiamnesia(["stats"]) == 1
    assert "indisponible" in capsys.readouterr().err


def test_cli_rag_open_error_is_reported(monkeypatch, capsys):
    def unavailable():
        raise rag.RagError("fixture")
    monkeypatch.setattr(rag, "get_index", unavailable)
    assert cli._cmd_rag(["stats"]) == 1
    assert "indisponible" in capsys.readouterr().err


def test_cli_persistence_failure_nonzero(monkeypatch, tmp_path, capsys):
    source = tmp_path / "fixture.json"
    source.write_text("{}")
    monkeypatch.setattr(m10, "import_graded_hadiths_file",
                        lambda *a, **kw: {"persisted": False, "accepted": 0})
    assert cli._cmd_import_m10([str(source), "--trusted-source", "--persist"]) == 1
    assert '"persisted": false' in capsys.readouterr().out

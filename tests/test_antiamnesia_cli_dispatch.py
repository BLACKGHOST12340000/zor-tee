import pytest

from zor_tee import antiamnesia, cli


@pytest.mark.parametrize("args", [["compter-inconnu"], ["find"], ["capture", "fact"]])
def test_invalid_antiamnesia_command_does_not_open_store(args, monkeypatch, capsys):
    def no_store():
        pytest.fail("commande invalide : lecture du registre inattendue")
    monkeypatch.setattr(antiamnesia, "get_store", no_store)
    assert cli._cmd_antiamnesia(args) == 1
    out = capsys.readouterr()
    assert out.out == "" and "antiamnesia" in out.err


def test_no_argument_still_reports_stats(monkeypatch, capsys):
    monkeypatch.setattr(antiamnesia, "get_store", lambda: type("Fixture", (), {"stats": lambda self: {"records": 0}})())
    assert cli._cmd_antiamnesia([]) == 0
    assert capsys.readouterr().out.strip() == '{"records": 0}'

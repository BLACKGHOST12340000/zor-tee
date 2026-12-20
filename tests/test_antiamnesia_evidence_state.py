import json

from zor_tee import antiamnesia, cli, rag

TEXT = "Le catalogue municipal Atlas porte le code AZ-101."
DECLARED_SOURCE = "Notice fictive portant le code AZ-202"
TEST_CONFIG = "temporary-local-fixture-antiamnesia-0000000"


def make_store(tmp_path):
    return antiamnesia.MemoryStore(str(tmp_path / "memoire.json"), secret=TEST_CONFIG)


def test_capture_duplication_refus_sont_distincts_de_la_preuve(tmp_path):
    store = make_store(tmp_path)
    one = store.capture(TEXT, source=DECLARED_SOURCE)
    raw = (tmp_path / "memoire.json").read_bytes()
    dup = store.capture(TEXT, source="Autre notice déclarée")
    refusal = store.capture("Le catalogue annexe porte le code AX-102.",
                             source=DECLARED_SOURCE, verified=False)
    assert [(r.accepted, r.status, r.stored, r.evidence_state)
            for r in (one, dup, refusal)] == [
        (True, "captured", True, "non_verifie"),
        (True, "duplicate", False, "non_verifie"),
        (False, "refused", False, "non_verifie"),
    ]
    assert dup.record_id == one.record_id
    assert (tmp_path / "memoire.json").read_bytes() == raw
    assert store.get(one.record_id).source == DECLARED_SOURCE


def test_new_status_is_not_part_of_existing_record_or_export(tmp_path):
    store = make_store(tmp_path)
    one = store.capture(TEXT, source=DECLARED_SOURCE)
    path = tmp_path / "memoire.json"
    original = path.read_bytes()
    before = store.get(one.record_id).to_dict()
    assert "evidence_state" not in before
    reopened = make_store(tmp_path)
    found = reopened.get(one.record_id)
    assert found.verified and found.auto_verified  # Historical flags only.
    assert found.evidence_state == "non_verifie"
    assert found.to_dict() == before
    assert reopened.stats()["evidence_state"] == "non_verifie"
    assert reopened.export_sealed()["payload"]["records"] == [before]
    index = rag.RagIndex(str(tmp_path / "index.json"), secret=TEST_CONFIG)
    assert index.add_memory_store(reopened) == (1, 0)
    result = index.retrieve(TEXT)
    assert result.evidence_state == "non_verifie"
    assert len(result.fragments) == 1 and result.fragments[0].verified is False
    assert path.read_bytes() == original


def test_persistence_error_never_counts_as_storage_or_evidence(tmp_path, monkeypatch):
    store = make_store(tmp_path)
    def disk_unavailable():
        raise OSError("disque indisponible (témoin)")
    monkeypatch.setattr(store, "_save", disk_unavailable)
    out = store.capture(TEXT, source=DECLARED_SOURCE).to_report()
    assert out["status"] == "refused" and out["stored"] is False
    assert out["evidence_state"] == "non_verifie"
    assert not store.recent()
    assert not (tmp_path / "memoire.json").exists()


def test_antiamnesia_cli_exposes_controle_local_distinct(tmp_path, monkeypatch, capsys):
    store = make_store(tmp_path)
    monkeypatch.setattr(antiamnesia, "get_store", lambda: store)
    for expected in ("captured", "duplicate"):
        assert cli._cmd_antiamnesia(["capture", "fact", TEXT, "--source", DECLARED_SOURCE]) == 0
        result = json.loads(capsys.readouterr().out)
        assert result["status"] == expected and result["evidence_state"] == "non_verifie"
        assert result["stored"] is (expected == "captured")
    for command in (["recent"], ["find", TEXT]):
        assert cli._cmd_antiamnesia(command) == 0
        assert "preuve=non_verifie" in capsys.readouterr().out

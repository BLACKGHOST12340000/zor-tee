"""Tests for tawhid.py: axiome binding, 3 categories, 7 conditions, m10, guard, persistence."""
import pytest

from zor_tee import axiome, policy_anchor, tawhid
from zor_tee.guardian_journal import GuardianJournal


def test_categories_conditions_and_attributes():
    cats = tawhid.categories()
    assert [c["key"] for c in cats] == ["rububiyyah", "uluhiyyah", "asma_wa_sifat"]

    conds = tawhid.conditions_la_ilaha_illallah()
    assert len(conds) == 7
    assert [c["order"] for c in conds] == [1, 2, 3, 4, 5, 6, 7]

    attrs = tawhid.attributes_from_axiome()
    assert len(attrs) == 39
    assert all(a["occurrences"] >= 1 and a["scenes"] for a in attrs)


def test_full_integrity_and_policy_anchor_binding():
    report = tawhid.verify_integrity()
    assert report["ok"] is True, report
    assert report["missing_refs"] == []
    assert report["guard_failures"] == []
    assert report["tawhid_sha256"] == tawhid.tawhid_digest()

    snap = policy_anchor.anchor_snapshot()
    for key in ("tawhid.py", "axiome.py", "host_session.py", "guardian_journal.py", "axiome_core.json", "axiome_piliers.json"):
        assert key in snap["components"]


def test_fail_closed_if_axiome_altered(monkeypatch):
    monkeypatch.setattr(axiome, "verify_core", lambda: False)
    with pytest.raises(tawhid.TawhidError):
        tawhid.presentation()
    report = tawhid.verify_integrity()
    assert report["ok"] is False and report["tawhid_sha256"] is None


def test_persist_snapshot_with_hmac_checkpoint(tmp_path):
    secret = b"0123456789abcdef0123456789abcdef"
    jp = tmp_path / "tawhid_journal.jsonl"
    saved = tawhid.persist_snapshot(jp, secret=secret, strict=True)
    assert saved["persisted"] is True
    j = GuardianJournal(jp, secret=secret, strict=True)
    assert j.verify(saved["checkpoint"]) == (True, "ok")


def test_exact_extraction_and_detached_snapshot():
    core=axiome.load_core()["noyau_creation"]["versets"]
    held = {"2:285-286": {"Al-Ghafur", "Ar-Rahim"},
            "7:54-56": {"Al-Khaliq", "Al-Mudabbir"},
            "6:59": {"Al-'Alim", "Dhu maqalih al-ghayb (détenteur des clés de l'invisible)"}}
    expected = {name for row in core for name in row["attributs"] if name not in held.get(row["reference"], set())}
    attrs=tawhid.attributes_from_axiome()
    assert len(expected)==39 and {x["attribute"] for x in attrs}==expected
    for row in attrs:
        ids=[v["id"] for v in core if row["attribute"] in v["attributs"] and row["attribute"] not in held.get(v["reference"], set())]
        assert row["occurrences"]==len(ids)
        assert [scene["scene_id"] for scene in row["scenes"]]==ids
    snap=tawhid.presentation()
    snap["attributes"].clear()
    assert tawhid.presentation()["attributes_count"]==39
    assert tawhid.presentation()["axiome_piliers_sha256"]==axiome.PINNED_PILIERS_SHA256
    assert "update_notice.py" in policy_anchor._CRITICAL_MODULES
    assert {"universal_profile.py", "checkpoint_registry.py"} <= set(policy_anchor._CRITICAL_MODULES)
    assert len(policy_anchor._CRITICAL_MODULES)+len(policy_anchor._CORPUS_FILES)==58
    assert len(set(policy_anchor._CRITICAL_MODULES+policy_anchor._CORPUS_FILES))==58


@pytest.mark.parametrize("which", ["core","piliers"])
@pytest.mark.parametrize("damage", ["changed","duplicate","symlink","malformed","missing"])
def test_bad_axiome_file_fails_closed(tmp_path,monkeypatch,which,damage):
    import json
    from pathlib import Path
    attr="_CORE_PATH" if which=="core" else "_PILIERS_PATH"
    src=Path(getattr(axiome,attr));target=tmp_path/src.name
    raw=src.read_bytes()
    if damage=="changed":
        data=json.loads(raw);data["unexpected"]="changed";target.write_text(json.dumps(data))
    elif damage=="duplicate":
        # The duplicate key has the same last value; a normal JSON parser
        # would produce the original object and canonical seal.
        obj=json.loads(raw);k=next(iter(obj))
        target.write_text("{"+json.dumps(k)+":null,"+raw.decode().lstrip()[1:])
    elif damage=="symlink":
        target.symlink_to(src)
    elif damage=="malformed":
        target.write_text("{not-json")
    monkeypatch.setattr(axiome,attr,str(target))
    with pytest.raises(tawhid.TawhidError):tawhid.attributes_from_axiome()
    report=tawhid.verify_integrity()
    assert not report["ok"] and report["tawhid_sha256"] is None
    assert report["refs_checked"]==0 and report["guard_texts_checked"]==0
    assert report["axiome_core_verified" if which=="core" else "axiome_piliers_verified"] is False
    with pytest.raises(ValueError):policy_anchor.anchor_snapshot()


def test_anchor_rejects_corrupt_bundled_axiome_without_path_override(tmp_path,monkeypatch):
    import json
    from pathlib import Path
    src=Path(axiome._CORE_PATH)
    altered=tmp_path/src.name
    obj=json.loads(src.read_bytes());obj["noyau_creation"]["usage"]="altered"
    altered.write_text(json.dumps(obj))
    with pytest.raises(ValueError):
        policy_anchor._sealed_axiome_sha256(altered,axiome.PINNED_CORE_SHA256)
    link=tmp_path/"link.json";link.symlink_to(src)
    with pytest.raises(ValueError):
        policy_anchor._sealed_axiome_sha256(link,axiome.PINNED_CORE_SHA256)


def test_full_scene_and_authored_checks():
    report=tawhid.verify_integrity()
    assert report["ok"] and report["refs_checked"]==9
    assert report["axiome_scene_refs_checked"]==55 and report["guard_texts_checked"]==71


def test_missing_refs_guard_refusal_and_mid_check_drift(tmp_path,monkeypatch):
    from types import SimpleNamespace
    import zor_tee.terrain as terrain
    import zor_tee.guard as guard
    secret=b"test-key-only-not-real-secret"
    target=tmp_path/"no-write.jsonl"
    with monkeypatch.context() as m:
        m.setattr(terrain,"valider_citation",lambda _: ([],[]))
        r=tawhid.verify_integrity()
        assert not r["ok"] and r["missing_refs"] and r["tawhid_sha256"] is None
        with pytest.raises(tawhid.TawhidError):tawhid.persist_snapshot(target,secret=secret)
    with monkeypatch.context() as m:
        m.setattr(guard,"check",lambda *a,**kw:SimpleNamespace(allowed=False))
        r=tawhid.verify_integrity()
        assert not r["ok"] and len(r["guard_failures"])==71
        with pytest.raises(tawhid.TawhidError):tawhid.persist_snapshot(target,secret=secret)
    with monkeypatch.context() as m:
        m.setattr(tawhid,"verify_anchor",lambda _: (False,"policy drift"))
        r=tawhid.verify_integrity()
        assert not r["ok"] and r["error"]=="policy drift" and r["tawhid_sha256"] is None
        with pytest.raises(tawhid.TawhidError):tawhid.persist_snapshot(target,secret=secret)
    assert not target.exists()


def test_strict_persistence_external_tip_and_rollback(tmp_path):
    secret=b"test-key-only-not-real-secret"
    p=tmp_path/"tawhid.jsonl"
    with pytest.raises(tawhid.TawhidError):tawhid.persist_snapshot(p)
    with pytest.raises(tawhid.TawhidError):tawhid.persist_snapshot(p,secret=secret,strict=False)
    first=tawhid.persist_snapshot(p,secret=secret)
    old=p.read_bytes()
    with pytest.raises(tawhid.TawhidError):tawhid.persist_snapshot(p,secret=secret)
    second=tawhid.persist_snapshot(p,secret=secret,expected_checkpoint=first["checkpoint"])
    assert second["checkpoint"]["last_seq"]==2
    assert second["checkpoint"]["tip_hash"]==second["entry_hash"]
    j=GuardianJournal(p,secret=secret,strict=True)
    tail=j.verified_tail()
    assert tail["policy_sha256"]==tail["decision"]["policy_sha256"]==second["policy_sha256"]
    assert tail["decision"]["tawhid_sha256"]==second["tawhid_sha256"]
    import hashlib
    body=dict(tail["decision"]["snapshot"]);digest=body.pop("tawhid_sha256")
    assert hashlib.sha256(tawhid._canonical_bytes(body)).hexdigest()==digest==second["tawhid_sha256"]
    assert body["attributes_count"]==39
    assert j.verify(second["checkpoint"])[0]
    with pytest.raises(tawhid.TawhidError):tawhid.persist_snapshot(p,secret=secret,expected_checkpoint=first["checkpoint"])
    p.write_bytes(old)
    with pytest.raises(tawhid.TawhidError):tawhid.persist_snapshot(p,secret=secret,expected_checkpoint=second["checkpoint"])
    assert p.read_bytes()==old


def test_atomic_journal_required_policy_and_tip(tmp_path,monkeypatch):
    import zor_tee.guardian_journal as module
    secret=b"test-key-only-not-real-secret"
    p=tmp_path/"atomic.jsonl";j=GuardianJournal(p,secret=secret,strict=True)
    tip=j.export_checkpoint()
    current=policy_anchor.policy_sha256()
    with monkeypatch.context() as m:
        m.setattr(module,"policy_sha256",lambda: "1"*64)
        with pytest.raises(ValueError):j.append("tawhid",{},expected_policy_sha256=current,expected_checkpoint=tip,with_checkpoint=True)
        assert not p.exists()
    entry=j.append("tawhid",{},expected_policy_sha256=current,expected_checkpoint=tip,with_checkpoint=True)
    assert entry["checkpoint"]["tip_hash"]==entry["entry_hash"]
    assert entry["checkpoint"]["policy_sha256"]==current
    stale=p.read_bytes()
    with pytest.raises(ValueError):j.append("tawhid",{},expected_checkpoint=tip)
    assert p.read_bytes()==stale

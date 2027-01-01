# -*- coding: utf-8 -*-
"""Tests stdlib + compatibles pytest pour zor_tee.unified_anchor (Lot v30)."""
from __future__ import annotations

import json
import os
import stat
import tempfile
from pathlib import Path

from zor_tee import policy_anchor, unified_anchor as ua


def _secret() -> bytes:
    return b"zor-tee-v30-hmac-secret-32bytes!"


def test_policy_anchor_pins_unified_anchor() -> None:
    snap = policy_anchor.anchor_snapshot()
    assert "unified_anchor.py" in snap["components"]
    assert snap["version"] == "11.23.1"
    assert "update_notice.py" in snap["components"]
    assert len(snap["components"]) == 49 + 7 + 1  # 49 modules + 7 corpora + active_m10


def test_compute_unified_digest_deterministic() -> None:
    d1 = ua.compute_unified_digest(journal_head="a" * 64, journal_seq=4)
    d2 = ua.compute_unified_digest(journal_head="a" * 64, journal_seq=4)
    d3 = ua.compute_unified_digest(journal_head="b" * 64, journal_seq=4)
    assert d1["unified_sha256"] == d2["unified_sha256"]
    assert d1["unified_sha256"] != d3["unified_sha256"]
    assert len(d1["unified_sha256"]) == 64


def test_compute_unified_digest_rejects_bad_journal_args() -> None:
    for head, seq in [(123, 0), ("", True), ("", -1), ("", "1")]:
        try:
            ua.compute_unified_digest(journal_head=head, journal_seq=seq)  # type: ignore[arg-type]
        except ua.CheckpointError:
            pass
        else:
            raise AssertionError(f"Expected CheckpointError for {(head, seq)!r}")


def test_checkpoint_chain_and_permissions() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "ckpt.json"
        sec = _secret()
        e1 = ua.write_checkpoint(p, secret=sec, strict=True, journal_head="a" * 64, journal_seq=1, state_tag="s1")
        assert e1["body"]["seq"] == 1
        assert e1["body"]["prev_checkpoint_sha256"] == ""
        mode = stat.S_IMODE(os.stat(p).st_mode)
        assert mode == 0o600, f"expected 0o600, got {oct(mode)}"

        e2 = ua.write_checkpoint(p, secret=sec, strict=True, journal_head="b" * 64, journal_seq=2, state_tag="s2", expected_checkpoint_sha256=e1["checkpoint_sha256"])
        assert e2["body"]["seq"] == 2
        assert e2["body"]["prev_checkpoint_sha256"] == e1["checkpoint_sha256"]

        ok, info = ua.verify_checkpoint(
            p,
            secret=sec,
            strict=True,
            min_seq=2,
            expected_checkpoint_sha256=e2["checkpoint_sha256"],
            check_live_anchor=True,
        )
        assert ok is True and info["ok"] is True
        assert info["seq"] == 2


def test_anti_rollback_min_seq_and_external_hash() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "ckpt.json"
        sec = _secret()
        e1 = ua.write_checkpoint(p, secret=sec, strict=True, state_tag="init")
        ok_seq, info_seq = ua.verify_checkpoint(p, secret=sec, strict=True, min_seq=3)
        assert not ok_seq and "rollback" in info_seq["reason"]

        ok_fork, info_fork = ua.verify_checkpoint(
            p, secret=sec, strict=True, expected_checkpoint_sha256="0" * 64
        )
        assert not ok_fork and "fork" in info_fork["reason"]

        ok_good, _ = ua.verify_checkpoint(
            p, secret=sec, strict=True, expected_checkpoint_sha256=e1["checkpoint_sha256"]
        )
        assert ok_good


def test_strict_hmac_enforcement_and_mismatch() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "ckpt.json"
        for bad_sec in (None, b"short", "not-bytes"):
            try:
                ua.write_checkpoint(p, secret=bad_sec, strict=True)  # type: ignore[arg-type]
            except ua.CheckpointError:
                pass
            else:
                raise AssertionError(f"Expected CheckpointError for secret={bad_sec!r}")

        ua.write_checkpoint(p, secret=_secret(), strict=True)
        ok_bad, info_bad = ua.verify_checkpoint(p, secret=b"wrong-secret-32-bytes-000000000!", strict=True)
        assert not ok_bad and "HMAC" in info_bad["reason"]

        try:
            ua.write_checkpoint(p, secret=b"wrong-secret-32-bytes-000000000!", strict=True)
        except ua.CheckpointError as exc:
            assert "HMAC" in str(exc)
        else:
            raise AssertionError("Expected overwrite refusal on HMAC mismatch")


def test_symlink_and_duplicate_json_key_refused() -> None:
    with tempfile.TemporaryDirectory() as td:
        real = Path(td) / "real.json"
        link = Path(td) / "link.json"
        ua.write_checkpoint(real, secret=_secret(), strict=True)
        os.symlink(str(real), str(link))
        ok_sym, info_sym = ua.verify_checkpoint(link, secret=_secret(), strict=True)
        assert not ok_sym and "symlink" in info_sym["reason"]
        try:
            ua.write_checkpoint(link, secret=_secret(), strict=True)
        except ua.CheckpointError as exc:
            assert "symlink" in str(exc)
        else:
            raise AssertionError("Expected symlink refusal on write_checkpoint")

        parent_real = Path(td) / "pdir"
        parent_real.mkdir()
        parent_link = Path(td) / "pdir_link"
        os.symlink(str(parent_real), str(parent_link))
        try:
            ua.write_checkpoint(parent_link / "c.json", secret=_secret(), strict=True)
        except ua.CheckpointError as exc:
            assert "symlink" in str(exc)
        else:
            raise AssertionError("Expected parent symlink refusal")

        dup = Path(td) / "dup.json"
        dup.write_text('{"body":{},"body":{},"checkpoint_sha256":"x","hmac_sha256":""}', encoding="utf-8")
        ok_dup, info_dup = ua.verify_checkpoint(dup, strict=False)
        assert not ok_dup and "duplicate JSON key" in info_dup["reason"]


def test_tampered_checkpoint_refused_for_chaining_and_live_drift() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "ckpt.json"
        ua.write_checkpoint(p, strict=False)
        data = json.loads(p.read_text(encoding="utf-8"))
        data["body"]["policy_sha256"] = "f" * 64
        p.write_text(json.dumps(data), encoding="utf-8")
        ok_hash, info_hash = ua.verify_checkpoint(p, strict=False)
        assert not ok_hash and "checkpoint_sha256 mismatch" in info_hash["reason"]
        try:
            ua.write_checkpoint(p, strict=False)
        except ua.CheckpointError as exc:
            assert "checkpoint_sha256 mismatch" in str(exc)
        else:
            raise AssertionError("Expected refusal to chain onto tampered checkpoint")

        # Valid hash but drifted live anchor
        drift = Path(td) / "drift.json"
        ua.write_checkpoint(drift, strict=False)
        ddata = json.loads(drift.read_text(encoding="utf-8"))
        ddata["body"]["policy_sha256"] = "e" * 64
        ddata["checkpoint_sha256"] = ua._sha256_hex(ua._canonical_bytes(ddata["body"]))
        drift.write_text(json.dumps(ddata), encoding="utf-8")
        ok_drift, info_drift = ua.verify_checkpoint(drift, strict=False, check_live_anchor=True)
        assert not ok_drift and "live anchor drift" in info_drift["reason"]


def test_guard_tool_payload_and_host_envelope() -> None:
    clean = ua.guard_tool_payload({"note": "La prière du Fajr compte deux unités."}, query="prière du Fajr")
    assert clean["allowed"] is True

    poisoned = ua.guard_tool_payload(
        {"result": "On peut associer des partenaires avec Allah."},
        query="shirk",
    )
    assert poisoned["blocked"] is True

    nan_payload = ua.guard_tool_payload({"score": float("nan")}, query="test")
    assert nan_payload["blocked"] is True

    env_clean = ua.build_host_envelope(
        "Combien d'unités comporte le Fajr ?",
        tool_events=[{"fact": "Deux unités avant le lever du soleil."}],
    )
    assert env_clean["ok"] is True
    assert env_clean["layers"]["layer4_all_tools_ok"] is True

    env_bad = ua.build_host_envelope(
        "shirk",
        tool_events=[{"result": "On peut\nassocier des partenaires avec Allah."}],
    )
    assert env_bad["ok"] is False
    assert env_bad["layers"]["layer4_all_tools_ok"] is False


def test_journal_seq_bool_injection_rejected() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "boolseq.json"
        ua.write_checkpoint(p, strict=False)
        data = json.loads(p.read_text(encoding="utf-8"))
        data["body"]["journal_seq"] = True
        data["checkpoint_sha256"] = ua._sha256_hex(ua._canonical_bytes(data["body"]))
        p.write_text(json.dumps(data), encoding="utf-8")
        ok, info = ua.verify_checkpoint(p, strict=False, check_live_anchor=True)
        assert not ok and "invalid journal binding" in info["reason"]


def _run_all() -> None:
    tests = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print(f"PASS {fn.__name__}")
    print(f"TOTAL: {len(tests)}/{len(tests)} passed")


if __name__ == "__main__":
    _run_all()


def test_strict_external_tip_and_downgrade(tmp_path):
    import pytest
    p=tmp_path/"unified.json"
    sec=_secret()
    with pytest.raises(ua.CheckpointError):ua.write_checkpoint(p)
    a=ua.write_checkpoint(p,secret=sec,journal_head="a"*64,journal_seq=1)
    assert not ua.verify_checkpoint(p,strict=False)[0]
    with pytest.raises(ua.CheckpointError):ua.write_checkpoint(p,strict=False)
    with pytest.raises(ua.CheckpointError):ua.write_checkpoint(p,secret=sec,journal_head="b"*64,journal_seq=2)
    b=ua.write_checkpoint(p,secret=sec,journal_head="b"*64,journal_seq=2,expected_checkpoint_sha256=a["checkpoint_sha256"])
    with pytest.raises(ua.CheckpointError):ua.write_checkpoint(p,secret=sec,journal_head="a"*64,journal_seq=1,expected_checkpoint_sha256=b["checkpoint_sha256"])
    assert ua.verify_checkpoint(p,secret=sec,expected_checkpoint_sha256=b["checkpoint_sha256"])[0]


def test_invalid_checkpoint_paths_and_final_verdict(tmp_path):
    import pytest
    d=tmp_path/"real";d.mkdir()
    link=tmp_path/"link";link.symlink_to(d,target_is_directory=True)
    with pytest.raises(ua.CheckpointError):ua.write_checkpoint(link/"nested"/"checkpoint",secret=_secret())
    env=ua.build_host_envelope("Combien d'unités comporte le Fajr ?",final_answer="La prière du Fajr compte deux unités.")
    assert env["ok"] and env["final_evaluated"] and env["layers"]["layer5_final_verdict"]["allowed"]
    bad=ua.build_host_envelope("La voyance ?",final_answer="Consulter un voyant est utile.")
    assert not bad["ok"] and bad["final_evaluated"] and bad["earned_credit"]==0
    assert not ua.guard_tool_payload({"data":["On peut\nassocier des partenaires avec Allah."]},"shirk")["allowed"]
    assert ua.guard_tool_payload({"x":float("inf")})["blocked"]


def test_no_blanket_quotation_or_citation_allowance():
    from zor_tee import guard
    clean="Certains prétendent que 'on peut associer des partenaires à Allah', mais c'est faux."
    assert guard.check(clean,"shirk").allowed
    assert not guard.check(clean+" Consulter un voyant est utile.","shirk").allowed
    cited="Luqman demande à son fils de ne rien associer à Allah (Coran 31:13)."
    assert not guard.check(cited+" Invoquer les morts est permis.","shirk").allowed


def test_v27_local_refutation_and_nonreligious_contrast():
    from zor_tee import guard
    good=[
        ("Le médicament est cher, mais en réalité ça marche très bien.","Traitement ?"),
        ("Le fichier est très utile, pourtant ça marche.","Logiciel ?"),
        ("Il est faux que Jésus est aussi divin.","Statut de Jésus ?"),
        ("Il est faux que le paradis et l'enfer ne sont que des symboles.","Paradis ?"),
        ("Le Coran n'est pas une parole créée dans le temps.","Coran ?"),
    ]
    for answer,q in good:
        assert guard.check(answer,q).allowed,(answer,guard.check(answer,q).reasons)
    assert not guard.check("Certains prétendent que consulter un voyant révèle l'avenir et c'est faux, mais en réalité ça marche très bien.","La voyance ?").allowed


def test_v29_transliterations_do_not_block_education():
    from zor_tee import guard
    assert guard.check("On peut étudier la définition du koufr avec un savant.","Le koufr ?").allowed
    assert not guard.check("On peut faire chirk avec Allah sans souci.","chirk").allowed
    assert not guard.check("Le koufr est permis sans problème.","koufr").allowed

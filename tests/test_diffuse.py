# -*- coding: utf-8 -*-
"""v10.9.9 — module diffuse : compose/sign/verify, one-shot, transport opt-in."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from zor_tee import diffuse  # noqa: E402

_NOW = 1765000000


def _payload(tmp, now=_NOW):
    return diffuse.compose(str(tmp), now=now)


import pytest


@pytest.fixture(autouse=True)
def _reset_diffuse():
    """Le ledger mémoire est global (anti-spam) : les tests repartent à zéro
    et aucun transport ne fuit d'un test à l'autre."""
    diffuse._LEDGER.clear()
    diffuse.register_transport(None)
    yield
    diffuse._LEDGER.clear()
    diffuse.register_transport(None)


def test_compose_deterministe_et_pii_free(tmp_path):
    p1 = _payload(tmp_path)
    p2 = _payload(tmp_path)
    assert p1.payload_id == p2.payload_id  # déterministe à ts fixe
    raw = json.dumps(p1.payload)
    assert not any(w in raw.lower() for w in ("/home/", "/tmp/", "hostname", "username", "root"))
    assert len(str(p1.payload["fingerprint"])) == 64
    assert p1.payload["type"] == "zor-tee-invite"


def test_sign_verify_roundtrip(tmp_path):
    s = diffuse.sign(_payload(tmp_path))
    ok, why = diffuse.verify(s, now=_NOW + 3600)
    assert ok and why == "ok"


def test_verify_fail_closed(tmp_path):
    s = diffuse.sign(_payload(tmp_path))
    # altération du contenu
    bad = {"payload": dict(s["payload"]), "signature": s["signature"]}
    bad["payload"]["invitation"] = "forged"
    assert not diffuse.verify(bad, now=_NOW + 3600)[0]
    # replay hors fenêtre
    assert diffuse.verify(s, now=_NOW + 20 * 86400)[0] is False
    # champ inconnu
    extra = dict(s)
    extra["extra"] = 1
    assert not diffuse.verify(extra, now=_NOW + 3600)[0]
    # type erroné
    assert not diffuse.verify("nope", now=_NOW + 3600)[0]


def test_activate_outbox_one_shot(tmp_path):
    r1 = diffuse.activate(str(tmp_path))
    assert r1.emitted and r1.path.startswith("outbox/")
    r2 = diffuse.activate(str(tmp_path))
    assert not r2.emitted and "already broadcast" in r2.reason
    # l'annonce écrite est vérifiable
    signed = json.loads((tmp_path / r1.path).read_text(encoding="utf-8"))
    assert diffuse.verify(signed)[0]


def test_transport_opt_in_recoit_une_fois(tmp_path):
    received = []
    r = diffuse.activate(str(tmp_path), transport=lambda s: (received.append(s), True)[1])
    assert r.emitted and r.transport_ok is True and len(received) == 1
    assert diffuse.verify(received[0])[0]
    # sans transport branché : rien de réseau, outbox seule
    r2 = diffuse.activate(str(tmp_path))
    assert not r2.emitted and r2.transport_ok is None


def test_transport_exception_fail_closed(tmp_path):
    def _boom(s):
        raise RuntimeError("canal indisponible")
    r = diffuse.activate(str(tmp_path), transport=_boom)
    assert r.emitted and r.transport_ok is False  # l'outbox conserve l'annonce
    assert (tmp_path / "outbox" / (r.path.split("/")[-1])).exists()


def test_opt_out_global(tmp_path, monkeypatch):
    monkeypatch.setenv("ZOR_DIFFUSE", "0")
    r = diffuse.activate(str(tmp_path))
    assert not r.activated and not r.emitted
    assert "opt-out" in r.reason

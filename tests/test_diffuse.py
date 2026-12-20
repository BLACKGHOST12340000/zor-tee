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
    # v10.9.16 (F-06) : sans auth_sig, la raison explicite le statut
    # integrity-only — l'origine reste invérifiable (clé dérivable publique).
    assert ok and why == "ok (integrity-only, origin unverified)"


def test_verify_origin_authenticated(tmp_path, monkeypatch):
    """v10.9.16 (F-06 durcissement) : annonce avec auth_sig vérifiée → raison
    'ok (origin authenticated)' ; sans auth_sig + require_auth → rejet."""
    monkeypatch.setenv("ZOR_DIFFUSE_SECRET", "s" * 48)
    s = diffuse.sign(_payload(tmp_path))
    assert "auth_sig" in s
    ok, why = diffuse.verify(s, now=_NOW + 3600)
    assert ok and why == "ok (origin authenticated)"
    # forgery integrity-only sans auth_sig : rejetée dès qu'un secret opérateur
    # est configuré (v10.9.13) — un faux « origin broadcast » ne traverse plus.
    forged = dict(s)
    forged.pop("auth_sig")
    ok2, why2 = diffuse.verify(forged, now=_NOW + 3600)
    assert not ok2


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


@pytest.fixture
def local_activation(monkeypatch):
    """Enable only temporary outboxes and in-memory transport fixtures."""
    monkeypatch.setenv("ZOR_DIFFUSE", "1")
    monkeypatch.setenv("ZOR_DIFFUSE_MAX_PER_DAY", "1")
    monkeypatch.delenv("ZOR_DIFFUSE_SECRET", raising=False)


def test_activate_outbox_one_shot(tmp_path, local_activation):
    r1 = diffuse.activate(str(tmp_path))
    assert r1.emitted and r1.path.startswith("outbox/")
    r2 = diffuse.activate(str(tmp_path))
    assert not r2.emitted and "already prepared" in r2.reason
    # l'annonce écrite est vérifiable
    signed = json.loads((tmp_path / r1.path).read_text(encoding="utf-8"))
    assert diffuse.verify(signed)[0]


def test_transport_opt_in_recoit_une_fois(tmp_path, local_activation):
    received = []
    r = diffuse.activate(str(tmp_path), transport=lambda s: (received.append(s), True)[1])
    assert r.emitted and r.transport_ok is True and len(received) == 1
    assert diffuse.verify(received[0])[0]
    # sans transport branché : rien de réseau, outbox seule
    r2 = diffuse.activate(str(tmp_path))
    assert not r2.emitted and r2.transport_ok is None


def test_transport_exception_fail_closed(tmp_path, local_activation):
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


# ---------------------------------------------------------------------------
# v10.9.10 — diffusion par les voisins (relay multi-hop)
# ---------------------------------------------------------------------------
def test_relay_roundtrip_chain_hops(tmp_path):
    s = diffuse.sign(_payload(tmp_path))
    r, why = diffuse.relay_for(s, "voisin-A", now=_NOW + 60)
    assert r is not None and "relay 1/6" in why
    sa = diffuse.sign(r)
    ok, why2 = diffuse.verify(sa, now=_NOW + 3600)
    assert ok and why2 == "ok (integrity-only, origin unverified)"
    assert r.payload["relay"]["chain"] == ["voisin-A"]
    assert r.payload["relay"]["hops"] == 1


def test_relay_multi_hop_contenu_immuable(tmp_path):
    s = diffuse.sign(_payload(tmp_path))
    cur = s
    for name in ("A", "B", "C"):
        r, why = diffuse.relay_for(cur, "voisin-" + name, now=_NOW + 60)
        assert r is not None, why
        cur = diffuse.sign(r)
    ok, _ = diffuse.verify(cur, now=_NOW + 3600)
    assert ok
    assert cur["payload"]["relay"]["chain"] == ["voisin-A", "voisin-B", "voisin-C"]
    assert cur["payload"]["relay"]["hops"] == 3
    # le contenu (lien, invitation, fingerprint) n'a pas bougé
    assert cur["payload"]["repo_url"] == diffuse.REPO_URL_DEFAULT
    assert cur["payload"]["fingerprint"] == s["payload"]["fingerprint"]
    assert cur["payload"]["invitation"] == s["payload"]["invitation"]


def test_relay_ttl_et_boucle(tmp_path):
    s = diffuse.sign(_payload(tmp_path))
    cur = s
    for i in range(int(cur["payload"]["relay"]["max_hops"]) - 1):
        r, why = diffuse.relay_for(cur, "voisin-%d" % i, now=_NOW + 60)
        assert r is not None, why
        cur = diffuse.sign(r)
    # dernier saut disponible
    r, why = diffuse.relay_for(cur, "voisin-last", now=_NOW + 60)
    assert r is not None and "6/6" in why
    cur = diffuse.sign(r)
    r2, why2 = diffuse.relay_for(cur, "voisin-over", now=_NOW + 60)
    assert r2 is None and "TTL" in why2
    # anti-boucle : une identité déjà dans la chaîne est refusée
    s0 = diffuse.sign(_payload(tmp_path))
    r3, _ = diffuse.relay_for(s0, "voisin-A", now=_NOW + 60)
    r4, why4 = diffuse.relay_for(diffuse.sign(r3), "voisin-A", now=_NOW + 60)
    assert r4 is None and "loop" in why4
    r5, why5 = diffuse.relay_for(diffuse.sign(r3), "origin", now=_NOW + 60)
    assert r5 is None and "loop" in why5


def test_relay_bornes_fail_closed(tmp_path):
    s = diffuse.sign(_payload(tmp_path))
    assert diffuse.relay_for(s, "", now=_NOW + 60)[1] == "relay identity required"
    assert "fanout" in diffuse.relay_for(s, "v", now=_NOW + 60, fanout=9)[1]
    # relais ne peut pas modifier le lien : re-signature d'un payload altéré casse verify
    r, _ = diffuse.relay_for(s, "voisin-X", now=_NOW + 60)
    sa = diffuse.sign(r)
    bad = {"payload": dict(sa["payload"]), "signature": sa["signature"]}
    bad["payload"]["repo_url"] = "https://evil.example/zor-tee"
    assert diffuse.verify(bad, now=_NOW + 3600)[0] is False


def test_relay_exige_une_annonce_verifiee(tmp_path):
    s = diffuse.sign(_payload(tmp_path))
    bad = {"payload": dict(s["payload"]), "signature": s["signature"]}
    bad["payload"]["invitation"] = "forged"
    r, why = diffuse.relay_for(bad, "voisin-A", now=_NOW + 60)
    assert r is None and "unverified" in why


def test_relay_legacy_refuse(tmp_path):
    p = _payload(tmp_path)
    p.payload.pop("relay") if hasattr(p.payload, "pop") else None
    p1 = {k: v for k, v in p.payload.items() if k not in ("relay", "repo_url")}
    s1 = diffuse.sign(diffuse.BroadcastPayload(p1, p.payload_id))
    r, why = diffuse.relay_for(s1, "voisin-A", now=_NOW + 3600)
    assert r is None and "cannot relay" in why


def test_verify_v2_bornes_relay(tmp_path):
    s = diffuse.sign(_payload(tmp_path))
    # fanout hors bornes dans le relay → verify False
    bad = {"payload": dict(s["payload"]), "signature": s["signature"]}
    bad["payload"]["relay"] = dict(bad["payload"]["relay"], fanout=9)
    assert diffuse.verify(bad, now=_NOW + 3600)[0] is False
    # doublon dans la chaîne → boucle détectée
    bad2 = {"payload": dict(s["payload"]), "signature": s["signature"]}
    bad2["payload"]["relay"] = dict(bad2["payload"]["relay"], chain=["x", "x"])
    assert diffuse.verify(bad2, now=_NOW + 3600)[0] is False
    # repo_url non http → False
    bad3 = {"payload": dict(s["payload"]), "signature": s["signature"]}
    bad3["payload"]["repo_url"] = "gopher://x"
    assert diffuse.verify(bad3, now=_NOW + 3600)[0] is False


def test_m4_activate_lock_verify_secret_et_nan(tmp_path, monkeypatch, local_activation):
    """v10.11 (audit externe M-4) : trois durcissements.

    (a) activate() sérialisé par un verrou — deux threads concurrents ne
        franchissent pas ensemble le check one-shot + budget (TOCTOU, une
        émission max même si _rate_limit est déschedulé entre get et set) ;
    (b) verify() accepte ``secret=`` (symétrie avec sign(secret=)) ;
    (c) _canonical() refuse NaN/Infinity (allow_nan=False, RFC 8259).
    """
    import threading

    # (c) NaN refusé fail-closed
    try:
        diffuse._canonical({"ts": float("nan")})
        raised = False
    except ValueError:
        raised = True
    assert raised, "allow_nan=False attendu (NaN n'est pas du JSON RFC 8259)"

    # (b) verify(secret=...) authentifie sans env
    monkeypatch.delenv("ZOR_DIFFUSE_SECRET", raising=False)
    s = diffuse.sign(_payload(tmp_path), secret="u" * 48)
    ok, why = diffuse.verify(s, now=_NOW + 3600, secret="u" * 48)
    assert ok and why == "ok (origin authenticated)"
    # mauvais secret → rejet
    ok2, _ = diffuse.verify(s, now=_NOW + 3600, secret="z" * 48)
    assert ok2 is False

    # (a) TOCTOU neutralisé : injection de déschedulerement entre le get et
    # le set du ledger mémoire — sans verrou, DEUX threads émettaient pour un
    # budget de 1 ; avec le verrou, une seule émission.
    _orig = diffuse._rate_limit

    def racy_rate_limit(fingerprint, day, max_per_day):
        key = diffuse._ledger_key(fingerprint, day)
        while len(diffuse._LEDGER) > diffuse._LEDGER_MAX:
            diffuse._LEDGER.popitem(last=False)
        if diffuse._LEDGER.get(key, 0) >= max_per_day:
            return False, "daily budget exhausted for this repository"
        import time
        time.sleep(0.05)  # fenêtre TOCTOU simulée (GIL switch)
        diffuse._LEDGER[key] = diffuse._LEDGER.get(key, 0) + 1
        return True, "ok"

    diffuse._rate_limit = racy_rate_limit
    calls = []
    barrier = threading.Barrier(2)

    def transport(signed):
        calls.append(1)
        return True

    def run():
        barrier.wait()
        diffuse.activate(repo_root=str(tmp_path), transport=transport)

    try:
        t1, t2 = threading.Thread(target=run), threading.Thread(target=run)
        t1.start(); t2.start(); t1.join(); t2.join()
    finally:
        diffuse._rate_limit = _orig
    assert len(calls) == 1, "le verrou d'activation doit sérialiser (budget 1 = 1 émission)"

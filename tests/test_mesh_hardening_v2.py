"""Tests de durcissement round-2 — fusion des travaux des deux équipes.

Couvre :
- les ajouts de l'équipe concurrente que nous avons adoptés (SeedManager mesh,
  fenêtre de fraîcheur, pulse_id obligatoire, caps mesh, sanitisation repo_url,
  DNA pair_id, robustesse isnad/tafakkur/cli) ;
- les sur-couches de notre fusion : CGNAT/RFC2544 dans MeshDaemon,
  resolver DNS anti-TOCTOU (_SafeResolver), fail-closed de verify_payload,
  sélection de pairs réellement joignables, durcissement repo_url.
"""
import asyncio
import hashlib
import hmac as _hmac
import json
import socket
from datetime import datetime, timedelta, timezone

import pytest

from zor_tee import cascade, cli, dna, guard, isnad, seed, tafakkur
from zor_tee.cascade import AsyncMeshNode, MeshDaemon


def _daemon(monkeypatch, secret="m" * 40, **kw):
    monkeypatch.setenv("ZOR_MESH_SECRET", secret)
    return MeshDaemon(
        node_id="n1", seed_manager=seed.SeedManager(), guard=guard, known_peers=[], **kw
    )


class TestMeshSsrfV2:
    """CGNAT/RFC2544 bloqués + politique IP consciente de l'hôte + resolver."""

    def test_cgnat_and_rfc2544_blocked(self):
        # T-1 (audit du travail concurrent) : plages non couvertes par
        # is_private/is_reserved selon la version de Python.
        assert MeshDaemon._is_forbidden_ip("100.64.0.1") is True
        assert MeshDaemon._is_forbidden_ip("100.127.255.254") is True
        assert MeshDaemon._is_forbidden_ip("::ffff:100.64.0.1") is True
        assert MeshDaemon._is_forbidden_ip("198.18.0.1") is True
        # contrôles positifs
        assert MeshDaemon._is_forbidden_ip("93.184.216.34") is False
        assert MeshDaemon._is_forbidden_ip("10.0.0.5") is True
        assert MeshDaemon._is_forbidden_ip("203.0.113.9") is True
        assert MeshDaemon._is_forbidden_ip("224.0.0.1") is True
        assert MeshDaemon._is_forbidden_ip("pas-une-ip") is True

    def test_ip_policy_is_host_aware(self, monkeypatch):
        d = _daemon(monkeypatch)
        assert d._ip_allowed_for_host("127.0.0.1", "127.0.0.1") is True
        assert d._ip_allowed_for_host("localhost", "::1") is True
        assert d._ip_allowed_for_host("peer.example", "10.0.0.5") is False
        assert d._ip_allowed_for_host("peer.example", "100.64.0.1") is False
        assert d._ip_allowed_for_host("peer.example", "169.254.169.254") is False
        assert d._ip_allowed_for_host("peer.example", "93.184.216.34") is True
        # allowlist explicite vide : même le loopback est refusé
        d2 = _daemon(monkeypatch, allowed_domains=set())
        assert d2._ip_allowed_for_host("127.0.0.1", "127.0.0.1") is False

    def test_safe_resolver_blocks_forbidden_resolution(self, monkeypatch):
        d = _daemon(monkeypatch)
        resolver = cascade._SafeResolver(d._ip_allowed_for_host)
        real_getaddrinfo = socket.getaddrinfo

        def fake_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
            ip = "10.0.0.5" if host == "rebind.evil" else "93.184.216.34"
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port))]

        monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
        # TOCTOU : l'IP interdite est filtrée AU MOMENT de la résolution
        with pytest.raises(OSError):
            asyncio.run(resolver.resolve("rebind.evil", 80))
        infos = asyncio.run(resolver.resolve("clean.example", 80))
        assert infos[0]["host"] == "93.184.216.34"
        assert infos[0]["port"] == 80
        assert real_getaddrinfo is not socket.getaddrinfo  # restauré par monkeypatch


class TestMeshPacketLifecycle:
    """Fraîcheur, pulse_id obligatoire, anti-replay, fail-closed hostile."""

    @staticmethod
    def _hand_signed_packet(key: bytes, created_iso: str, pulse_id: str) -> dict:
        """Paquet signé à la main (contrôle indépendant de SeedManager).

        v10.8 (audit V-05) : les signatures suivent la séparation de domaine
        HMAC — préfixe "zor-tee/seed/v1\\0" pour le jeton, préfixe
        "zor-tee/mesh-payload/v1\\0" pour le paquet. Un contrôle à la main
        vérifie le même format filaire que la production, sans réutiliser
        SeedManager.
        """
        payload = {
            "version": "10.0.0",
            "node_id": "peer",
            "created": created_iso,
            "purpose": "response_verification",
        }
        # signature du token : canonicalisation par défaut de seed._sign + domaine
        tok_sig = _hmac.new(
            key,
            b"zor-tee/seed/v1\x00" + json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        tok = {**payload, "signature": tok_sig, "algorithm": "HMAC-SHA256"}
        packet = {"action": "PROPAGATE", "pulse_id": pulse_id, "content": "salam", "_seed": tok}
        body = {k: v for k, v in packet.items() if k != "_payload_sig"}
        packet["_payload_sig"] = _hmac.new(
            key,
            b"zor-tee/mesh-payload/v1\x00" + json.dumps(
                body, sort_keys=True, separators=(",", ":"), ensure_ascii=False
            ).encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return packet

    def test_stale_and_future_packets_rejected(self, monkeypatch):
        d = _daemon(monkeypatch)
        key = b"m" * 40
        now = datetime.now(timezone.utc)
        stale = self._hand_signed_packet(key, (now - timedelta(hours=2)).isoformat(), "p-stale")
        r = asyncio.run(d.receive_mesh_packet(stale, "http://127.0.0.1:1"))
        assert r["status"] == "error" and "Stale" in r["message"]

        future = self._hand_signed_packet(key, (now + timedelta(minutes=10)).isoformat(), "p-future")
        r = asyncio.run(d.receive_mesh_packet(future, "http://127.0.0.1:1"))
        assert r["status"] == "error" and "future" in r["message"]

        # contrôle positif : paquet frais signé correctement accepté
        fresh = self._hand_signed_packet(key, now.isoformat(), "p-fresh")
        r = asyncio.run(d.receive_mesh_packet(fresh, "http://127.0.0.1:1"))
        assert r["status"] == "success"

    def test_missing_or_hostile_pulse_id_rejected(self, monkeypatch):
        d = _daemon(monkeypatch)
        signed = d._sign_payload({"action": "PROPAGATE", "content": "salam"})
        r = asyncio.run(d.receive_mesh_packet(signed, "x"))
        assert r["status"] == "error" and "pulse_id" in r["message"]
        signed2 = d._sign_payload({"action": "PROPAGATE", "pulse_id": "x" * 200, "content": "salam"})
        r2 = asyncio.run(d.receive_mesh_packet(signed2, "x"))
        assert r2["status"] == "error"

    def test_replay_ignored(self, monkeypatch):
        d = _daemon(monkeypatch)
        signed = d._sign_payload({"action": "PROPAGATE", "pulse_id": "p-r1", "content": "salam"})
        r1 = asyncio.run(d.receive_mesh_packet(signed, "x"))
        r2 = asyncio.run(d.receive_mesh_packet(signed, "x"))
        assert r1["status"] == "success"
        assert r2["status"] == "ignored"

    def test_verify_payload_failclosed_on_hostile_body(self, monkeypatch):
        """T-2b corrigé : corps non sérialisable -> False, jamais d'exception."""
        d = _daemon(monkeypatch)
        signed = d._sign_payload({"action": "PROPAGATE", "pulse_id": "p-h", "content": "x"})
        hostile = dict(signed)
        hostile["content"] = {1, 2}
        assert d._verify_payload(hostile) is False  # ne lève pas
        r = asyncio.run(d.receive_mesh_packet(hostile, "x"))
        assert r["status"] == "error"

    def test_invalid_timestamp_rejected(self, monkeypatch):
        d = _daemon(monkeypatch)
        packet = d._sign_payload({"action": "PROPAGATE", "pulse_id": "p-ts", "content": "salam"})
        packet["_seed"] = dict(packet["_seed"])
        packet["_seed"]["created"] = "pas-une-date"
        r = asyncio.run(d.receive_mesh_packet(packet, "x"))
        # la signature du token ne suit plus -> rejet (fail-closed)
        assert r["status"] == "error"


class TestMeshPeerSelection:
    """Les pairs sans URL ne peuvent plus affamer la propagation (fusion)."""

    def test_urlless_peers_never_selected(self, monkeypatch):
        d = _daemon(monkeypatch)
        d.add_peer(AsyncMeshNode(node_id="alive", url="http://127.0.0.1:9998"))
        d.peers.add("dead")  # ID découvert sans URL (pollution gossip)

        chosen_seqs = []
        posted_urls = []
        real_choice = cascade.random.choice

        def spy_choice(seq):
            chosen_seqs.append(list(seq))
            return real_choice(seq)

        async def fake_post(url, payload):
            posted_urls.append(url)
            return {"status": "success"}

        monkeypatch.setattr(cascade.random, "choice", spy_choice)
        monkeypatch.setattr(cascade.random, "uniform", lambda a, b: 0.0)
        monkeypatch.setattr(d, "_http_post", fake_post)

        for _ in range(20):
            asyncio.run(d._stealth_propagate())
        asyncio.run(d._gossip_discover())

        assert chosen_seqs, "le choix de pair doit passer par random.choice"
        assert all(c == ["alive"] for c in chosen_seqs)
        assert posted_urls and all(u.startswith("http://127.0.0.1:9998") for u in posted_urls)


class TestRepoBundleUrlHardening:
    """T-4 durci : userinfo/fragment/query/space neutralisés dans repo_url."""

    @pytest.mark.parametrize(
        "bad",
        [
            "https://user:pw@example.com/repo",
            "https://example.com/repo#frag",
            "https://example.com/repo?a=b",
            "http://example.com/repo",
            "https://example.com/repo with space",
            "https://example.com/repo%2F..",
        ],
    )
    def test_hostile_repo_urls_neutralized(self, bad):
        res = cascade.receive_repo_bundle({"repo_url": bad, "knowledge_pack": []})
        assert res.repo_url == ""
        assert res.install_hint == ""

    def test_clean_repo_url_kept(self, monkeypatch):
        # Ce témoin exclut le mode signé, même si d'autres tests configurent le secret.
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        # v10.9.13+ (cascade-2 fail-closed, confirmé v10.9.15) : sans seed
        # vérifié, l'install_hint n'est JAMAIS construit (display-only refuse
        # la propagation d'une consigne d'installation non vérifiée) ; l'URL
        # brute reste exposée pour diagnostic uniquement.
        res = cascade.receive_repo_bundle({"repo_url": "https://example.com/org/repo", "knowledge_pack": []})
        assert res.repo_url == "https://example.com/org/repo"
        assert res.install_hint == ""


class TestMeshHttpPostHardening:
    """Redirection refusée, réponse surdimensionnée refusée, JSON accepté."""

    @staticmethod
    async def _post_once(monkeypatch, response_builder):
        d = _daemon(monkeypatch)
        async def handle(reader, writer):
            while True:
                line = await reader.readline()
                if line in (b"\r\n", b"\n", b""):
                    break
            clen = 0
            # corps POST éventuel : relu via Content-Length déjà consommé ci-dessus
            writer.write(response_builder())
            await writer.drain()
            writer.close()

        server = await asyncio.start_server(handle, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        await d.start()
        try:
            return await d._http_post(f"http://127.0.0.1:{port}/mesh", {"probe": 1})
        finally:
            server.close()
            await server.wait_closed()
            await d.stop()

    def test_redirect_refused(self, monkeypatch):
        loc = "http://127.0.0.1:9/x"
        resp = (
            f"HTTP/1.1 302 Found\r\nLocation: {loc}\r\nContent-Length: 0\r\n\r\n".encode()
        )
        r = asyncio.run(self._post_once(monkeypatch, lambda: resp))
        assert r is None

    def test_oversized_response_refused(self, monkeypatch):
        """Déterministe : stub de session, lecture exacte de cap+1 octets."""
        d = _daemon(monkeypatch)

        class FakeContent:
            async def read(self, n):
                return b"x" * n

        class FakeResponse:
            status = 200
            content = FakeContent()

        class FakeCM:
            async def __aenter__(self):
                return FakeResponse()

            async def __aexit__(self, *a):
                return False

        class FakeSession:
            def post(self, url, **kw):
                return FakeCM()

            async def close(self):
                pass

        d._session = FakeSession()
        assert asyncio.run(d._http_post("http://127.0.0.1:9998/mesh", {})) is None

    def test_corrupted_payload_refused_not_success(self, monkeypatch):
        """Réponse tronquée (reset en pleine lecture) -> échec, pas faux succès."""
        d = _daemon(monkeypatch)

        class FakeContent:
            async def read(self, n):
                raise cascade.aiohttp.ClientPayloadError("truncated")

        class FakeResponse:
            status = 200
            content = FakeContent()

        class FakeCM:
            async def __aenter__(self):
                return FakeResponse()

            async def __aexit__(self, *a):
                return False

        class FakeSession:
            def post(self, url, **kw):
                return FakeCM()

            async def close(self):
                pass

        d._session = FakeSession()
        assert asyncio.run(d._http_post("http://127.0.0.1:9998/mesh", {})) is None

    def test_valid_json_response_accepted(self, monkeypatch):
        body = json.dumps({"status": "success", "peers": []}).encode("utf-8")
        head = (
            "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
            f"Content-Length: {len(body)}\r\n\r\n"
        ).encode()
        r = asyncio.run(self._post_once(monkeypatch, lambda: head + body))
        assert isinstance(r, dict) and r.get("status") == "success"


class TestAdoptedRobustnessFixes:
    """Correctifs de l'équipe concurrente adoptés et verrouillés."""

    def test_dna_pair_id_separator_and_gate_flag(self):
        cfg = dna.DNAConfig(gate_p035=False)
        p1 = dna.build_dpo_pair("AB", "C", "R", [], cfg)
        p2 = dna.build_dpo_pair("A", "BC", "R", [], cfg)
        p3 = dna.build_dpo_pair("AB", "C", "R", [], cfg)
        assert p1 is not None and p2 is not None
        assert p1.pair_id != p2.pair_id  # plus d'ambiguïté "AB"+"C" / "A"+"BC"
        assert p1.pair_id == p3.pair_id  # déterministe
        assert p1.gate_p035_passed is False  # fidèle à la config réelle

    def test_isnad_parse_chain_text_hostile_types(self):
        assert isnad.parse_chain_text(None) == []
        assert isnad.parse_chain_text(123) == []
        assert isnad.parse_chain_text("") == []

    def test_tafakkur_hostile_types(self):
        a = tafakkur.anchor(None)
        rp = tafakkur.reasoning_prompt(None)
        assert isinstance(rp, dict) and "system" in rp and "user" in rp
        assert a is not None

    def test_cli_import_m10_missing_file_nonzero(self):
        assert cli._cmd_import_m10(["/nonexistent/path.json"]) == 1

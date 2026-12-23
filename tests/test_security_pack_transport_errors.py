import http.client
import socket

from zor_tee import hifz


def test_pack_transport_protocol_failure_is_structured(tmp_path, monkeypatch):
    monkeypatch.setattr(hifz, '_pack_url_allowed', lambda _: (True, ''))

    def fail(*args, **kwargs):
        raise http.client.HTTPException('fixture protocol error')

    monkeypatch.setattr(hifz, '_fetch_pack_pinned', fail)
    store = hifz.HifzStore(str(tmp_path / 'store.json'))
    result = store.install_pack('https://example.invalid/pack.json')
    assert result['installed'] == 0 and result['error']
    assert not (tmp_path / 'store.json').exists()


def test_empty_url_credentials_are_rejected_before_dns(monkeypatch):
    def never(*args, **kwargs):
        raise AssertionError('credentials must be rejected before DNS')
    monkeypatch.setattr(socket, 'getaddrinfo', never)
    allowed, _, pinned = hifz._resolve_pack_ip('https://@example.invalid/pack.json')
    assert not allowed and pinned is None


def test_malformed_dns_address_refuses_entire_resolution(monkeypatch):
    monkeypatch.delenv('ZOR_PACK_HOSTS', raising=False)
    monkeypatch.delenv('ZOR_ALLOW_PRIVATE_PACK_HOSTS', raising=False)
    monkeypatch.setattr(socket, 'getaddrinfo', lambda *a, **kw: [
        (socket.AF_INET, socket.SOCK_STREAM, 0, '', ('invalid-fixture', 443)),
        (socket.AF_INET, socket.SOCK_STREAM, 0, '', ('8.8.8.8', 443)),
    ])
    ok, _, ip = hifz._resolve_pack_ip('https://example.invalid/')
    assert not ok and ip is None

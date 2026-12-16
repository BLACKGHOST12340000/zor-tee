"""Local envelope boundary; no transport, data import or real credentials."""
import pytest
from zor_tee import cascade

KEY = "local-fixture-only-no-real-credential" * 2


@pytest.mark.parametrize("configured_by_env", [False, True])
def test_configured_receiver_requires_metadata_authentication(monkeypatch, configured_by_env):
    if configured_by_env:
        monkeypatch.setenv("ZOR_HMAC_SECRET", KEY)
        kwargs = {}
    else:
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        kwargs = {"secret": KEY}
    valid = cascade.build_repo_bundle(secret=KEY, knowledge_records=[])
    result = cascade.receive_repo_bundle(valid, **kwargs)
    assert result.accepted and result.verified_seed
    unsigned = valid.to_dict()
    unsigned["bundle_sig"] = None
    refused = cascade.receive_repo_bundle(unsigned, **kwargs)
    assert not refused.accepted
    assert refused.reason == "bundle_signature_missing" and not refused.install_hint


def test_unconfigured_diagnostic_is_not_an_authenticated_install(monkeypatch):
    monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
    result = cascade.receive_repo_bundle(cascade.build_repo_bundle(knowledge_records=[]))
    assert result.accepted and not result.verified_seed and not result.install_hint

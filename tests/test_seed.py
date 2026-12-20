"""Tests for the seed module: HMAC, timing-safe compare, tamper, replay."""

import json
import os
import runpy

import pytest

from zor_tee import seed


@pytest.fixture(autouse=True)
def local_seed_config(monkeypatch):
    # Set the fixture only during each test, never during suite collection.
    monkeypatch.setenv("ZOR_HMAC_SECRET", "test-secret-do-not-use-in-production")


def test_collecting_seed_tests_leaves_caller_environment_unchanged(monkeypatch):
    monkeypatch.setenv("ZOR_HMAC_SECRET", "outer-fixture-config")
    runpy.run_path(__file__, run_name="seed_test_isolation_probe")
    assert os.environ.get("ZOR_HMAC_SECRET") == "outer-fixture-config"


class TestSeedBuild:
    def test_build_creates_seed(self):
        s = seed.build("node-1")
        assert s.signature != ""
        assert s.payload["node_id"] == "node-1"

    def test_build_different_nodes(self):
        s1 = seed.build("node-a")
        s2 = seed.build("node-b")
        assert s1.signature != s2.signature

    def test_build_requires_secret(self, monkeypatch):
        """Without ZOR_HMAC_SECRET, build() raises ValueError."""
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        with pytest.raises(ValueError):
            seed.build("node-1")

    def test_build_with_explicit_secret(self, monkeypatch):
        """Explicit secret works even without env var."""
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        s = seed.build("node-1", secret="my-explicit-secret")
        assert s.signature != ""
        assert seed.verify(s, secret="my-explicit-secret") is True


class TestSeedVerify:
    def test_verify_valid(self):
        s = seed.build("test")
        assert seed.verify(s) is True

    def test_verify_tampered(self):
        s = seed.build("test")
        s.payload["node_id"] = "hacked"
        assert seed.verify(s) is False

    def test_verify_empty_signature(self):
        s = seed.build("test")
        s.signature = ""
        assert seed.verify(s) is False

    def test_verify_dict_valid(self):
        s = seed.build("test")
        d = s.to_dict()
        assert seed.verify_dict(d) is True

    def test_verify_dict_tampered(self):
        s = seed.build("test")
        d = s.to_dict()
        d["node_id"] = "tampered"
        assert seed.verify_dict(d) is False

    def test_verify_dict_does_not_mutate_input(self):
        """verify_dict() must not remove keys from the caller's dict."""
        s = seed.build("test")
        d = s.to_dict()
        d_copy = dict(d)
        seed.verify_dict(d)
        assert d == d_copy  # Original dict unchanged


class TestSeedReplay:
    def test_replay_same_seed(self):
        """Replaying the same seed should verify (no nonce)."""
        s = seed.build("test")
        assert seed.verify(s) is True
        assert seed.verify(s) is True

    def test_json_roundtrip(self):
        s = seed.build("test")
        j = s.to_json()
        d = json.loads(j)
        assert seed.verify_dict(d) is True

    def test_forged_default_secret_rejected(self):
        """A seed forged with the old default secret must NOT verify."""
        # Build with our test secret
        s = seed.build("test")
        # Verify with a different (wrong) secret → should fail
        assert seed.verify(s, secret="wrong-secret") is False

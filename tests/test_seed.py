"""Tests for the seed module: HMAC, timing-safe compare, tamper, replay."""

import json
import pytest
from zor_tee import seed


class TestSeedBuild:
    def test_build_creates_seed(self):
        s = seed.build("node-1")
        assert s.signature != ""
        assert s.payload["node_id"] == "node-1"

    def test_build_different_nodes(self):
        s1 = seed.build("node-a")
        s2 = seed.build("node-b")
        assert s1.signature != s2.signature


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
"""Axiome outcomes and refusal redaction via the Python and CLI contracts."""
import json
from types import SimpleNamespace

import pytest

from zor_tee import axiome, cli, guard


@pytest.fixture(autouse=True)
def clean_cache(monkeypatch):
    monkeypatch.setattr(axiome, "_PRESENTATION_CACHE", {})


@pytest.mark.parametrize("topic", ["", " ", "des", "les pour des", "cartographie ferroviaire",
                                  "cartographie des transports municipaux"])
def test_no_scene_is_not_a_pass_and_does_not_call_guard(topic, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("no scene existed to check")
    monkeypatch.setattr(guard, "check", unexpected)
    report = axiome.Axiome().presentation(topic)
    assert report["scenes"] == []
    assert report["guard_status"] == "no_scenes"
    assert report["guard_enabled"] is True
    assert report["guard_checked"] == report["guard_refused"] == 0
    assert not report["all_guard_passed"]
    assert report["core_verified"]


def test_disabled_guard_is_not_a_pass_and_does_not_call_guard(monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Guard was explicitly disabled")
    monkeypatch.setattr(guard, "check", unexpected)
    report = axiome.Axiome().presentation("lumière", with_guard=False)
    assert report["scenes"] and report["scenes"][0]["traduction"]
    assert all(s["guard_status"] == "disabled" and "guard_allowed" not in s for s in report["scenes"])
    assert report["guard_status"] == "disabled"
    assert report["guard_enabled"] is False
    assert report["guard_checked"] == report["guard_refused"] == 0
    assert not report["all_guard_passed"]


def test_full_default_and_empty_text_never_share_cached_result():
    module = axiome.Axiome()
    assert module.presentation()["guard_status"] == "passed"
    assert module.presentation("")["guard_status"] == "no_scenes"
    assert module.presentation()["guard_checked"] > 0
    assert module.presentation("")["guard_checked"] == 0


def test_nominal_known_topic_keeps_only_checked_results():
    report = axiome.Axiome().presentation("lumière")
    assert report["guard_status"] == "passed"
    assert report["all_guard_passed"]
    assert report["guard_checked"] == len(report["scenes"]) > 0
    assert report["guard_refused"] == 0
    assert all(s["guard_allowed"] and s["arabe"] and s["traduction"] for s in report["scenes"])


def test_api_redacts_prelude_and_refused_scenes(monkeypatch):
    def refuse(text, *, query):
        return SimpleNamespace(allowed=False, reasons=["P-080: " + text])
    monkeypatch.setattr(guard, "check", refuse)

    prelude = axiome.session_prelude()
    assert prelude["guard_status"] == "refused"
    assert not prelude["ouverture"]["guard_allowed"]
    assert prelude["ouverture"]["arabe"] is None
    assert prelude["ouverture"]["traduction"] is None

    report = axiome.Axiome().presentation("lumière")
    assert report["guard_status"] == "refused" and not report["all_guard_passed"]
    assert report["scenes"]
    assert report["guard_checked"] == report["guard_refused"] == len(report["scenes"])
    for scene in report["scenes"]:
        assert not scene["guard_allowed"]
        assert scene["guard_reasons"] == ["P-080"]
        assert set(scene).isdisjoint({"traduction", "arabe", "imagerie", "sujet", "attributs"})


@pytest.mark.parametrize("refusal", ["prelude", "presentation", "both"])
def test_cli_outputs_no_content_on_refusal(refusal, monkeypatch, capsys):
    real = guard.check

    def maybe_refuse(text, *, query):
        stage = "prelude" if query == "prélude axiome" else "presentation"
        if refusal in (stage, "both"):
            return SimpleNamespace(allowed=False, reasons=["P-080: " + text])
        return real(text, query=query)

    monkeypatch.setattr(guard, "check", maybe_refuse)
    assert cli._cmd_axiome(["--sujet", "lumière"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "refused"
    assert out["prelude"]["guard_status"] == ("passed" if refusal == "presentation" else "refused")
    assert out["prelude"]["ouverture"]["arabe"] is None
    assert out["prelude"]["ouverture"]["traduction"] is None
    assert out["presentation"]["scenes"] == []
    assert not out["presentation"]["all_guard_passed"]


def test_cli_no_scenes_is_explicit_without_failing_an_ordinary_search(capsys):
    assert cli._cmd_axiome(["--sujet", "des"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == out["presentation"]["guard_status"] == "no_scenes"
    assert out["prelude"]["guard_status"] == "passed"
    assert out["presentation"]["scenes"] == []
    assert not out["presentation"]["all_guard_passed"]

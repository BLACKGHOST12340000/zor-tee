"""Functional regressions; all delivery callbacks are local fakes."""
import subprocess

import pytest

from zor_tee import cascade, diffuse, universal


def test_universal_preview_does_not_activate_diffuse(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setenv("ZOR_DIFFUSE", "1")
    monkeypatch.setattr(diffuse, "activate", lambda *a, **k: calls.append("activate"))
    monkeypatch.setattr(universal.subprocess, "run",
                        lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, "3 passed", ""))
    result = universal.run(state_path=str(tmp_path / "state.json"), reset=True)
    stage = next(step for step in result["steps"] if step["id"] == "broadcast")
    assert stage["status"] == "ok"
    assert "local announcement preview" in (tmp_path / "state.json").read_text()
    assert calls == []
    assert not (tmp_path / "outbox").exists()


def _node(node_id, *neighbors):
    return cascade.MeshNode(node_id=node_id, neighbors=list(neighbors))


def test_repeated_neighbors_do_not_consume_breadth():
    registry = {"a": _node("a", "b", "b", "c"), "b": _node("b"), "c": _node("c")}
    cfg = cascade.PropagationConfig(max_breadth=2, max_ttl=1)
    assert cascade.propagate_mesh(["a"], registry, cfg).nodes_touched == ["b", "c"]
    graph = {"a": ["b", "b", "c"]}
    assert cascade.propagate_chain_mesh(["a"], lambda n: graph.get(n, []), cfg).nodes_touched == ["b", "c"]


def test_cooldown_does_not_permanently_saturate_source(monkeypatch):
    registry = {"a": _node("a", "b"), "b": _node("b")}
    registry["b"].last_propagation = 10
    cfg = cascade.PropagationConfig(min_interval=2, max_ttl=1)
    monkeypatch.setattr(cascade.time, "monotonic", lambda: 11)
    assert cascade.propagate_mesh(["a"], registry, cfg).propagated == 0
    assert registry["a"].state is cascade.NodeState.IDLE
    monkeypatch.setattr(cascade.time, "monotonic", lambda: 13)
    assert cascade.propagate_mesh(["a"], registry, cfg).nodes_touched == ["b"]


@pytest.mark.parametrize("ttl,expected", [(None, ["b"]), (2, ["b", "c"]), (0, [])])
def test_chain_uses_config_ttl_unless_explicit(ttl, expected):
    graph = {"a": ["b"], "b": ["c"], "c": ["d"]}
    cfg = cascade.PropagationConfig(max_ttl=1)
    result = cascade.propagate_chain_mesh(["a"], lambda n: graph.get(n, []), cfg, max_ttl=ttl)
    assert result.nodes_touched == expected


def test_invitation_contains_public_link_and_marks_relay_optional(monkeypatch, tmp_path):
    monkeypatch.setenv("ZOR_DIFFUSE_REPO_URL", "https://example.invalid/project")
    payload = diffuse.compose(str(tmp_path)).payload
    assert payload["repo_url"] == "https://example.invalid/project"
    assert payload["repo_url"] in payload["invitation"]
    assert "Aucun relais n'est requis" in payload["invitation"]

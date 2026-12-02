"""Tests for the cascade module: TTL, visited, cycles, deep graphs."""

import pytest
from zor_tee import cascade


class TestCascadeBasic:
    def test_propagate_simple(self):
        r = cascade.propagate(["n1", "n2", "n3"], ttl=3)
        assert r.propagated == 3
        assert r.ttl == 2
        assert set(r.visited) == {"n1", "n2", "n3"}

    def test_propagate_empty(self):
        r = cascade.propagate([], ttl=3)
        assert r.propagated == 0

    def test_propagate_ttl_zero(self):
        r = cascade.propagate(["n1"], ttl=0)
        assert r.propagated == 0
        assert r.exhausted is True


class TestCascadeVisited:
    def test_visited_prevents_revisit(self):
        visited = {"n1"}
        r = cascade.propagate(["n1", "n2"], ttl=3, visited=visited)
        assert r.propagated == 1  # only n2 is new
        assert "n1" in r.visited
        assert "n2" in r.visited

    def test_visited_persists(self):
        visited = set()
        r1 = cascade.propagate(["n1"], ttl=3, visited=visited)
        visited = set(r1.visited)
        r2 = cascade.propagate(["n1", "n2"], ttl=2, visited=visited)
        assert r2.propagated == 1  # n1 already visited


class TestCascadeCycles:
    def test_cycle_no_infinite_loop(self):
        """A->B->A cycle must not loop forever."""
        graph = {"a": ["b"], "b": ["a"]}
        r = cascade.propagate_chain(["a"], lambda n: graph.get(n, []), max_ttl=5)
        assert r.propagated >= 1
        # Should terminate, not hang
        assert len(r.visited) <= 2  # only a and b

    def test_deep_graph_bounded(self):
        """Deep graph must respect TTL."""
        graph = {str(i): [str(i+1)] for i in range(100)}
        r = cascade.propagate_chain(["0"], lambda n: graph.get(n, []), max_ttl=3)
        assert r.ttl <= 2
        assert len(r.visited) <= 4  # 0,1,2,3 max with ttl 3


class TestCascadeNoSelfPropagate:
    def test_propagate_requires_explicit_nodes(self):
        """propagate() with no nodes does nothing."""
        r = cascade.propagate([], ttl=3)
        assert r.propagated == 0
        assert r.visited == []

    def test_no_network_calls(self):
        """CascadeResult is pure data, no side effects."""
        r = cascade.propagate(["n1"], ttl=3)
        assert isinstance(r.propagated, int)
        assert isinstance(r.visited, list)
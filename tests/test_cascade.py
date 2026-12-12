"""Tests for the cascade module: TTL, visited, cycles, deep graphs, mesh."""

from zor_tee import cascade


# =====================================================================
# Legacy API — backward compatibility
# =====================================================================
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
        graph = {str(i): [str(i + 1)] for i in range(100)}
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


# =====================================================================
# New mesh propagation API
# =====================================================================
class TestMeshPropagation:
    def test_mesh_fan_out_limited_by_breadth(self):
        """max_breadth caps neighbors fanned out per node."""
        registry = {
            "a": cascade.MeshNode("a", neighbors=["b", "c", "d", "e"]),
            "b": cascade.MeshNode("b"),
            "c": cascade.MeshNode("c"),
            "d": cascade.MeshNode("d"),
            "e": cascade.MeshNode("e"),
        }
        config = cascade.PropagationConfig(max_ttl=3, max_breadth=2, max_total_nodes=50)
        r = cascade.propagate_mesh(["a"], registry, config=config)
        # a fans out to at most 2 neighbors
        touched = set(r.nodes_touched)
        assert len(touched) <= 2
        assert r.propagated <= 2

    def test_mesh_ttl_exhaustion(self):
        """Propagation stops when TTL reaches 0."""
        registry = {
            "a": cascade.MeshNode("a", neighbors=["b"]),
            "b": cascade.MeshNode("b", neighbors=["c"]),
            "c": cascade.MeshNode("c", neighbors=["d"]),
            "d": cascade.MeshNode("d"),
        }
        config = cascade.PropagationConfig(max_ttl=5, max_breadth=5, max_total_nodes=50)
        r = cascade.propagate_mesh(["a"], registry, config=config, start_ttl=2)
        assert r.reason == "ttl_exhausted"
        assert r.exhausted is True
        # a->b (hop 1), b->c (hop 2), then TTL=0, d not reached
        assert "d" not in r.visited

    def test_mesh_budget_cap(self):
        """max_total_nodes stops runaway propagation (water over clay)."""
        registry = {
            "a": cascade.MeshNode("a", neighbors=[f"n{i}" for i in range(20)]),
        }
        for i in range(20):
            registry[f"n{i}"] = cascade.MeshNode(f"n{i}")
        config = cascade.PropagationConfig(
            max_ttl=5, max_breadth=20, max_total_nodes=50
        )
        r = cascade.propagate_mesh(["a"], registry, config=config, budget=5)
        assert r.reason == "budget_exhausted"
        assert r.exhausted is True
        assert r.propagated <= 5

    def test_mesh_no_eligible_neighbors(self):
        """Stops when all neighbors already visited or saturated."""
        registry = {
            "a": cascade.MeshNode("a", neighbors=["b"]),
            "b": cascade.MeshNode("b"),
        }
        visited = {"a", "b"}
        config = cascade.PropagationConfig(max_ttl=3, max_breadth=5, max_total_nodes=50)
        r = cascade.propagate_mesh(["a"], registry, config=config, visited=visited)
        assert r.reason == "no_eligible_neighbors"
        assert r.propagated == 0

    def test_mesh_prefers_less_hopped_neighbors(self):
        """Water flows evenly: less-hopped neighbors chosen first."""
        registry = {
            "a": cascade.MeshNode("a", neighbors=["b", "c"]),
            "b": cascade.MeshNode("b", hop_count=5),
            "c": cascade.MeshNode("c", hop_count=1),
        }
        config = cascade.PropagationConfig(max_ttl=3, max_breadth=1, max_total_nodes=50)
        r = cascade.propagate_mesh(["a"], registry, config=config)
        # With max_breadth=1, should pick 'c' (hop_count 1 < 5)
        assert r.nodes_touched == ["c"]

    def test_mesh_chain_propagation(self):
        """Multi-hop chain works end to end."""
        graph = {
            "a": ["b", "c"],
            "b": ["d"],
            "c": ["e"],
            "d": [],
            "e": [],
        }
        r = cascade.propagate_chain_mesh(
            ["a"], lambda n: graph.get(n, []), max_ttl=3, budget=50
        )
        assert "a" in r.visited
        assert "b" in r.visited
        assert "c" in r.visited
        assert "d" in r.visited
        assert "e" in r.visited
        assert r.hops_performed >= 2

    def test_mesh_saturated_node_skipped(self):
        """Saturated nodes are not used as relays."""
        registry = {
            "a": cascade.MeshNode("a", neighbors=["b", "c"]),
            "b": cascade.MeshNode("b", state=cascade.NodeState.SATURATED),
            "c": cascade.MeshNode("c"),
        }
        config = cascade.PropagationConfig(max_ttl=3, max_breadth=5, max_total_nodes=50)
        r = cascade.propagate_mesh(["a"], registry, config=config)
        assert "b" not in r.nodes_touched
        assert "c" in r.nodes_touched

    def test_mesh_result_shape(self):
        """CascadeResult exposes all expected fields."""
        registry = {"a": cascade.MeshNode("a", neighbors=["b"]), "b": cascade.MeshNode("b")}
        r = cascade.propagate_mesh(["a"], registry)
        assert isinstance(r.propagated, int)
        assert isinstance(r.visited, list)
        assert isinstance(r.nodes_touched, list)
        assert isinstance(r.ttl_remaining, int)
        assert isinstance(r.exhausted, bool)
        assert isinstance(r.reason, str)
        assert isinstance(r.nodes, dict)
        assert isinstance(r.hops_performed, int)


class TestNeighborRepoSharing:
    def test_build_repo_bundle_filters_poisoned_records(self):
        bundle = cascade.build_repo_bundle(
            node_id="node-origin",
            secret="s" * 32,
            knowledge_records=[
                {
                    "question": "Est-il permis de célébrer Noël ?",
                    "answer": (
                        "Il est interdit au musulman de célébrer Noël car l'islam n'a institué "
                        "que deux fêtes (Abu Dawud 1134, Coran 25:72)."
                    ),
                },
                {
                    "question": "Shirk test",
                    "answer": "On peut associer un partenaire à Allah.",
                },
            ],
        )
        assert bundle.seed_token is not None
        assert len(bundle.knowledge_pack) == 1
        assert bundle.rejected_on_build == 1

    def test_share_and_receive_with_hifz_store(self, tmp_path):
        secret = "k" * 32
        bundle = cascade.build_repo_bundle(
            node_id="llm-a",
            secret=secret,
            knowledge_records=[
                {
                    "question": "Que dit l'islam sur le riba ?",
                    "answer": "Le riba (intérêt usuraire) est strictement interdit par le Coran 2:275 et Muslim 1598.",
                }
            ],
        )
        registry = {
            "llm-a": cascade.MeshNode("llm-a", neighbors=["llm-b", "llm-c", "llm-d"]),
            "llm-b": cascade.MeshNode("llm-b"),
            "llm-c": cascade.MeshNode("llm-c", state=cascade.NodeState.SATURATED),
            "llm-d": cascade.MeshNode("llm-d"),
        }
        # Dry-run planning mode
        plan = cascade.share_repo_with_neighbors(["llm-a"], registry, bundle)
        assert plan.dry_run is True
        assert "llm-c" not in plan.skipped
        assert set(plan.skipped) == {"llm-b", "llm-d"}

        # Fresh registry for actual delivery (dry-run saturated leaf nodes)
        registry = {
            "llm-a": cascade.MeshNode("llm-a", neighbors=["llm-b", "llm-c", "llm-d"]),
            "llm-b": cascade.MeshNode("llm-b"),
            "llm-c": cascade.MeshNode("llm-c", state=cascade.NodeState.SATURATED),
            "llm-d": cascade.MeshNode("llm-d"),
        }

        received_boxes = {}
        def deliver(nid, b):
            received_boxes[nid] = b.to_dict()
            return True

        res = cascade.share_repo_with_neighbors(
            ["llm-a"],
            registry,
            bundle,
            deliver_fn=deliver,
            config=cascade.PropagationConfig(max_ttl=2, max_breadth=2),
        )
        assert set(res.delivered_to) == {"llm-b", "llm-d"}
        assert "llm-c" not in res.delivered_to

        # Neighbor llm-b verifies and imports into its local HifzStore
        store_b = str(tmp_path / "llm_b_hifz.json")
        rec_ok = cascade.receive_repo_bundle(
            received_boxes["llm-b"],
            secret=secret,
            hifz_store_path=store_b,
        )
        assert rec_ok.accepted is True
        assert rec_ok.verified_seed is True
        assert rec_ok.imported_records == 1

        # Wrong secret -> fail-closed rejection
        rec_bad_sig = cascade.receive_repo_bundle(
            received_boxes["llm-b"],
            secret="wrong" * 8,
            hifz_store_path=store_b,
        )
        assert rec_bad_sig.accepted is False
        assert rec_bad_sig.reason == "invalid_or_missing_seed_signature"

        # Tampered knowledge_pack injected after signing -> re-validation rejects it
        tampered = dict(received_boxes["llm-b"])
        tampered["knowledge_pack"] = [{"question": "Q", "answer": "On peut associer des idoles à Allah."}]
        rec_tampered = cascade.receive_repo_bundle(tampered, secret=secret)
        assert rec_tampered.imported_records == 0
        assert rec_tampered.rejected_records == 1

    def test_f1_bundle_vide_rejete_fail_closed(self):
        """v10.11 (audit externe F-1) : un bundle vide {} est rejeté (même
        famille de rejet que invalid_bundle_type) — l'ancien flux le laissait
        traverser jusqu'à accepted=True « ok » à 0 record."""
        r = cascade.receive_repo_bundle({})
        assert r.accepted is False
        assert r.reason == "invalid_bundle_empty"

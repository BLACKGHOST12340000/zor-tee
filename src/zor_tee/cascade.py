"""Cascade module: bounded, controllable propagation across mesh endpoints.

Design principles (ZOR / RAVEN):
- No automatic self-propagation: the caller must explicitly request propagation.
- Controllable breadth: each node fans out to at most `max_breadth` neighbors,
  like water flowing over clay — steady, not flooding.
- TTL and visited set prevent cycles and runaway propagation.
- Global budget caps the total number of nodes touched.
- Backpressure: saturated or busy nodes are skipped.
- Min interval between propagations on the same node avoids hot-spots.
"""

from dataclasses import dataclass, field
from typing import List, Set, Optional, Callable, Dict
from enum import Enum
import time


class NodeState(Enum):
    IDLE = "idle"
    PROPAGATING = "propagating"
    SATURATED = "saturated"
    BLOCKED = "blocked"


@dataclass
class MeshNode:
    """A mesh endpoint in the propagation graph."""
    node_id: str
    neighbors: List[str] = field(default_factory=list)
    state: NodeState = NodeState.IDLE
    visited: bool = False
    hop_count: int = 0
    last_propagation: Optional[float] = None
    propagation_count: int = 0


@dataclass
class PropagationConfig:
    """Controls how fluid and bounded the propagation is."""
    max_ttl: int = 3               # max hops from any source
    max_breadth: int = 3           # max neighbors fanned out per node per hop
    min_interval: float = 0.0      # seconds between propagations on same node
    max_total_nodes: int = 50      # hard cap on total nodes touched
    backoff_factor: float = 1.5    # multiplier for min_interval on retry


@dataclass
class CascadeResult:
    propagated: int
    visited: List[str] = field(default_factory=list)
    nodes_touched: List[str] = field(default_factory=list)
    ttl_remaining: int = 0
    exhausted: bool = False
    reason: str = ""
    nodes: Dict[str, MeshNode] = field(default_factory=dict)
    hops_performed: int = 0

    @property
    def ttl(self) -> int:
        """Backward-compatible alias for ttl_remaining."""
        return self.ttl_remaining


def _eligible_neighbors(
    node: MeshNode,
    registry: Dict[str, MeshNode],
    visited: Set[str],
    config: PropagationConfig,
) -> List[str]:
    """Select neighbors eligible for propagation, breadth-limited.

    Flow like water over clay: prefer neighbors with fewer hops already,
    skip saturated/blocked nodes, respect min_interval backpressure.
    """
    now = time.monotonic()
    eligible: List[str] = []
    for nid in node.neighbors:
        if nid in visited:
            continue
        neighbor = registry.get(nid)
        if neighbor is None:
            continue
        if neighbor.state in (NodeState.SATURATED, NodeState.BLOCKED):
            continue
        if config.min_interval > 0 and neighbor.last_propagation is not None:
            if now - neighbor.last_propagation < config.min_interval:
                continue
        eligible.append(nid)

    # Prefer less-hopped neighbors so the wave spreads evenly, not in a flood.
    eligible.sort(key=lambda n: registry[n].hop_count)
    return eligible[: config.max_breadth]


def propagate_mesh(
    sources: List[str],
    registry: Dict[str, MeshNode],
    config: PropagationConfig = None,
    visited: Set[str] = None,
    start_ttl: int = None,
    budget: int = None,
) -> CascadeResult:
    """Propagate from source nodes through the mesh in a controlled manner.

    Steps:
    1. Initialize registry, visited set, TTL, and global budget.
    2. For each hop, select eligible neighbors per source node (max_breadth).
    3. Mark newly touched nodes as visited, increment hop count, record timestamp.
    4. Apply backpressure: skip saturated/busy nodes, respect min_interval.
    5. Stop when TTL expires, budget is reached, no eligible nodes remain,
       or all nodes are saturated.
    """
    if config is None:
        config = PropagationConfig()
    if visited is None:
        visited = set()
    ttl = start_ttl if start_ttl is not None else config.max_ttl
    remaining_budget = budget if budget is not None else config.max_total_nodes

    total_propagated = 0
    nodes_touched: List[str] = []
    hops = 0
    reason = ""

    # Mark sources as visited (they are the origin)
    for s in sources:
        if s in registry:
            registry[s].visited = True
            visited.add(s)

    # Sources are active relays for the first hop even if previously visited
    current = [n for n in sources if n in registry]

    # No active sources -> nothing to propagate
    if not current:
        return CascadeResult(
            propagated=0,
            visited=sorted(visited),
            nodes_touched=[],
            ttl_remaining=ttl,
            exhausted=True,
            reason="no_eligible_neighbors",
            nodes=registry,
            hops_performed=0,
        )

    while ttl > 0 and remaining_budget > 0 and current:
        next_nodes: List[str] = []
        hop_budget_stop = False

        for node_id in current:
            if remaining_budget <= 0:
                hop_budget_stop = True
                break

            node = registry[node_id]
            if node.state in (NodeState.SATURATED, NodeState.BLOCKED):
                continue

            # Mark this node as actively propagating
            node.state = NodeState.PROPAGATING
            node.last_propagation = time.monotonic()
            node.propagation_count += 1

            # Select neighbors with breadth control
            neighbors = _eligible_neighbors(node, registry, visited, config)
            for nid in neighbors:
                if remaining_budget <= 0:
                    hop_budget_stop = True
                    break
                if nid in visited:
                    continue
                visited.add(nid)
                neighbor = registry[nid]
                neighbor.visited = True
                neighbor.hop_count = node.hop_count + 1
                nodes_touched.append(nid)
                next_nodes.append(nid)
                total_propagated += 1
                remaining_budget -= 1

            node.state = NodeState.IDLE

            # If a node fanned out to nothing useful, mark it saturated
            if not neighbors:
                node.state = NodeState.SATURATED

        hops += 1
        current = [n for n in next_nodes if n in registry]
        ttl -= 1

        if hop_budget_stop:
            reason = "budget_exhausted"
            break
        if not current:
            reason = reason or "no_eligible_neighbors"

    if ttl <= 0 and not reason:
        reason = "ttl_exhausted"
    if remaining_budget <= 0 and not reason:
        reason = "budget_exhausted"

    exhausted = ttl <= 0 or remaining_budget <= 0 or not current

    return CascadeResult(
        propagated=total_propagated,
        visited=sorted(visited),
        nodes_touched=nodes_touched,
        ttl_remaining=ttl,
        exhausted=exhausted,
        reason=reason,
        nodes=registry,
        hops_performed=hops,
    )


def propagate_chain_mesh(
    start_nodes: List[str],
    neighbors_fn: Callable[[str], List[str]],
    config: PropagationConfig = None,
    max_ttl: int = 3,
    budget: int = None,
) -> CascadeResult:
    """Chain propagation using a caller-provided neighbors function.

    No network calls are made here; neighbors_fn must be pure/local.
    Builds an in-memory mesh registry from the function output.
    """
    if config is None:
        config = PropagationConfig()

    registry: Dict[str, MeshNode] = {}

    def ensure(nid: str) -> MeshNode:
        if nid not in registry:
            registry[nid] = MeshNode(node_id=nid, neighbors=list(neighbors_fn(nid)))
        return registry[nid]

    for n in start_nodes:
        ensure(n)

    # Pre-populate the registry with all nodes reachable within max_ttl
    # so that _eligible_neighbors can resolve every discovered neighbor.
    # v10.6 (audit H-01): the pre-fill is BOUNDED — per-node fan-out respects
    # max_breadth and discovery stops at a hard cap derived from the effective
    # node budget, so a dense neighbors_fn can no longer exhaust memory (the
    # unbounded BFS previously instantiated ~90M nodes for ttl=4 x 300 neighbors).
    effective_budget = budget if budget is not None else config.max_total_nodes
    hard_cap = max(1, min(int(effective_budget) * 4, 100_000))
    discovered = set(start_nodes)
    frontier = list(start_nodes)
    for _ in range(max_ttl):
        next_frontier = []
        for n in frontier:
            if len(discovered) >= hard_cap:
                break
            for nb in list(neighbors_fn(n))[: config.max_breadth]:
                if nb in discovered:
                    continue
                discovered.add(nb)
                if len(discovered) >= hard_cap:
                    break
                next_frontier.append(nb)
            if len(discovered) >= hard_cap:
                break
        if len(discovered) >= hard_cap:
            break
        frontier = next_frontier
        if not frontier:
            break
    for nid in discovered:
        ensure(nid)

    # Sources are marked visited inside propagate_mesh (they are the origin)
    visited = set()

    return propagate_mesh(
        sources=start_nodes,
        registry=registry,
        config=config,
        visited=visited,
        start_ttl=max_ttl,
        budget=budget,
    )


# --- Backward-compatible simple API ---

propagate_chain = propagate_chain_mesh

def propagate(
    nodes: List[str],
    ttl: int = 3,
    visited: Set[str] = None,
) -> CascadeResult:
    """Simple bounded propagation (legacy-compatible signature).

    Marks the given nodes as visited and returns them as propagated.
    No fan-out to neighbors — use propagate_mesh() for mesh propagation.
    """
    registry: Dict[str, MeshNode] = {}
    for n in nodes:
        registry[n] = MeshNode(node_id=n, neighbors=[])

    if ttl <= 0:
        return CascadeResult(
            propagated=0,
            visited=sorted(set(visited) if visited else set()),
            nodes_touched=[],
            ttl_remaining=0,
            exhausted=True,
            reason="legacy_simple",
            nodes=registry,
            hops_performed=0,
        )

    if visited is None:
        visited = set()
    else:
        visited = set(visited)

    # Only count nodes not already visited before this call
    new_nodes = [n for n in nodes if n not in visited]

    # Mark sources as visited (they are the origin)
    visited.update(nodes)
    for n in nodes:
        if n in registry:
            registry[n].visited = True

    return CascadeResult(
        propagated=len(new_nodes),
        visited=sorted(visited),
        nodes_touched=new_nodes,
        ttl_remaining=ttl - 1,
        exhausted=(ttl - 1) <= 0,
        reason="legacy_simple",
        nodes=registry,
        hops_performed=1 if nodes else 0,
    )

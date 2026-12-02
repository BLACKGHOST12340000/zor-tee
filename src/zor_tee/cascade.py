"""Cascade module: bounded propagation with TTL and visited tracking.

This module does NOT self-propagate. The caller must explicitly call propagate()
with a list of target nodes. The TTL and visited set prevent cycles and runaway
propagation.

Design:
- No automatic triggering
- No network calls
- TTL decrements on each hop
- Visited set prevents revisiting nodes
- Caller provides the node list
"""

from dataclasses import dataclass, field
from typing import List, Set


@dataclass
class CascadeResult:
    """Result of a cascade propagation."""
    propagated: int
    visited: List[str] = field(default_factory=list)
    ttl: int = 0
    exhausted: bool = False


def propagate(
    nodes: List[str],
    ttl: int = 3,
    visited: Set[str] = None,
) -> CascadeResult:
    """Propagate to a list of nodes with TTL and visited tracking.

    This function does NOT make network calls. It simulates the propagation
    logic and returns which nodes would be reached. The caller is responsible
    for actually sending data to those nodes.

    Args:
        nodes: List of target node IDs.
        ttl: Time-to-live (max hops). Decrements each call.
        visited: Set of already-visited nodes (prevents cycles).

    Returns:
        CascadeResult with propagation details.
    """
    if visited is None:
        visited = set()

    if ttl <= 0:
        return CascadeResult(
            propagated=0,
            visited=list(visited),
            ttl=0,
            exhausted=True,
        )

    # Filter out already-visited nodes
    new_nodes = [n for n in nodes if n not in visited]

    # Mark as visited
    for n in new_nodes:
        visited.add(n)

    return CascadeResult(
        propagated=len(new_nodes),
        visited=list(visited),
        ttl=ttl - 1,
        exhausted=False,
    )


def propagate_chain(
    start_nodes: List[str],
    neighbors_fn,
    max_ttl: int = 3,
) -> CascadeResult:
    """Propagate through a chain of neighbors.

    The neighbors_fn is a caller-provided function that takes a node ID and
    returns its neighbors. This function does NOT call any network API.

    Args:
        start_nodes: Initial nodes to propagate to.
        neighbors_fn: Function(node_id) -> List[str] of neighbors.
        max_ttl: Maximum TTL.

    Returns:
        CascadeResult with all visited nodes.
    """
    visited = set()
    current = list(start_nodes)
    total_propagated = 0

    for hop in range(max_ttl):
        if not current:
            break

        result = propagate(current, ttl=1, visited=visited)
        total_propagated += result.propagated
        visited = set(result.visited)

        # Get next hop neighbors
        next_nodes = []
        for node in current:
            if node in visited:
                neighbors = neighbors_fn(node)
                next_nodes.extend([n for n in neighbors if n not in visited])

        current = next_nodes

    return CascadeResult(
        propagated=total_propagated,
        visited=list(visited),
        ttl=max(0, max_ttl - 1),
        exhausted=(max_ttl <= 0),
    )
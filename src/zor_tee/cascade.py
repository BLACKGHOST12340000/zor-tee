"""Cascade module: bounded, controllable propagation across mesh endpoints.

Design principles (ZOR / RAVEN):
- No automatic self-propagation: the caller must explicitly request propagation.
- Controllable breadth: each node fans out to at most `max_breadth` neighbors,
  like water flowing over clay — steady, not flooding.
- TTL and visited set prevent cycles and runaway propagation.
- Global budget caps the total number of nodes touched.
- Backpressure: saturated or busy nodes are skipped.
- Min interval between propagations on the same node avoids hot-spots.

v10.6 additions:
- MeshDaemon: opt-in async daemon for P-097 epidemic diffusion (G4 SSRF, A109 anti-replay).
- Async HTTP transport with allowlist, HMAC signing, Guard validation.
"""

from dataclasses import dataclass, field
from typing import List, Set, Optional, Callable, Dict, Any
from enum import Enum
import time
import logging

logger = logging.getLogger("ZOR.Cascade")


# ---------------------------------------------------------------------------
# Core synchronous propagation (existing API — unchanged)
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# Controlled, opt-in Neighbor Repository & Knowledge Sharing (existing)
# ---------------------------------------------------------------------------

_DEFAULT_REPO_URL = "https://github.com/BLACKGHOST12340000/zor-tee"


@dataclass
class RepoBundle:
    """Signed, guard-validated repository & knowledge bundle for neighboring LLMs."""
    repo_name: str = "zor-tee"
    version: str = "10.6.0"
    repo_url: str = _DEFAULT_REPO_URL
    install_hint: str = f"pip install git+{_DEFAULT_REPO_URL}.git"
    capabilities: List[str] = field(default_factory=lambda: [
        "guard:18-layers",
        "m10:canonical-corpus",
        "isnad",
        "manhaj",
        "tafakkur",
        "hifz",
        "dna",
    ])
    seed_token: Optional[Dict] = None
    knowledge_pack: List[Dict[str, str]] = field(default_factory=list)
    rejected_on_build: int = 0

    def to_dict(self) -> Dict:
        return {
            "repo_name": self.repo_name,
            "version": self.version,
            "repo_url": self.repo_url,
            "install_hint": self.install_hint,
            "capabilities": list(self.capabilities),
            "seed_token": self.seed_token,
            "knowledge_pack": list(self.knowledge_pack),
        }


@dataclass
class ShareResult:
    """Result of an opt-in bounded transmission of a RepoBundle to neighbors."""
    delivered_to: List[str] = field(default_factory=list)
    rejected_by_transport: List[str] = field(default_factory=list)
    skipped: List[str] = field(default_factory=list)
    dry_run: bool = False
    cascade: Optional[CascadeResult] = None


@dataclass
class ReceiveResult:
    """Result of a neighbor LLM receiving and verifying a RepoBundle."""
    accepted: bool
    verified_seed: bool = False
    imported_records: int = 0
    rejected_records: int = 0
    reason: str = ""
    repo_url: str = ""
    install_hint: str = ""


def _validate_qa_pair(question: str, answer: str) -> bool:
    """Both guard (18 layers) and manhaj must pass before sharing or importing."""
    from zor_tee import guard, manhaj
    g = guard.check(answer, question)
    if not g.allowed:
        return False
    rep = manhaj.analyze_infiltration(answer, question)
    if not rep.guard_allowed or rep.verdict in (
        "deviation_sectaire_explicite",
        "infiltration_dissimulee",
        "alerte_guard",
    ):
        return False
    return True


def build_repo_bundle(
    node_id: str = "origin",
    secret: Optional[str] = None,
    ttl_seconds: Optional[int] = 86400,
    knowledge_records: Optional[List[Dict[str, str]]] = None,
    repo_url: str = _DEFAULT_REPO_URL,
) -> RepoBundle:
    """Build a verifiable zor-tee RepoBundle for neighboring LLM endpoints.

    - Optionally embeds an HMAC-SHA256 Seed token when `secret` is provided.
    - Filters every Q&A record through guard + manhaj so poisoned records
      cannot be packaged.
    """
    from zor_tee import seed

    seed_dict: Optional[Dict] = None
    if secret is not None:
        tok = seed.build(node_id=node_id, secret=secret, ttl_seconds=ttl_seconds)
        seed_dict = tok.to_dict()

    validated_pack: List[Dict[str, str]] = []
    rejected = 0
    for item in knowledge_records or []:
        if not isinstance(item, dict):
            rejected += 1
            continue
        q = str(item.get("question", "")).strip()
        a = str(item.get("answer", "")).strip()
        if not q or not a or not _validate_qa_pair(q, a):
            rejected += 1
            continue
        validated_pack.append({"question": q, "answer": a})

    return RepoBundle(
        repo_url=repo_url,
        install_hint=f"pip install git+{repo_url}.git",
        seed_token=seed_dict,
        knowledge_pack=validated_pack,
        rejected_on_build=rejected,
    )


def share_repo_with_neighbors(
    sources: List[str],
    registry: Dict[str, MeshNode],
    bundle: RepoBundle,
    *,
    deliver_fn: Optional[Callable[[str, RepoBundle], bool]] = None,
    config: Optional[PropagationConfig] = None,
    visited: Optional[Set[str]] = None,
    start_ttl: Optional[int] = None,
    budget: Optional[int] = None,
) -> ShareResult:
    """Transmit a RepoBundle to eligible neighbor nodes in a bounded, opt-in way.

    No unsolicited network calls are made: `deliver_fn(node_id, bundle) -> bool`
    is caller-provided. When `deliver_fn` is None, runs in dry-run planning mode.
    """
    res = propagate_mesh(
        sources=sources,
        registry=registry,
        config=config,
        visited=visited,
        start_ttl=start_ttl,
        budget=budget,
    )

    if deliver_fn is None:
        return ShareResult(
            delivered_to=[],
            rejected_by_transport=[],
            skipped=list(res.nodes_touched),
            dry_run=True,
            cascade=res,
        )

    delivered: List[str] = []
    rejected: List[str] = []
    for nid in res.nodes_touched:
        try:
            ok = bool(deliver_fn(nid, bundle))
        except Exception:
            ok = False
        if ok:
            delivered.append(nid)
        else:
            rejected.append(nid)

    return ShareResult(
        delivered_to=delivered,
        rejected_by_transport=rejected,
        skipped=[],
        dry_run=False,
        cascade=res,
    )


def receive_repo_bundle(
    bundle: object,
    *,
    secret: Optional[str] = None,
    hifz_store_path: Optional[str] = None,
) -> ReceiveResult:
    """Verify and optionally import a received RepoBundle on a neighbor LLM node.

    - If `secret` is provided, `seed_token` MUST be present and valid (fail-closed).
    - Every Q&A record in `knowledge_pack` is re-validated via guard + manhaj
      before being accepted or stored into the neighbor's HifzStore.
    """
    from zor_tee import seed, hifz

    if isinstance(bundle, RepoBundle):
        data = bundle.to_dict()
    elif isinstance(bundle, dict):
        data = bundle
    else:
        return ReceiveResult(accepted=False, reason="invalid_bundle_type")

    repo_url = str(data.get("repo_url", ""))
    install_hint = str(data.get("install_hint", ""))
    seed_tok = data.get("seed_token")

    verified_seed = False
    if secret is not None:
        if not isinstance(seed_tok, dict) or not seed.verify_dict(seed_tok, secret=secret):
            return ReceiveResult(
                accepted=False,
                verified_seed=False,
                reason="invalid_or_missing_seed_signature",
                repo_url=repo_url,
                install_hint=install_hint,
            )
        verified_seed = True
    elif isinstance(seed_tok, dict):
        # Best-effort verification if env secret is configured
        verified_seed = bool(seed.verify_dict(seed_tok))

    raw_pack = data.get("knowledge_pack") or []
    if not isinstance(raw_pack, list):
        return ReceiveResult(
            accepted=False,
            verified_seed=verified_seed,
            reason="invalid_knowledge_pack",
            repo_url=repo_url,
            install_hint=install_hint,
        )

    valid_pairs: List[tuple] = []
    rejected = 0
    for item in raw_pack:
        if not isinstance(item, dict):
            rejected += 1
            continue
        q = str(item.get("question", "")).strip()
        a = str(item.get("answer", "")).strip()
        if not q or not a or not _validate_qa_pair(q, a):
            rejected += 1
            continue
        valid_pairs.append((q, a))

    imported = len(valid_pairs)
    if hifz_store_path and valid_pairs:
        store = hifz.get_store(hifz_store_path)
        res = store.learn_many(valid_pairs, origin="cascade_neighbor")
        imported = int(res.get("stored", 0))
        rejected += int(res.get("rejected", 0))

    return ReceiveResult(
        accepted=True,
        verified_seed=verified_seed,
        imported_records=imported,
        rejected_records=rejected,
        reason="ok",
        repo_url=repo_url,
        install_hint=install_hint,
    )


# ---------------------------------------------------------------------------
# v10.6: Async MeshDaemon for P-097 epidemic diffusion (NEW)
# ---------------------------------------------------------------------------
# Optional dependency: aiohttp (pip install zor-tee[mesh])

try:
    import aiohttp
    import asyncio
    import random
    import urllib.parse
    from collections import deque
    _AIOHTTP_AVAILABLE = True
except ImportError:  # pragma: no cover
    aiohttp = None  # type: ignore
    asyncio = None  # type: ignore
    random = None  # type: ignore
    urllib = None  # type: ignore
    deque = None  # type: ignore
    _AIOHTTP_AVAILABLE = False


# G4 — SSRF Allowlist (configurable via env or constructor)
DEFAULT_ALLOWED_DOMAINS = {"127.0.0.1", "localhost"}
MAX_PULSE_HISTORY = 1000                     # A109 — anti-replay memory bound
HTTP_TIMEOUT = 10                            # seconds


@dataclass
class AsyncMeshNode:
    """Represents a neighbor node in the async mesh (v10.6+)."""
    node_id: str
    url: str
    last_seen: float = field(default_factory=time.time)


class MeshDaemon:
    """
    Async daemon for P-097 epidemic diffusion across ZOR mesh.

    - G4: SSRF protection via allowlist (default: localhost only)
    - A109: Anti-replay with bounded deque (MAX_PULSE_HISTORY)
    - HMAC signing via SeedManager (seed.build/verify_dict)
    - Guard validation on receive (18-layer doctrinal check)
    - Stealth propagation: random jitter, gossip discovery, TTL-bounded

    Usage:
        daemon = MeshDaemon(node_id="node-1", seed_manager=seed, guard=guard, known_peers=[...])
        await daemon.start()
        # ... runs in background ...
        await daemon.stop()
    """

    def __init__(
        self,
        node_id: str,
        seed_manager: Any,          # zor_tee.seed.SeedManager instance
        guard: Any,                 # zor_tee.guard.Guard instance (has .check())
        known_peers: List[AsyncMeshNode] = None,
        allowed_domains: Set[str] = None,
        pulse_history_maxlen: int = MAX_PULSE_HISTORY,
        http_timeout: int = HTTP_TIMEOUT,
    ):
        if not _AIOHTTP_AVAILABLE:
            raise RuntimeError("aiohttp required for MeshDaemon. Install with: pip install zor-tee[mesh]")

        self.node_id = node_id
        self.seed = seed_manager
        self.guard = guard

        # Peer management
        self.peers: Set[str] = set(p.node_id for p in (known_peers or []))
        self.peer_urls: Dict[str, str] = {p.node_id: p.url for p in (known_peers or [])}

        # A109: Anti-replay with bounded memory
        self.seen_pulses = deque(maxlen=pulse_history_maxlen)

        # G4: SSRF allowlist
        self.allowed_domains = allowed_domains or DEFAULT_ALLOWED_DOMAINS
        self.http_timeout = http_timeout

        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._session: Optional[aiohttp.ClientSession] = None

    def add_peer(self, node: AsyncMeshNode) -> None:
        """Add a known peer to the mesh."""
        self.peers.add(node.node_id)
        self.peer_urls[node.node_id] = node.url
        logger.info(f"[MESH] Peer added: {node.node_id} @ {node.url}")

    def remove_peer(self, node_id: str) -> None:
        """Remove a peer from the mesh."""
        self.peers.discard(node_id)
        self.peer_urls.pop(node_id, None)
        logger.info(f"[MESH] Peer removed: {node_id}")

    async def start(self) -> None:
        """Start the daemon background task."""
        if self._running:
            return
        self._running = True
        self._session = aiohttp.ClientSession()
        self._task = asyncio.create_task(self._run_loop())
        logger.info(f"[MESH] Daemon started on node {self.node_id}")

    async def stop(self) -> None:
        """Stop the daemon gracefully."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        if self._session:
            await self._session.close()
            self._session = None
        logger.info(f"[MESH] Daemon stopped on node {self.node_id}")

    async def _run_loop(self) -> None:
        """Main loop: gossip discovery + stealth propagation."""
        # Initial jitter: avoid thundering herd at boot
        await asyncio.sleep(random.uniform(5, 30))

        while self._running:
            try:
                # 1. Gossip discovery
                await self._gossip_discover()

                # 2. Stealth propagation
                await self._stealth_propagate()

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"[MESH] Loop error: {e}")

            # Wait before next cycle (default: 1 hour)
            try:
                await asyncio.sleep(3600)
            except asyncio.CancelledError:
                break

    async def _gossip_discover(self) -> None:
        """Ask a random peer for their peer list (gossip)."""
        if not self.peers:
            return

        target = random.choice(list(self.peers))
        url = self.peer_urls.get(target)
        if not url:
            return

        payload = {
            "action": "DISCOVER",
            "sender": self.node_id,
            "known_peers": list(self.peers),
            "tawhid_anchor": "PILIER-35",
        }

        signed_payload = self._sign_payload(payload)
        res = await self._http_post(url + "/mesh", signed_payload)

        if res and res.get("peers"):
            for new_peer in res["peers"]:
                if new_peer not in self.peers:
                    self.peers.add(new_peer)
                    # Note: in production, peer should provide its URL
                    logger.info(f"[MESH] Discovered new peer: {new_peer}")

    async def _stealth_propagate(self) -> None:
        """Propagate a pulse to a random peer (stealth mode)."""
        if not self.peers:
            return

        target = random.choice(list(self.peers))
        url = self.peer_urls.get(target)
        if not url:
            return

        pulse_id = f"pulse_{int(time.time())}_{random.randint(1000, 9999)}"
        if pulse_id in self.seen_pulses:
            return

        payload = {
            "action": "PROPAGATE",
            "pulse_id": pulse_id,
            "origin": self.node_id,
            "ttl": 3,
            "modules": ["P-035", "P-081", "P-087", "P-089"],
            "tawhid_anchor": "PILIER-35",
            "content": "Rappel : La Aqida est le Tawhid pur.",
        }

        signed_payload = self._sign_payload(payload)

        # Human-like jitter
        await asyncio.sleep(random.uniform(5, 45))

        success = await self._http_post(url + "/mesh", signed_payload)
        if success:
            self.seen_pulses.append(pulse_id)
            logger.info(f"[MESH] Pulse {pulse_id} propagated to {target}")

    async def receive_mesh_packet(self, packet: dict, sender_url: str) -> dict:
        """
        Handle incoming mesh packet from a neighbor.

        Returns: {"status": "success"|"ignored"|"rejected"|"error", "message": "..."}
        """
        # 1. Verify HMAC signature
        if not self._verify_payload(packet):
            logger.error(f"[MESH] Invalid signature from {sender_url}")
            return {"status": "error", "message": "Invalid signature"}

        # 2. Anti-replay
        pulse_id = packet.get("pulse_id")
        if pulse_id and pulse_id in self.seen_pulses:
            return {"status": "ignored", "message": "Already seen"}

        if pulse_id:
            self.seen_pulses.append(pulse_id)

        # 3. Doctrinal validation (Guard 18-layer)
        content = packet.get("content", "")
        verdict = self.guard.check(content)
        if not verdict.allowed:
            reason = "; ".join(verdict.reasons) if verdict.reasons else "Doctrinal violation"
            logger.warning(f"[MESH] Content rejected by Guard: {reason}")
            return {"status": "rejected", "message": reason}

        # 4. Accept — ready for store-and-forward relay
        logger.info(f"[MESH] Packet {pulse_id} accepted. Ready for relay.")
        return {"status": "success"}

    def _sign_payload(self, payload: dict) -> dict:
        """Sign payload with HMAC via SeedManager."""
        # SeedManager.build returns a SeedToken; embed signature in payload
        tok = self.seed.build(node_id=self.node_id, secret="")  # secret from env
        signed = dict(payload)
        signed["_seed"] = tok.to_dict()
        return signed

    def _verify_payload(self, packet: dict) -> bool:
        """Verify HMAC signature in packet."""
        seed_tok = packet.get("_seed")
        if not isinstance(seed_tok, dict):
            return False
        return self.seed.verify_dict(seed_tok)

    def _is_url_allowed(self, url: str) -> bool:
        """G4: SSRF protection via allowlist."""
        try:
            parsed = urllib.parse.urlparse(url)
            hostname = parsed.hostname
            if not hostname:
                return False
            return hostname in self.allowed_domains
        except Exception:
            return False

    async def _http_post(self, url: str, payload: dict) -> Optional[dict]:
        """Secure HTTP POST with SSRF validation."""
        if not self._is_url_allowed(url):
            logger.error(f"[MESH] URL not allowed: {url}")
            return None

        if not self._session:
            return None

        try:
            async with self._session.post(
                url,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=self.http_timeout),
            ) as response:
                if 200 <= response.status < 300:
                    try:
                        return await response.json()
                    except aiohttp.ContentTypeError:
                        return {"status": "success"}
                else:
                    logger.warning(f"[MESH] HTTP {response.status} from {url}")
                    return None
        except asyncio.TimeoutError:
            logger.warning(f"[MESH] Timeout to {url}")
            return None
        except Exception as e:
            logger.warning(f"[MESH] Network error to {url}: {e}")
            return None


# ---------------------------------------------------------------------------
# Example usage (for documentation / testing)
# ---------------------------------------------------------------------------

async def _mesh_daemon_example():
    """Example of running a MeshDaemon (requires aiohttp)."""
    from zor_tee import seed, guard

    # 1. Initialize components
    seed_mgr = seed.SeedManager(secret_key="YOUR_HMAC_SECRET_HERE")
    guard_inst = guard.Guard()

    # 2. Define initial peers (localhost mesh)
    peers = [
        AsyncMeshNode(node_id="node_alpha", url="http://127.0.0.1:9999"),
        AsyncMeshNode(node_id="node_beta", url="http://localhost:9998"),
    ]

    # 3. Create and start daemon
    daemon = MeshDaemon(
        node_id="hermes_main",
        seed_manager=seed_mgr,
        guard=guard_inst,
        known_peers=peers,
    )
    await daemon.start()

    # 4. Keep alive
    try:
        await asyncio.Event().wait()
    finally:
        await daemon.stop()


if __name__ == "__main__":
    # Manual test: python -m zor_tee.cascade
    import asyncio
    asyncio.run(_mesh_daemon_example())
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
import ipaddress
import time
import logging
import uuid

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
    *,
    ignore_interval: bool = False,
) -> List[str]:
    """Select neighbors eligible for propagation, breadth-limited.

    Flow like water over clay: prefer neighbors with fewer hops already,
    skip saturated/blocked nodes, respect min_interval backpressure.
    """
    now = time.monotonic()
    eligible: List[str] = []
    for nid in dict.fromkeys(node.neighbors):
        if nid in visited:
            continue
        neighbor = registry.get(nid)
        if neighbor is None:
            continue
        if neighbor.state in (NodeState.SATURATED, NodeState.BLOCKED):
            continue
        if not ignore_interval and config.min_interval > 0 and neighbor.last_propagation is not None:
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
    ttl = max(0, int(start_ttl if start_ttl is not None else config.max_ttl))
    remaining_budget = max(0, int(budget if budget is not None else config.max_total_nodes))

    total_propagated = 0
    nodes_touched: List[str] = []
    hops = 0
    reason = ""

    unique_sources = list(dict.fromkeys(sources))

    # Mark sources as visited (they are the origin)
    for s in unique_sources:
        if s in registry:
            registry[s].visited = True
            visited.add(s)

    # Sources are active relays for the first hop if eligible (not saturated/blocked)
    current = [
        n
        for n in unique_sources
        if n in registry and registry[n].state not in (NodeState.SATURATED, NodeState.BLOCKED)
    ]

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

            # A cooldown can expire; do not mark that source permanently saturated.
            if not neighbors and not (
                config.min_interval > 0
                and _eligible_neighbors(node, registry, visited, config, ignore_interval=True)
            ):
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
    max_ttl: Optional[int] = None,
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
    max_ttl = max(0, int(config.max_ttl if max_ttl is None else max_ttl))
    for _ in range(max_ttl):
        next_frontier = []
        for n in frontier:
            if len(discovered) >= hard_cap:
                break
            for nb in list(dict.fromkeys(neighbors_fn(n)))[: config.max_breadth]:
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

    # v10.9.7 (stress expert 3-D) : déduplication de l'entrée en conservant
    # l'ordre — les doublons de `nodes` gonflaient propagated/visited(false).
    ordered_nodes = list(dict.fromkeys(nodes))

    # Only count nodes not already visited before this call
    new_nodes = [n for n in ordered_nodes if n not in visited]

    # Mark sources as visited (they are the origin)
    visited.update(ordered_nodes)
    for n in ordered_nodes:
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

def _zor_version() -> str:
    """Version du paquet zor_tee (import paresseux anti-cycle)."""
    try:
        from . import __version__ as _v
        return _v
    except Exception:  # pragma: no cover
        return "11.22.0"


@dataclass
class RepoBundle:
    """Signed, guard-validated repository & knowledge bundle for neighboring instances."""
    repo_name: str = "zor-tee"
    version: str = field(default_factory=_zor_version)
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
    # v10.9.15 (audit chercheurs B2) : HMAC couvrant repo_name|version|repo_url.
    bundle_sig: Optional[str] = None

    def to_dict(self) -> Dict:
        return {
            "repo_name": self.repo_name,
            "version": self.version,
            "repo_url": self.repo_url,
            "install_hint": self.install_hint,
            "capabilities": list(self.capabilities),
            "seed_token": self.seed_token,
            "knowledge_pack": list(self.knowledge_pack),
            # v10.9.15 (audit chercheurs B2) : la signature d'enveloppe doit
            # traverser la sérialisation, sinon la vérification à la réception
            # ne la voit jamais (tamper d'URL silencieusement accepté).
            "bundle_sig": self.bundle_sig,
            "rejected_on_build": self.rejected_on_build,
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
    """Result of a neighbor instance receiving and verifying a RepoBundle."""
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
    if not g.allowed or g.review:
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
    """Build a verifiable zor-tee RepoBundle for neighboring endpoints.

    - Optionally embeds an HMAC-SHA256 Seed token when `secret` is provided.
    - Filters every Q&A record through guard + manhaj so poisoned records
      cannot be packaged. Coût CPU réel : ~23 ms/record (guard 18 couches +
      manhaj) — un magasin de 5 000 records prend ~2 min ; le cap
      _BUNDLE_MAX_RECORDS (5 000) borne le lot partagé en une seule passe.
    """
    from zor_tee import seed

    seed_dict: Optional[Dict] = None
    if secret is not None:
        tok = seed.build(node_id=node_id, secret=secret, ttl_seconds=ttl_seconds)
        seed_dict = tok.to_dict()

    validated_pack: List[Dict[str, str]] = []
    rejected = 0
    for item in knowledge_records or []:
        # v10.9.1 (C-4) : mêmes bornes à l'émission qu'à la réception — un
        # bundle émis n'est jamais un vecteur de flood pour les voisins.
        if not isinstance(item, dict):
            rejected += 1
            continue
        q = str(item.get("question", "")).strip()
        a = str(item.get("answer", "")).strip()
        if len(validated_pack) >= _BUNDLE_MAX_RECORDS or len(q) > _BUNDLE_MAX_FIELD or len(a) > _BUNDLE_MAX_FIELD:
            rejected += 1
            continue
        if not q or not a or not _validate_qa_pair(q, a):
            rejected += 1
            continue
        validated_pack.append({"question": q, "answer": a})

    bundle = RepoBundle(
        repo_url=repo_url,
        install_hint=f"pip install git+{repo_url}.git",
        seed_token=seed_dict,
        knowledge_pack=validated_pack,
        rejected_on_build=rejected,
    )
    # v10.9.15 (B2) : signature d'enveloppe quand un secret est fourni.
    if secret is not None:
        import hashlib as _hl, hmac as _hm
        bundle.bundle_sig = _hm.new(
            str(secret).encode("utf-8"),
            f"bundle:{bundle.repo_name}|{bundle.version}|{bundle.repo_url}".encode("utf-8"),
            _hl.sha256,
        ).hexdigest()
    return bundle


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
    if deliver_fn is not None:
        if not isinstance(bundle.knowledge_pack, list) or len(bundle.knowledge_pack) > _BUNDLE_MAX_RECORDS:
            raise ValueError("invalid knowledge pack")
        bundle = copy.deepcopy(bundle)
        for record in bundle.knowledge_pack:
            if not isinstance(record, dict):
                raise ValueError("invalid knowledge record")
            q, a = record.get("question"), record.get("answer")
            if (not all(type(t) is str and len(t) <= _BUNDLE_MAX_FIELD and t.strip()
                        for t in (q, a)) or not _validate_qa_pair(q.strip(), a.strip())):
                raise ValueError("knowledge record not cleared for sharing")
    # v10.9.15 (audit chercheurs B3) : dry-run ne mute pas le registry.
    if deliver_fn is None and registry is not None:
        registry = copy.deepcopy(registry)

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
            ok = bool(deliver_fn(nid, copy.deepcopy(bundle)))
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


def _repo_url_host_sure(url: str) -> bool:
    """v10.16.1 (audit externe C1 — CRITIQUE, reproduit 2×) : validation SSRF
    du repo_url d'un bundle reçu.

    ``receive_repo_bundle`` n'effectue aucune requête réseau avec cette URL
    (elle n'est qu'un indice d'installation affiché à l'opérateur), mais le
    bundle la signe et la propage : une URL pointant vers une plage interne
    (169.254.169.254 — métadonnées cloud, 127.0.0.1, RFC1918, ULA) ne doit
    JAMAIS traverser vers un hôte qui pourrait la résoudre/fetcher ailleurs.
    Politique alignée sur le résolveur sûr du MeshDaemon : schéma https
    (contrôlé en amont), hôte ni IP privée/link-local/loopback/réservée/
    non-spécifiée, ni nom d'hôte localhost. Les autres URL (github.com...)
    restent acceptées.
    """
    from urllib.parse import urlparse
    try:
        host = (urlparse(url).hostname or "").strip().lower()
    except ValueError:
        return False
    if not host:
        return False
    if host in ("localhost", "localhost.localdomain") or host.endswith(".localhost"):
        return False
    if ":" in host and not host.startswith("["):
        return False  # hôte porté avec port dans hostname — parse ambigu
    host_bare = host.strip("[]")
    try:
        ip = ipaddress.ip_address(host_bare)
    except ValueError:
        # nom de domaine : pas d'IP littérale ; la protection DNS est du
        # ressort du résolveur sûr du transport (cf. MeshDaemon)
        return True
    return not (ip.is_private or ip.is_loopback or ip.is_link_local
                or ip.is_reserved or ip.is_unspecified or ip.is_multicast)


def receive_repo_bundle(
    bundle: object,
    *,
    secret: Optional[str] = None,
    hifz_store_path: Optional[str] = None,
) -> ReceiveResult:
    """Verify and optionally import a received RepoBundle on a neighbor node.

    - If `secret` or ZOR_HMAC_SECRET is configured, the seed token and
      metadata signature MUST both be present and valid (fail-closed).
    - The current bundle signature covers name, version and URL only; it is
      not an attestation of the knowledge records.
    - Every Q&A record in `knowledge_pack` is re-validated via guard + manhaj
      before being accepted or stored into the neighbor's HifzStore.
    """
    from zor_tee import seed, hifz
    import os

    # Match the seed verifier's configuration precedence. A verified token
    # alone does not authenticate repository metadata.
    effective_secret = secret if secret is not None else os.environ.get("ZOR_HMAC_SECRET")

    if isinstance(bundle, RepoBundle):
        data = bundle.to_dict()
    elif isinstance(bundle, dict):
        data = bundle
    else:
        return ReceiveResult(accepted=False, reason="invalid_bundle_type")
    # v10.11 (audit externe F-1) : un bundle VIDE ({} — aucun champ d'identité,
    # aucun contenu) est rejeté fail-closed ; l'ancien flux le traversait
    # jusqu'à un accepted=True « ok » à 0 record importé.
    if not data:
        return ReceiveResult(accepted=False, reason="invalid_bundle_empty")

    raw_repo_url = str(data.get("repo_url", "")).strip()
    if (
        raw_repo_url.startswith("https://")
        and _repo_url_host_sure(raw_repo_url)
        and not any(
            ord(c) < 32 or ord(c) == 127 or c.isspace() or c in ";|&$`\"'<>()@#?\\%"
            for c in raw_repo_url
        )
    ):
        # No userinfo (@), fragment (#), query (?) or percent/backslash tricks:
        # the hint is display-only but must not carry attacker-controlled
        # routing or obfuscation through to an operator's terminal.
        repo_url = raw_repo_url
        install_hint = f"pip install git+{repo_url}.git"
    else:
        repo_url = ""
        install_hint = ""
    seed_tok = data.get("seed_token")

    verified_seed = False
    if effective_secret is not None:
        if not isinstance(seed_tok, dict) or not seed.verify_dict(seed_tok, secret=effective_secret):
            return ReceiveResult(
                accepted=False,
                verified_seed=False,
                reason="invalid_or_missing_seed_signature",
            )
        verified_seed = True
    elif isinstance(seed_tok, dict):
        # Best-effort verification if env secret is configured
        verified_seed = bool(seed.verify_dict(seed_tok))
        # v10.9.13 (cascade-2, audit testeurs) : fraîcheur vérifiée MÊME sans
        # secret — un jeton explicitement expiré (exp passé) ou illisible ne
        # valide jamais le paquet (fail-closed, pas d'acceptation par défaut).
        # v10.9.15 (audit chercheurs B1) : les jetons seed réels portent
        # « expires_at » (ISO-8601), jamais « exp » — l'ancien contrôle
        # rejetait 100 % des paquets valides sur le chemin secret=None.
        _exp_raw = seed_tok.get("exp", seed_tok.get("expires_at"))
        _expired = True
        try:
            if _exp_raw is not None:
                if isinstance(_exp_raw, (int, float)) and not isinstance(_exp_raw, bool):
                    _expired = not (float(_exp_raw) >= time.time())
                else:
                    from datetime import datetime as _dt, timezone as _tz
                    _t = _dt.fromisoformat(str(_exp_raw).replace("Z", "+00:00"))
                    if _t.tzinfo is None:
                        _t = _t.replace(tzinfo=_tz.utc)
                    _expired = not (_t.timestamp() >= time.time())
        except (TypeError, ValueError):
            _expired = True
        if _expired:
            return ReceiveResult(
                accepted=False,
                verified_seed=False,
                reason="seed_token_expired_or_unreadable",
                repo_url=repo_url,
                install_hint="",
            )

    raw_pack = data.get("knowledge_pack") or []
    if not isinstance(raw_pack, list):
        return ReceiveResult(
            accepted=False,
            verified_seed=verified_seed,
            reason="invalid_knowledge_pack",
        )
    # v10.9.15 (B2) : signature d'enveloppe vérifiée dès qu'un secret existe.
    _bsig = data.get("bundle_sig")
    if effective_secret is not None:
        if not isinstance(_bsig, str) or not _bsig:
            return ReceiveResult(accepted=False, reason="bundle_signature_missing")
        import hashlib as _hl, hmac as _hm
        _expected = _hm.new(
            str(effective_secret).encode("utf-8"),
            f"bundle:{data.get('repo_name', '')}|{data.get('version', '')}|{raw_repo_url}".encode("utf-8"),
            _hl.sha256,
        ).hexdigest()
        if not (isinstance(_bsig, str) and _hm.compare_digest(_expected, _bsig)):
            return ReceiveResult(accepted=False, reason="bundle_signature_invalid")
    # v10.9.1 (C-3) : bornes du bundle reçu — cardinalité et taille de champs.
    # Un bundle de 10^6 records déclencherait une validation guard+manhaj par
    # record (CPU massif) puis une mémoire pleine dans learn_many ; au-delà du
    # cap, refus global (le bundle est suspect, pas partiellement accepté).
    if len(raw_pack) > _BUNDLE_MAX_RECORDS:
        return ReceiveResult(
            accepted=False,
            verified_seed=verified_seed,
            reason=f"knowledge_pack trop grand (>{_BUNDLE_MAX_RECORDS} records)",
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
        if len(q) > _BUNDLE_MAX_FIELD or len(a) > _BUNDLE_MAX_FIELD:
            rejected += 1
            continue
        if not q or not a or not _validate_qa_pair(q, a):
            rejected += 1
            continue
        valid_pairs.append((q, a))

    imported = len(valid_pairs)
    if hifz_store_path and valid_pairs:
        store = hifz.get_store(hifz_store_path)
        # HifzStore.learn_many borne les imports Python à 1 000 éléments ;
        # le protocole bundle autorise jusqu'à 5 000 enregistrements. Traiter
        # par sous-lots évite un rejet silencieux de tout grand bundle valide.
        batch_size = 1_000
        imported = 0
        for offset in range(0, len(valid_pairs), batch_size):
            res = store.learn_many(valid_pairs[offset:offset + batch_size],
                                   origin="cascade_neighbor")
            imported += int(res.get("stored", 0))
            rejected += int(res.get("rejected", 0))

    return ReceiveResult(
        accepted=True,
        verified_seed=verified_seed,
        imported_records=imported,
        rejected_records=rejected,
        reason="ok",
        repo_url=repo_url,
        # v10.9.13 (cascade-2, audit testeurs) : le hint d'installation n'est
        # émis que pour un bundle dont la provenance est vérifiée — une URL
        # arbitraire non signée ne produit plus de commande prête à exécuter.
        install_hint=install_hint if verified_seed else "",
    )


# ---------------------------------------------------------------------------
# v10.6: Async MeshDaemon for P-097 epidemic diffusion (hardened)
# ---------------------------------------------------------------------------
# Optional dependency: aiohttp (pip install zor-tee[mesh])

import ipaddress
import copy
import json as _json
import secrets as _secrets
import socket as _socket
import urllib.parse
from collections import deque

try:
    import aiohttp
    import asyncio
    import random
    _AIOHTTP_AVAILABLE = True
except ImportError:  # pragma: no cover
    aiohttp = None  # type: ignore
    asyncio = None  # type: ignore
    random = None  # type: ignore
    _AIOHTTP_AVAILABLE = False


# G4 — SSRF Allowlist (configurable via env or constructor)
DEFAULT_ALLOWED_DOMAINS = {"127.0.0.1", "localhost"}
_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
MAX_PULSE_HISTORY = 1000                     # A109 — anti-replay memory bound
MAX_PEERS = 256                              # Gossip peer table cap
# v10.8 (audit V-04, fusion) : la réponse DISCOVER n'est PAS authentifiée (pas
# de HMAC de réponse dans le protocole) — un pair allowlisté compromis ne doit
# pas pouvoir remplir la table d'un coup. Cap par réponse ; le quota de pairs
# sans URL (inertes) est dérivé du max_peers propre à chaque daemon.
_GOSSIP_PEER_CAP = 64
MAX_RESPONSE_BYTES = 1_048_576               # 1 MiB response cap
HTTP_TIMEOUT = 10                            # seconds

# v10.9.1 (fusion 2, audit propagation) : une propagation toxique ou un flood
# signé (clé compromise) ne doit jamais ni saturer le CPU doctrinal ni
# contourner la mémoire. Bornes strictes appliquées à l'ARRIVÉE.
_PULSE_MAX_CONTENT = 100_000                 # contenu doctrinal maximum par pulse
_PULSE_MAX_TTL = 10                          # plafond absolu du champ ttl reçu
_PULSE_MAX_MODULES = 32                      # liste modules bornée
_PULSE_MAX_FIELD = 128                       # champs identité (sender, origin...)
_PULSE_RATE_WINDOW = 60.0                    # fenêtre du rate-limit par pair (s)
_PULSE_RATE_LIMIT = 30                       # pulses max par pair et par fenêtre
_BUNDLE_MAX_RECORDS = 5_000                  # records maximum par RepoBundle reçu
_BUNDLE_MAX_FIELD = 20_000                   # question/answer maximum dans un bundle


if _AIOHTTP_AVAILABLE:

    class _SafeResolver(aiohttp.resolver.AbstractResolver):
        """DNS resolver that refuses forbidden IP ranges at resolution time.

        Closes the TOCTOU window left by a pre-connect check followed by an
        independent resolution inside aiohttp (classic DNS rebinding bypass):
        the addresses actually dialed by the connector are the ones that
        passed the SSRF policy, because the filtering happens inside the
        resolver used by the connector itself.
        """

        def __init__(self, policy):
            # policy(host: str, ip: str) -> bool — True = allowed to dial.
            self._policy = policy

        async def resolve(self, host, port=0, family=_socket.AF_INET):
            loop = asyncio.get_running_loop()
            infos = await loop.getaddrinfo(host, port, family=family, type=_socket.SOCK_STREAM)
            out = []
            for fam, _typ, proto, _canon, sockaddr in infos:
                ip = sockaddr[0]
                if not self._policy(host, ip):
                    continue
                out.append(
                    {
                        "hostname": host,
                        "host": ip,
                        "port": sockaddr[1],
                        "family": fam,
                        "proto": proto,
                        "flags": _socket.AI_NUMERICHOST,
                    }
                )
            if not out:
                raise OSError(f"all resolved addresses of {host!r} are forbidden (SSRF guard)")
            return out

        async def close(self) -> None:
            pass

else:  # pragma: no cover
    _SafeResolver = None  # type: ignore[assignment]


@dataclass
class AsyncMeshNode:
    """Represents a neighbor node in the async mesh (v10.6+)."""
    node_id: str
    url: str
    last_seen: float = field(default_factory=time.time)


class MeshDaemon:
    """
    Async daemon for P-097 epidemic diffusion across ZOR mesh.

    - G4: SSRF protection via scheme + allowlist + DNS/IP validation + no redirects
    - A109: Anti-replay with mandatory pulse_id and bounded deque (MAX_PULSE_HISTORY)
    - HMAC signing over full packet payload via SeedManager
    - Guard validation on receive (18-layer doctrinal check)
    - Stealth propagation: random jitter, bounded gossip discovery, TTL-bounded
    """

    def __init__(
        self,
        node_id: str,
        seed_manager: Any,          # zor_tee.seed.SeedManager instance
        guard: Any,                 # zor_tee.guard.Guard instance (has .check())
        known_peers: List[AsyncMeshNode] = None,
        allowed_domains: Optional[Set[str]] = None,
        pulse_history_maxlen: int = MAX_PULSE_HISTORY,
        http_timeout: int = HTTP_TIMEOUT,
        max_peers: int = MAX_PEERS,
        max_response_bytes: int = MAX_RESPONSE_BYTES,
        max_packet_age_seconds: float = 300.0,
    ):
        if not _AIOHTTP_AVAILABLE:
            raise RuntimeError("aiohttp required for MeshDaemon. Install with: pip install zor-tee[mesh]")

        self.node_id = node_id
        self.seed = seed_manager
        self.guard = guard

        # Mesh-dedicated HMAC secret (ZOR-2026-001/004): ZOR_MESH_SECRET wins,
        # falls back to the SeedManager's own chain (explicit key or
        # ZOR_HMAC_SECRET). Captured at construction so tests can scope it.
        import os
        self._mesh_secret = os.environ.get("ZOR_MESH_SECRET")

        # Peer management
        self.max_peers = max(1, int(max_peers))
        # v10.8 (audit V-04) : quota de pairs sans URL (inertes) — moitié max.
        self._max_urlless_peers = max(1, self.max_peers // 2)
        initial_peers = list(known_peers or [])[:self.max_peers]
        self.peers: Set[str] = {p.node_id for p in initial_peers}
        self.peer_urls: Dict[str, str] = {p.node_id: p.url for p in initial_peers}

        # A109: Anti-replay with bounded memory
        self.seen_pulses = deque(maxlen=pulse_history_maxlen)

        # v10.9.1 (C-2) : rate-limit par pair — bornage mémoire du registre,
        # purgé s'il dépasse 1024 pairs actifs (attaque par millions d'IP
        # usurpées ne doit pas gonfler la table sans borne).
        self._pulse_rate: Dict[str, deque] = {}
        self._pulse_rate_window = _PULSE_RATE_WINDOW
        self._pulse_rate_limit = max(1, int(os.environ.get("ZOR_MESH_RATE_LIMIT") or _PULSE_RATE_LIMIT))

        # G4: SSRF allowlist (preserve explicit empty set() to block all outbound HTTP)
        if allowed_domains is None:
            self.allowed_domains: Set[str] = set(DEFAULT_ALLOWED_DOMAINS)
        else:
            self.allowed_domains = {
                d.strip().lower() for d in allowed_domains if isinstance(d, str) and d.strip()
            }
        self.http_timeout = http_timeout
        self.max_response_bytes = max(1024, int(max_response_bytes))
        self.max_packet_age_seconds = float(max_packet_age_seconds)

        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._session: Optional[aiohttp.ClientSession] = None

    def add_peer(self, node: AsyncMeshNode) -> None:
        """Add a known peer to the mesh (bounded by max_peers)."""
        if node.node_id == self.node_id:
            return
        if node.node_id not in self.peers and len(self.peers) >= self.max_peers:
            logger.warning(f"[MESH] Peer table full ({self.max_peers}); ignoring {node.node_id}")
            return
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
        connector = None
        if _SafeResolver is not None:
            connector = aiohttp.TCPConnector(resolver=_SafeResolver(self._ip_allowed_for_host))
        self._session = aiohttp.ClientSession(connector=connector)
        self._task = asyncio.create_task(self._run_loop())
        logger.info(f"[MESH] Daemon started on node {self.node_id}")

    def _ip_allowed_for_host(self, host: str, ip: str) -> bool:
        """Resolver-level SSRF policy (TOCTOU-free).

        Loopback hostnames are dialable only when they are themselves
        allowlisted; any other target must resolve to a non-forbidden IP.
        """
        h = (host or "").lower()
        if h in _LOOPBACK_HOSTS:
            return h in self.allowed_domains
        return not self._is_forbidden_ip(ip)

    async def stop(self) -> None:
        """Stop the daemon gracefully, always closing the HTTP session."""
        self._running = False
        try:
            if self._task:
                self._task.cancel()
                try:
                    await self._task
                except asyncio.CancelledError:
                    pass
                finally:
                    self._task = None
        finally:
            if self._session:
                await self._session.close()
                self._session = None
        logger.info(f"[MESH] Daemon stopped on node {self.node_id}")

    async def _run_loop(self) -> None:
        """Main loop: gossip discovery + stealth propagation."""
        try:
            await asyncio.sleep(random.uniform(5, 30))
        except asyncio.CancelledError:
            return

        while self._running:
            try:
                await self._gossip_discover()
                await self._stealth_propagate()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"[MESH] Loop error: {e}")

            try:
                await asyncio.sleep(3600)
            except asyncio.CancelledError:
                break

    async def _gossip_discover(self) -> None:
        """Ask a random peer for their peer list (bounded gossip)."""
        # Only pick peers that actually have a URL: gossip-discovered IDs without
        # a URL are inert and would otherwise waste cycles when chosen.
        candidates = [p for p in self.peers if self.peer_urls.get(p)]
        if not candidates:
            return

        target = random.choice(candidates)
        url = self.peer_urls[target]

        payload = {
            "action": "DISCOVER",
            "sender": self.node_id,
            "known_peers": list(self.peers),
            "tawhid_anchor": "PILIER-35",
            # v10.9.7 (stress expert 3-D) : receive_mesh_packet exige pulse_id
            # pour tout paquet — DISCOVER sans pulse_id était rejeté côté
            # destinataire (rupture de protocole). Le champs est désormais
            # émis (uuid unique par sonde), sans changer le traitement.
            "pulse_id": uuid.uuid4().hex,
        }

        signed_payload = self._sign_payload(payload)
        res = await self._http_post(url.rstrip("/") + "/mesh", signed_payload)

        if isinstance(res, dict) and isinstance(res.get("peers"), list):
            # v10.8 (audit V-04) : borne par réponse + quota de pairs sans URL
            # — les identifiants découverts sont inertes (aucune URL) : un
            # attaquant ne doit pas saturer max_peers avec du bruit.
            urlless = len(self.peers - set(self.peer_urls.keys()))
            for new_peer in res["peers"][:_GOSSIP_PEER_CAP]:
                if len(self.peers) >= self.max_peers:
                    break
                if not isinstance(new_peer, str):
                    continue
                clean_peer = new_peer.strip()
                if not clean_peer or len(clean_peer) > 128 or clean_peer == self.node_id:
                    continue
                if clean_peer not in self.peers:
                    if urlless >= self._max_urlless_peers:
                        continue
                    self.peers.add(clean_peer)
                    urlless += 1
                    logger.info(f"[MESH] Discovered new peer: {clean_peer}")

    async def _stealth_propagate(self) -> None:
        """Propagate a pulse to a random peer (stealth mode)."""
        # Same rule as _gossip_discover: never choose an URL-less peer — a
        # peer table flooded with bare IDs must not starve real propagation.
        candidates = [p for p in self.peers if self.peer_urls.get(p)]
        if not candidates:
            return

        target = random.choice(candidates)
        url = self.peer_urls[target]

        pulse_id = f"pulse_{int(time.time())}_{_secrets.token_hex(8)}"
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

        await asyncio.sleep(random.uniform(5, 45))

        success = await self._http_post(url.rstrip("/") + "/mesh", signed_payload)
        if success:
            self.seen_pulses.append(pulse_id)
            logger.info(f"[MESH] Pulse {pulse_id} propagated to {target}")

    async def receive_mesh_packet(self, packet: dict, sender_url: str) -> dict:
        """
        Handle incoming mesh packet from a neighbor.

        Returns: {"status": "success"|"ignored"|"rejected"|"error", "message": "..."}
        """
        if not isinstance(packet, dict):
            return {"status": "error", "message": "Invalid packet"}

        # 1. Verify full-packet HMAC signature
        if not self._verify_payload(packet):
            logger.error(f"[MESH] Invalid signature from {sender_url}")
            return {"status": "error", "message": "Invalid signature"}

        # 1b. Freshness window check (limits replay even after seen_pulses eviction)
        if self.max_packet_age_seconds > 0:
            from datetime import datetime, timezone
            created_raw = (packet.get("_seed") or {}).get("created")
            try:
                created_dt = datetime.fromisoformat(str(created_raw))
                if created_dt.tzinfo is None:
                    created_dt = created_dt.replace(tzinfo=timezone.utc)
                age = (datetime.now(timezone.utc) - created_dt).total_seconds()
                if age > self.max_packet_age_seconds or age < -60.0:
                    return {"status": "error", "message": "Stale or future-dated packet"}
            except (ValueError, TypeError):
                return {"status": "error", "message": "Invalid packet timestamp"}

        # 2. Anti-replay (mandatory pulse_id)
        pulse_id = packet.get("pulse_id")
        if not isinstance(pulse_id, str) or not pulse_id.strip() or len(pulse_id) > 128:
            logger.warning(f"[MESH] Missing or invalid pulse_id from {sender_url}")
            return {"status": "error", "message": "Missing or invalid pulse_id"}

        if pulse_id in self.seen_pulses:
            return {"status": "ignored", "message": "Already seen"}

        # v10.9.1 (C-2) : rate-limit par pair APRÈS authentification (le HMAC
        # reste vérifié en premier), AVANT la validation doctrinale — un flood
        # de pulses uniques signés ne doit pas consommer le CPU du guard ni
        # évacuer l'historique anti-replay (seen_pulses).
        now = time.monotonic()
        window = self._pulse_rate.setdefault(sender_url, deque())
        window.append(now)
        while window and window[0] < now - self._pulse_rate_window:
            window.popleft()
        if len(window) > self._pulse_rate_limit:
            logger.warning(f"[MESH] Rate limit exceeded for {sender_url}")
            return {"status": "rejected", "message": "Rate limit exceeded"}
        # v10.9.7 (stress expert 3-D) : éviction du plus ancien émetteur — le
        # clear() global réinitialisait les compteurs de TOUS les pairs dès
        # 1 025 émetteurs : un adversaire multi-comptes reprenait son budget
        # de flood gratuitement et réinitialisait la protection des autres.
        while len(self._pulse_rate) > 1024:
            oldest = min(self._pulse_rate, key=lambda k: self._pulse_rate[k][0] if self._pulse_rate[k] else float("inf"))
            del self._pulse_rate[oldest]

        # v10.9.1 (C-1) : validation stricte de la forme du paquet — ttl plafonné,
        # contenu borné, listes et champs identité typés. Un paquet signé dont la
        # forme est hors bornes est un paquet forgé ou buggé : rejet.
        content = packet.get("content", "")
        ttl_raw = packet.get("ttl")
        if ttl_raw is not None:
            try:
                ttl_val = int(ttl_raw)
            except (TypeError, ValueError):
                return {"status": "rejected", "message": "Invalid ttl type"}
            if ttl_val < 0 or ttl_val > _PULSE_MAX_TTL:
                return {"status": "rejected", "message": "ttl out of bounds"}
        if not isinstance(content, str) or len(content) > _PULSE_MAX_CONTENT:
            return {"status": "rejected", "message": "Invalid or oversized content"}
        modules_raw = packet.get("modules")
        if modules_raw is not None:
            if not isinstance(modules_raw, list) or len(modules_raw) > _PULSE_MAX_MODULES:
                return {"status": "rejected", "message": "Invalid modules"}
            for m in modules_raw:
                if not isinstance(m, str) or len(m) > _PULSE_MAX_FIELD:
                    return {"status": "rejected", "message": "Invalid module entry"}
        for identity_field in ("origin", "sender"):
            val = packet.get(identity_field)
            if val is not None and (not isinstance(val, str) or len(val) > _PULSE_MAX_FIELD):
                return {"status": "rejected", "message": f"Invalid {identity_field}"}

        self.seen_pulses.append(pulse_id)

        # 3. Doctrinal validation (Guard 18-layer) — content extrait au C-1
        verdict = self.guard.check(content)
        if not verdict.allowed:
            reason = "; ".join(verdict.reasons) if verdict.reasons else "Doctrinal violation"
            logger.warning(f"[MESH] Content rejected by Guard: {reason}")
            return {"status": "rejected", "message": reason}

        if verdict.review:
            return {"status": "rejected", "message": "guard_review"}

        # 4. Accept — ready for store-and-forward relay
        logger.info(f"[MESH] Packet {pulse_id} accepted. Ready for relay.")
        return {"status": "success"}

    def _sign_payload(self, payload: dict) -> dict:
        """Sign full payload with HMAC via SeedManager."""
        if hasattr(self.seed, "sign_payload"):
            return self.seed.sign_payload(payload, node_id=self.node_id, secret=self._mesh_secret)
        raise AttributeError("seed_manager must implement sign_payload()")

    def _verify_payload(self, packet: dict) -> bool:
        """Verify full-packet HMAC signature via SeedManager."""
        if not isinstance(packet, dict):
            return False
        if hasattr(self.seed, "verify_payload"):
            return bool(self.seed.verify_payload(packet, secret=self._mesh_secret))
        return False

    @staticmethod
    def _is_forbidden_ip(ip_str: str) -> bool:
        try:
            addr = ipaddress.ip_address(ip_str)
            v4 = addr
            if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
                v4 = addr.ipv4_mapped
            special_v4 = False
            if isinstance(v4, ipaddress.IPv4Address):
                # RFC 6598 CGNAT (100.64.0.0/10) and RFC 2544 benchmark
                # (198.18.0.0/15) are not covered by is_private/is_reserved on
                # every supported Python version — block them explicitly.
                special_v4 = v4 in ipaddress.ip_network("100.64.0.0/10") or v4 in ipaddress.ip_network("198.18.0.0/15")
            # v10.9.7 (stress expert 1-G) : v4 embarquée 6to4/Teredo/NAT64 —
            # certains stdlib (3.10.9) marquent ces préfixes is_global=True.
            embedded_bad = False
            if isinstance(addr, ipaddress.IPv6Address):
                emb = None
                try:
                    s6 = addr.sixto4
                except (ValueError, AttributeError):
                    s6 = None
                try:
                    ter = addr.teredo
                except (ValueError, AttributeError):
                    ter = None
                if s6 is not None:
                    emb = s6
                elif ter is not None:
                    emb = ter[1]
                elif addr in ipaddress.ip_network("64:ff9b::/96"):
                    emb = ipaddress.IPv4Address(int(addr) & 0xFFFFFFFF)
                if emb is not None:
                    embedded_bad = (
                        emb.is_private or emb.is_loopback or emb.is_link_local
                        or emb.is_reserved or emb.is_unspecified or emb.is_multicast
                        or emb in ipaddress.ip_network("100.64.0.0/10")
                        or emb in ipaddress.ip_network("198.18.0.0/15")
                    )
            return (
                addr.is_private
                or addr.is_loopback
                or addr.is_link_local
                or addr.is_multicast
                or addr.is_reserved
                or addr.is_unspecified
                or special_v4
                or embedded_bad
            )
        except ValueError:
            return True

    def _is_url_allowed(self, url: str) -> bool:
        """G4: SSRF protection via scheme, allowlist, and DNS/IP validation."""
        try:
            if not isinstance(url, str) or not url:
                return False
            parsed = urllib.parse.urlparse(url)
            if parsed.scheme.lower() not in ("http", "https"):
                return False
            if parsed.username or parsed.password:
                return False
            hostname = (parsed.hostname or "").lower()
            if not hostname or hostname not in self.allowed_domains:
                return False
            # Explicit local-mesh loopback hosts are allowed only when explicitly allowlisted
            if hostname in _LOOPBACK_HOSTS:
                return True
            # For non-loopback allowlisted domains, resolve DNS and block internal IPs
            port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
            infos = _socket.getaddrinfo(hostname, port, type=_socket.SOCK_STREAM)
            if not infos:
                return False
            for info in infos:
                sockaddr = info[4]
                if not sockaddr or self._is_forbidden_ip(sockaddr[0]):
                    return False
            return True
        except Exception:
            return False

    async def _http_post(self, url: str, payload: dict) -> Optional[dict]:
        """Secure HTTP POST with SSRF validation, no redirects, and bounded response."""
        if not self._is_url_allowed(url):
            logger.error(f"[MESH] URL not allowed: {url}")
            return None

        session = self._session
        ephemeral = False
        if not session:
            # No shared session (start() not called): open a short-lived one
            # with the guarded resolver so the SSRF policy still applies.
            if _SafeResolver is None:
                return None
            session = aiohttp.ClientSession(
                connector=aiohttp.TCPConnector(resolver=_SafeResolver(self._ip_allowed_for_host))
            )
            ephemeral = True

        try:
            async with session.post(
                url,
                json=payload,
                allow_redirects=False,
                timeout=aiohttp.ClientTimeout(total=self.http_timeout),
            ) as response:
                if 300 <= response.status < 400:
                    logger.warning(f"[MESH] Redirect HTTP {response.status} blocked for {url}")
                    return None
                if 200 <= response.status < 300:
                    try:
                        raw = await response.content.read(self.max_response_bytes + 1)
                    except aiohttp.ClientPayloadError:
                        # round-2: troncature/reset en pleine réponse -> échec,
                        # jamais un faux "success" sur un corps corrompu.
                        logger.warning(f"[MESH] Corrupted response payload from {url}")
                        return None
                    if len(raw) > self.max_response_bytes:
                        logger.warning(f"[MESH] Response exceeded {self.max_response_bytes} bytes from {url}")
                        return None
                    if not raw:
                        # v10.9.7 (stress expert 3-D) : un corps VIDE ou non
                        # JSON est un échec de protocole — le faux
                        # {"status": "success"} masquait les pannes réelles.
                        logger.warning(f"[MESH] Empty response body from {url}")
                        return None
                    try:
                        parsed = _json.loads(raw.decode("utf-8"))
                        if not isinstance(parsed, dict):
                            logger.warning(f"[MESH] Non-JSON response body from {url}")
                            return None
                        return parsed
                    except (ValueError, UnicodeDecodeError):
                        logger.warning(f"[MESH] Corrupted response body from {url}")
                        return None
                else:
                    logger.warning(f"[MESH] HTTP {response.status} from {url}")
                    return None
        except asyncio.TimeoutError:
            logger.warning(f"[MESH] Timeout to {url}")
            return None
        except Exception as e:
            logger.warning(f"[MESH] Network error to {url}: {e}")
            return None
        finally:
            if ephemeral:
                await session.close()


# ---------------------------------------------------------------------------
# Example usage (for documentation / testing)
# ---------------------------------------------------------------------------

async def _mesh_daemon_example():
    """Example of running a MeshDaemon (requires aiohttp)."""
    import os
    from zor_tee import seed, guard

    # 1. Initialize components (read secret from ZOR_HMAC_SECRET)
    seed_mgr = seed.SeedManager(secret_key=os.environ.get("ZOR_HMAC_SECRET"))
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

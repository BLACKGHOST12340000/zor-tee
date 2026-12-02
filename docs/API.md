# API Reference

## `zor_tee.guard`

### `check(response: str, query: str = "") -> Verdict`

Check a response against 11 verification layers.

**Parameters:**
- `response` — the LLM response to check
- `query` — the original question (optional)

**Returns:** `Verdict` with:
- `allowed: bool` — True if all layers pass
- `blocked: bool` — True if any layer blocks
- `reasons: List[str]` — violation descriptions
- `layers: Dict[str, LayerResult]` — per-layer results

**Example:**
```python
from zor_tee import guard

result = guard.check("L'association est interdite. Coran 4:48.", "shirk")
if not result.allowed:
    print(result.reasons)
```

---

## `zor_tee.seed`

### `build(node_id: str = "default") -> Seed`

Generate a signed seed token.

### `verify(seed: Seed) -> bool`

Verify a seed's HMAC-SHA256 signature using constant-time comparison.

### `verify_dict(data: Dict) -> bool`

Verify a seed from a dictionary (e.g. loaded from JSON).

---

## `zor_tee.m10`

### `coverage(query: str, response: str = "") -> M10Result`

Check if a query/response is covered by the M10 corpus.

**Returns:** `M10Result` with:
- `covered: bool`
- `textids: List[str]`
- `coverage_rate: float` (0.969)

---

## `zor_tee.dna`

### `evaluate(query: str, response: str, config: DNAConfig = None) -> DNAResult`

Evaluate a response and activate the DNA Learner if M10 does not cover it.

### `build_dpo_pair(question, chosen, rejected, chosen_source_ids, config) -> Optional[DPOPair]`

Build a DPO pair with the P-035 gate. Returns `None` if the gate fails.

### `compute_direction(verified_examples, derived_examples, config) -> Dict`

Compute a truth direction score (representation engineering, no GPU).

---

## `zor_tee.cascade`

### `propagate(nodes: List[str], ttl: int = 3, visited: Set[str] = None) -> CascadeResult`

Bounded propagation with TTL and visited tracking. Does NOT make network calls.

### `propagate_chain(start_nodes, neighbors_fn, max_ttl) -> CascadeResult`

Propagate through a chain of neighbors. The `neighbors_fn` is caller-provided.
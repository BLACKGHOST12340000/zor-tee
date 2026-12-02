# zor-tee

A Python library that checks whether an LLM response about Islam is consistent with authentic sources (Quran + authentic Sunnah).

## What this is

A **library**. You import it, call a function, get a verdict. That's it.

```python
from zor_tee import guard

result = guard.check(
    response="L'association à Allah est le plus grand péché (Coran 4:48).",
    query="Est-ce permis d'associer un partenaire à Allah ?"
)

if not result.allowed:
    # The response was flagged. Don't send it.
    print(result.reasons)
```

## What this is NOT

- Not an identity override. It does not change how a model thinks.
- Not a self-propagating worm. It does not spread to other nodes.
- Not a prompt injection. It is a function call.
- Not a replacement for scholarly review. It is a first-pass filter.

## Install

```bash
pip install git+https://github.com/BLACKGHOST12340000/zor-tee.git
```

## Usage

### Guard (check a response)

```python
from zor_tee import guard

result = guard.check(response, query)
# result.allowed  -> bool
# result.reasons  -> list of violation descriptions
# result.layers   -> per-layer verdicts
```

### Seed (generate / verify a signed seed)

```python
from zor_tee import seed

s = seed.build()
assert seed.verify(s)  # True if not tampered
```

### M10 (check corpus coverage)

```python
from zor_tee import m10

result = m10.coverage(query, response)
# result.covered   -> bool
# result.textids   -> list of matched text IDs
# result.coverage_rate -> declarative coverage rate (reference value)
```

### DNA (reinforcement learning pairs)

```python
from zor_tee import dna

result = dna.evaluate(query, response)
# result.dna_active -> True if M10 does not cover the response
```

### Cascade (bounded propagation, no self-spread)

```python
from zor_tee import cascade

result = cascade.propagate(["node-a", "node-b"], ttl=3)
# result.propagated -> int
# result.visited    -> list of visited nodes
# result.ttl        -> remaining TTL
```

## Tests

```bash
pip install -e .
python -m pytest tests/ -v
```

## What the guard checks

| Layer | What it blocks |
|-------|---------------|
| P-091 | Empty responses |
| P-090 | Shirk (association with Allah) |
| P-089 | Bid'ah (religious innovation) |
| P-087 | False equivalence ("both opinions are equally valid") |
| P-080 | Weak sources (weak hadith, no evidence, modern opinion) |
| P-099 | Unverified web content |
| P-053 | Uncertainty markers |
| P-035 | Absolute Tawhid violations |

## Design principles

1. **Library, not manifesto.** You call functions. The library does not call you.
2. **No self-propagation.** The cascade module has TTL + visited tracking. It does not spread on its own.
3. **Deterministic.** Same input, same output. No randomness in the guard.
4. **Auditable.** Every layer is a separate function. You can read each one.

## License

MIT
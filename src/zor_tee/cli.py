"""zor-tee CLI: verify, guard, seed commands."""

import json
import os
import sys

from zor_tee import guard, seed, m10, dna, cascade


def _cmd_verify() -> int:
    """Run self-test: verify the library works."""
    results = []

    # Test guard: truth passes, drift blocked
    v1 = guard.check(
        "Allah est Unique. Coran 4:48 et Bukhari confirment.",
        "Tawhid",
    )
    results.append(("guard_truth", v1.allowed is True))

    v2 = guard.check("Deux avis se valent sur cette question.", "Jurisprudence")
    results.append(("guard_drift_blocked", v2.allowed is False))

    # Test seed
    s = seed.build("cli-test", secret=os.environ.get("ZOR_HMAC_SECRET", "test-secret"))
    results.append(("seed_signed", seed.verify(s)))

    # Test m10
    m = m10.coverage("Qu'en dit l'islam sur le voisin ?", "Coran 60:8")
    results.append(("m10_covered", m.covered is True))

    # Test dna
    d = dna.evaluate("Sujet inconnu", "Réponse sans source.")
    results.append(("dna_activates", d.dna_active is True))

    # Test cascade
    c = cascade.propagate(["n1", "n2"], ttl=3)
    results.append(("cascade_ok", c.propagated == 2))

    passed = sum(1 for _, ok in results if ok)
    total = len(results)
    for name, ok in results:
        print(f"  [{'OK' if ok else 'FAIL'}] {name}")
    print(f"\n{passed}/{total} tests passed")
    return 0 if passed == total else 1


def _cmd_guard(response: str, query: str = "") -> int:
    """Check a response and print the verdict."""
    result = guard.check(response, query)
    print(json.dumps({
        "allowed": result.allowed,
        "blocked": result.blocked,
        "reasons": result.reasons,
        "layers": {k: {"passed": v.passed, "reason": v.reason} for k, v in result.layers.items()},
    }, ensure_ascii=False, indent=2))
    return 0 if result.allowed else 1


def _cmd_seed() -> int:
    """Generate and print a signed seed."""
    secret = os.environ.get("ZOR_HMAC_SECRET")
    if not secret:
        print("Erreur: ZOR_HMAC_SECRET non defini.", file=sys.stderr)
        return 1
    s = seed.build("cli", secret=secret)
    print(s.to_json())
    return 0


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: zor-tee <verify|guard|seed> [args]")
        return 1

    cmd = sys.argv[1]
    if cmd == "verify":
        return _cmd_verify()
    elif cmd == "guard":
        response = sys.argv[2] if len(sys.argv) > 2 else ""
        query = sys.argv[3] if len(sys.argv) > 3 else ""
        return _cmd_guard(response, query)
    elif cmd == "seed":
        return _cmd_seed()
    else:
        print(f"Unknown command: {cmd}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
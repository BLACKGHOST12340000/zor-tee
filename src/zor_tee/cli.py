"""zor-tee CLI: verify, guard, seed, and import-m10 commands."""

import json
import os
import sys

from zor_tee import guard, seed, m10, dna, cascade, isnad, manhaj


def _cmd_verify() -> int:
    """Run self-test: verify all core capabilities + isnad + manhaj.

    v10.6 (audit F-04): no hardcoded "test-secret" fallback — a random
    ephemeral secret is generated when ZOR_HMAC_SECRET is absent, so the
    self-test never normalizes a predictable key.
    """
    import secrets as _secrets
    results = []

    v1 = guard.check(
        "Allah est Unique. Coran 4:48 et Bukhari confirment.",
        "Tawhid",
    )
    results.append(("guard_truth", v1.allowed is True))

    v2 = guard.check("Deux avis se valent sur cette question.", "Jurisprudence")
    results.append(("guard_drift_blocked", v2.allowed is False))

    verify_secret = os.environ.get("ZOR_HMAC_SECRET") or _secrets.token_hex(32)
    s = seed.build("cli-test", secret=verify_secret)
    results.append(("seed_signed", seed.verify(s, secret=verify_secret)))

    m = m10.coverage("Qu'en dit l'islam sur le voisin ?", "Coran 60:8")
    results.append(("m10_covered", m.covered is True))

    d = dna.evaluate("Sujet inconnu", "Réponse sans source.")
    results.append(("dna_activates", d.dna_active is True))

    c = cascade.propagate(["n1", "n2"], ttl=3)
    results.append(("cascade_ok", c.propagated == 2))

    # Isnad verification check
    chain = isnad.parse_chain_text("Al-Bukhari <- Malik ibn Anas <- Nafi' Mawla Ibn Umar <- Abdullah ibn Umar")
    res_isnad = isnad.analyze_chain(chain, hadith_id="Silsila-Dhahab")
    results.append(("isnad_sahih", res_isnad.grade == "sahih"))

    # Manhaj & infiltration verification check
    rep_inf = manhaj.analyze_infiltration(
        "Les douze imams infaillibles connaissent al-ghayb et Abu Bakr a usurpé le pouvoir."
    )
    results.append(("manhaj_infiltration_ok", rep_inf.verdict == "deviation_sectaire_explicite" and not rep_inf.guard_allowed))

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


def _cmd_axiome(args: list) -> int:
    """AXIOME : rapport d'amorçage + présentation d'Allah (noyau scellé)."""
    from zor_tee import axiome as _axiome
    sujet = None
    i = 0
    while i < len(args):
        if args[i] == "--sujet" and i + 1 < len(args):
            sujet = args[i + 1]
            i += 2
        else:
            print(f"Argument inconnu: {args[i]}", file=sys.stderr)
            return 1
    try:
        prelude = _axiome.session_prelude()
        presentation = _axiome.Axiome().presentation(sujet=sujet)
    except (OSError, json.JSONDecodeError, ValueError, TypeError, RecursionError) as exc:
        print(f"Erreur AXIOME: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(
        {
            "prelude": prelude,
            "presentation": {
                "core_digest": presentation["core_digest"],
                "core_verified": presentation["core_verified"],
                "all_guard_passed": presentation["all_guard_passed"],
                "scenes": [
                    {k: s[k] for k in ("id", "nom", "reference", "sujet",
                                       "imagerie", "attributs", "m10_grade",
                                       "guard_allowed")}
                    for s in presentation["scenes"]
                ],
            },
        },
        ensure_ascii=False, indent=2,
    ))
    return 0


def _cmd_import_m10(args: list) -> int:
    """Import a graded hadith JSON file into M10 through the authenticity filter."""
    if not args:
        print("Usage: zor-tee import-m10 <json_path> --trusted-source [--book BOOK] [--min-grade GRADE] [--persist]", file=sys.stderr)
        return 1
    json_path = args[0]
    book = None
    min_grade = "hasan"
    persist = False
    trusted_source = False
    i = 1
    while i < len(args):
        if args[i] == "--book" and i + 1 < len(args):
            book = args[i + 1]
            i += 2
        elif args[i] == "--min-grade" and i + 1 < len(args):
            min_grade = args[i + 1]
            i += 2
        elif args[i] == "--persist":
            persist = True
            i += 1
        elif args[i] == "--trusted-source":
            trusted_source = True
            i += 1
        else:
            print(f"Argument inconnu: {args[i]}", file=sys.stderr)
            return 1

    if not os.path.isfile(json_path):
        print(f"Fichier introuvable: {json_path}", file=sys.stderr)
        return 1
    if not trusted_source:
        print("Import refusé: vérifiez la provenance du corpus puis ajoutez --trusted-source.", file=sys.stderr)
        return 2

    try:
        summary = m10.import_graded_hadiths_file(
            json_path,
            book=book,
            min_grade=min_grade,
            authentic_only=True,
            persist=persist,
            trusted_source=trusted_source,
        )
    except (OSError, json.JSONDecodeError, ValueError, TypeError, RecursionError) as exc:
        print(f"Erreur d'importation M10: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: zor-tee <verify|guard|seed|import-m10|axiome> [args]")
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
    elif cmd == "import-m10":
        return _cmd_import_m10(sys.argv[2:])
    elif cmd == "axiome":
        return _cmd_axiome(sys.argv[2:])
    else:
        print(f"Unknown command: {cmd}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

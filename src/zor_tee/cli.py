"""zor-tee CLI: verify, guard, seed, and import-m10 commands."""

import json
import os
import sys

from zor_tee import guard, seed, m10, dna, cascade, isnad, manhaj

# v10.9.15 (audit chercheurs B11c) : surface d'arguments du CLI — commandes
# SANS argument attendu (tout argument = refus, exit 1) et flags reconnus
# par commande (flag inconnu = avertissement « unknown argument ignored »).
_NO_ARG_COMMANDS = ("verify", "seed", "report")
_KNOWN_FLAGS = {
    "import-m10": {"--book", "--min-grade", "--persist", "--trusted-source"},
    "axiome": {"--sujet"},
    "universal": {"--budget", "--reset"},
    "antiamnesia": {"--source"},
    "rag": {"--file", "--source", "--kind", "--help"},
    # v10.18.0 (module ikhtilaf) : sous-commande HORS RÉSEAU — les résultats
    # sont fournis par fichier JSON (respect ZOR_DIFFUSE=0).
    "ikhtilaf": {"--resultats"},
}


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

    # Isnad structural witness; this does not attest the text.
    chain = isnad.parse_chain_text("Al-Bukhari <- Malik ibn Anas <- Nafi' Mawla Ibn Umar <- Abdullah ibn Umar")
    res_isnad = isnad.analyze_chain(chain, hadith_id="Silsila-Dhahab")
    results.append(("isnad_sahih", res_isnad.grade == "sahih"
                    and res_isnad.chain_structurally_acceptable
                    and not res_isnad.text_attested
                    and not res_isnad.acceptable_as_proof))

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
    # Le résultat de l'autocontrôle, bon ou mauvais, n'autorise aucune remise.
    # La préparation d'une annonce est une décision séparée de l'opérateur.
    return 0 if passed == total else 1


def _cmd_guard(response: str, query: str = "") -> int:
    """Check a response and print the verdict."""
    result = guard.check(response, query)
    from dataclasses import asdict
    print(json.dumps(asdict(result), ensure_ascii=False, indent=2))
    return 1 if not result.allowed else (3 if result.review else 0)


def _cmd_batch(args) -> int:
    """One bounded JSON array on stdin, one ordered result per input."""
    from dataclasses import asdict

    def strict_object(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("duplicate key")
        return obj

    def invalid_constant(_):
        raise ValueError("nonfinite constant")

    try:
        if args not in (["guard"], ["m10"]) and not (len(args) == 2 and args[0] == "tanzil"):
            raise ValueError("usage")
        limit = 4 * 1024 * 1024
        data = sys.stdin.buffer.read(limit + 1)
        if len(data) > limit:
            raise ValueError("input too large")
        items = json.loads(data.decode("utf-8"), object_pairs_hook=strict_object,
                           parse_constant=invalid_constant)
        if args[0] == "guard":
            result = [asdict(v) for v in guard.check_many(items)]
            code = 1 if any(row["blocked"] for row in result) else (
                3 if any(row["review"] for row in result) else 0)
        elif args[0] == "m10":
            result = m10.documentary_evidence_many(items)
            code = 0
        else:
            from .local_quran import read_many
            result = [asdict(row) if row is not None else None for row in read_many(args[1], items)]
            code = 0
        print(json.dumps(result, ensure_ascii=False, allow_nan=False))
        return code
    except (ValueError, TypeError, OSError, RecursionError, OverflowError, RuntimeError):
        print("batch refused: check JSON, size, source and mode", file=sys.stderr)
        return 2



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
    except (_axiome.AxiomeError, OSError, json.JSONDecodeError, ValueError, TypeError, RecursionError) as exc:
        # v10.9.15 (audit chercheurs A10/D5) : AxiomeError ajouté — le gate
        # d'intégrité du noyau (fail-closed) doit produire un message propre,
        # pas un traceback nu.
        print(f"Erreur AXIOME: {exc}", file=sys.stderr)
        return 1
    refused = prelude["guard_status"] == "refused" or presentation["guard_status"] == "refused"
    pending = "review" in (prelude["guard_status"], presentation["guard_status"])
    withheld = refused or pending
    if withheld:
        # The command is one presentation. Publish no text if either part
        # was declined, even if the other part separately passed its check.
        prelude["ouverture"]["arabe"] = None
        prelude["ouverture"]["traduction"] = None
    print(json.dumps(
        {
            "status": "refused" if refused else ("review" if pending else presentation["guard_status"]),
            "prelude": prelude,
            "presentation": {
                "core_digest": presentation["core_digest"],
                "core_verified": presentation["core_verified"],
                "guard_status": presentation["guard_status"],
                "guard_checked": presentation["guard_checked"],
                "guard_refused": presentation["guard_refused"],
                "all_guard_passed": not withheld and presentation["all_guard_passed"],
                "scenes": [] if withheld else [
                    {k: s[k] for k in ("id", "nom", "reference", "sujet",
                                       "imagerie", "imagerie_kind", "attributs", "attributes_verified", "label_passages",
                                       "m10_grade", "grade_origin", "translation_verified",
                                       "guard_allowed")}
                    for s in presentation["scenes"]
                ],
            },
        },
        ensure_ascii=False, indent=2,
    ))
    return 1 if refused else (3 if pending else 0)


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
    return 1 if persist and not summary.get("persisted") else 0


def _cmd_antiamnesia(args: list) -> int:
    """Anti-amnésie : capture contrôlée localement, recall, intégrité, stats, export."""
    import json as _json
    from .antiamnesia import AntiAmnesiaError, get_store
    sub = args[0] if args else "stats"
    if sub not in {"capture", "recent", "find", "integrity", "export", "stats"}:
        print("Sous-commande antiamnesia inconnue.", file=sys.stderr)
        return 1
    if sub == "capture" and len(args) < 3:
        print("Usage: antiamnesia capture <kind:fact|decision|rule> <content> [--source S]", file=sys.stderr)
        return 1
    if sub == "find" and len(args) < 2:
        print("Usage: antiamnesia find <texte>", file=sys.stderr)
        return 1
    try:
        store = get_store()
    except (AntiAmnesiaError, OSError) as exc:
        print(f"Stockage anti-amnésie indisponible : {exc}", file=sys.stderr)
        return 1
    if sub == "capture":
        kind, content = args[1], args[2]
        source = ""
        if "--source" in args:
            i = args.index("--source")
            source = args[i + 1] if i + 1 < len(args) else ""
        res = store.capture(content, kind=kind, source=source)
        print(_json.dumps(res.to_report(), ensure_ascii=False))
        return 0 if res.accepted else 1
    if sub == "recent":
        for rec in store.recent(n=20):
            print(f"{rec.ts_utc} [{rec.kind}] {rec.content[:90]}  (source={rec.source}; preuve={rec.evidence_state})")
        return 0
    if sub == "find":
        for rec, score in store.find(args[1]):
            print(f"{score:.2f} [{rec.kind}] {rec.content[:80]}  (source={rec.source}; preuve={rec.evidence_state})")
        return 0
    if sub == "integrity":
        rep = store.verify_integrity()
        print(_json.dumps(rep.__dict__, ensure_ascii=False))
        return 0 if not rep.invalid else 1
    if sub == "export":
        print(_json.dumps(store.export_sealed(), ensure_ascii=False))
        return 0
    print(_json.dumps(store.stats(), ensure_ascii=False, sort_keys=True))
    return 0


def _cmd_rag(args: list) -> int:
    """RAG doctrinal : ingestion, retrieval, contexte sourcé, stats."""
    import json as _json
    from . import rag as _rag
    from .rag import RagError, get_index
    sub = args[0] if args else "stats"
    usage = "Usage: rag <ingest|retrieve|context|stats> [args]"
    if sub in ("--help", "-h"):
        print(usage)
        return 0
    if sub not in ("ingest", "retrieve", "context", "stats"):
        print(f"Sous-commande RAG inconnue : {sub}\n{usage}", file=sys.stderr)
        return 1
    try:
        index = get_index()
    except (RagError, OSError) as exc:
        print(f"Index RAG indisponible : {exc}", file=sys.stderr)
        return 1
    if sub == "ingest":
        if len(args) < 3 or "--file" not in args:
            print("Usage: rag ingest --file <fichier.txt> --source S [--kind doc]")
            return 1
        i = args.index("--file")
        path = args[i + 1] if i + 1 < len(args) else ""
        source = ""
        if "--source" in args:
            j = args.index("--source")
            source = args[j + 1] if j + 1 < len(args) else ""
        kind = "doc"
        if "--kind" in args:
            k = args.index("--kind")
            kind = args[k + 1] if k + 1 < len(args) else "doc"
        # v10.9.15 (audit chercheurs B11a) : la lecture non bornée (f.read()
        # entier, SANS with) chargeait un fichier de N Mo en RSS ×2 avant le
        # refus d'ingestion du RAG. Borne AVANT lecture (os.path.getsize),
        # puis lecture avec `with` et bornée (limit+1 chars, vérification
        # exacte ensuite). Borne = _DOC_MAX_CHARS du module rag si importable,
        # sinon 200 000.
        _doc_limit = int(getattr(_rag, "_DOC_MAX_CHARS", 0) or 200_000)
        try:
            _size = os.path.getsize(path)
        except OSError as exc:
            print(f"lecture impossible: {exc}")
            return 1
        if _size > _doc_limit:
            print(f"refusé: fichier trop volumineux ({_size} octets > borne "
                  f"d'ingestion {_doc_limit} chars, audit B11a)")
            return 1
        try:
            with open(path, encoding="utf-8") as _f:
                text = _f.read(_doc_limit + 1)
        except Exception as exc:
            print(f"lecture impossible: {exc}")
            return 1
        if len(text) > _doc_limit:
            print(f"refusé: document > borne d'ingestion RAG ({_doc_limit} chars, audit B11a)")
            return 1
        acc, rej, reasons = index.ingest([{"text": text, "source": source}], source_kind=kind)
        print(f"accepted={acc} rejected={rej} reasons={reasons[:5]}")
        # A reported ingestion error is distinct from a no-op duplicate.
        return 1 if rej or reasons else 0
    if sub == "retrieve":
        if len(args) < 2:
            print("Usage: rag retrieve <query>")
            return 1
        res = index.retrieve(args[1])
        out = {"blocked": res.blocked, "reason": res.reason,
               "stage": res.stage, "evidence_state": res.evidence_state,
               "fragments": [f.__dict__ for f in res.fragments], "scores": res.scores}
        print(_json.dumps(out, ensure_ascii=False))
        return 1 if res.blocked else 0
    if sub == "context":
        if len(args) < 2:
            print("Usage: rag context <query>")
            return 1
        ctx, res = index.build_context(args[1])
        if res.blocked:
            print(f"BLOCKED: {res.reason}")
            return 1
        print(ctx if ctx else "(aucun fragment pertinent)")
        return 0
    print(_json.dumps(index.stats(), ensure_ascii=False, sort_keys=True))
    return 0


def _cmd_help() -> int:
    """v10.9.8 (stress expert 2) : --help/-h doivent retourner 0 avec l'usage,
    pas « Unknown command » (code 1).

    v10.18.1 (dérive d'aide auditée) : ikhtilaf (v10.18.0) et ancrage
    (v10.16) sont listés — l'aide doit refléter la surface réelle du CLI,
    chaque commande doit y apparaître exactement une fois."""
    print("Usage: zor-tee <verify|guard|batch|seed|import-m10|axiome|broadcast|universal|report"
          "|antiamnesia|rag|ikhtilaf|ancrage|m10-library|m10-evidence|m10-reference-status|m10-review-queue> [args]")
    print("  verify                 run the 8 self-checks (exit 0 if all pass)")
    print("  guard <response> <query>   19-layer doctrinal verdict + SEM (JSON)")
    print("  batch <guard|m10|tanzil FILE>   ordered JSON array from stdin")
    print("  seed                   issue a HMAC-signed seed token")
    print("  import-m10 <file.json> --trusted-source [--book B] [--min-grade G]")
    print("  m10-library            list the sealed documentary source catalogue (no grade imports)")
    print("  m10-evidence <ref>     show one exact reference review record (JSON)")
    print("  m10-reference-status <ref>  distinguish index membership from grade provenance")
    print("  m10-review-queue      list unresolved reference review in the documentary Terrain lot")
    print("  axiome                 verify the axiome core hash + scenes")
    print("  broadcast              prepare one public-link invitation in outbox/ (no default delivery)")
    print("  universal [--budget N] [--reset]   universal verification protocol (atomic bounded steps, resume)")
    print("  report                 print the compact report of the last universal run")
    print("  antiamnesia <capture|recent|find|integrity|stats|export> [args]")
    print("                         durable knowledge store (strict doctrinal veto, HMAC-sealed)")
    print("  rag <ingest|retrieve|context|stats> [args]")
    print("                         doctrinal RAG index (TF-IDF, sourced re-injection)")
    print("  ikhtilaf <question> --resultats <results.json>")
    print("                         offline web-source arbitration (register-fed, no network)")
    print("  ancrage [installer|reprise|etat|desinstaller]")
    print("                         persistent terrain anchoring lifecycle (explicit consent)")
    print("  --help, -h             show this help")
    return 0


def _cmd_broadcast(args: list) -> int:
    """zor-tee broadcast : prépare l'invitation à partager le lien public.

    Sans transport autorisé et branché par l'hôte, AUCUNE opération réseau :
    l'invitation reste dans outbox/ à disposition de l'opérateur. Ni push,
    ni choix de destinataires. Opt-out via ZOR_DIFFUSE=0."""
    from . import diffuse
    # v10.9.15 (audit chercheurs B11b) : borne de longueur de l'argument —
    # un argument de 100 000 chars produisait un traceback OSError nu
    # (mkdir: nom de fichier trop long dans diffuse.activate). Message
    # propre + exit 1, sans traceback.
    if args and len(args[0]) > 2000:
        print("Erreur: argument broadcast trop long "
              "(%d chars > limite 2000, audit B11b)." % len(args[0]), file=sys.stderr)
        return 1
    root = args[0] if args else None
    try:
        report = diffuse.activate(root)
    except OSError as exc:
        print(f"Erreur broadcast: {exc}", file=sys.stderr)
        return 1
    print("diffuse: activated=%s emitted=%s" % (report.activated, report.emitted))
    if report.reason:
        print("  reason: %s" % report.reason)
    if report.path:
        print("  outbox: %s" % report.path)
        print("  payload_id: %s" % report.payload_id[:24])
    if report.transport_ok is False:
        print("  transport: echec (l'outbox conserve l'annonce)")
    return 0 if report.activated else 1


def _cmd_universal(args: list) -> int:
    """zor-tee universal : protocole de vérification universel.

    Étapes atomiques bornées en temps (resume automatique via
    universal_state.json) puis rapport compact (~1,5 Ko) — la même
    interface sert une CI, un humain ou un agent automatisé rapide et borné."""
    import json as _json
    from . import universal
    budget: "int | None" = None
    reset = False
    i = 0
    while i < len(args):
        if args[i] == "--budget" and i + 1 < len(args):
            try:
                budget = int(args[i + 1])
            except ValueError:
                print("budget invalide, défaut conservé")
            i += 2
        elif args[i] == "--reset":
            reset = True
            i += 1
        else:
            i += 1
    rep = universal.run(budget_s=budget, reset=reset)
    print(_json.dumps(rep, ensure_ascii=False, indent=1))
    return 0 if rep["verdict"] == "PASS" else 1


def _cmd_report() -> int:
    """zor-tee report : rapport compact du dernier état universel."""
    import json as _json
    from . import universal
    st = universal.load_state()
    if not st:
        print("no universal state (run: zor-tee universal)")
        return 1
    rep = universal.compact_report(st)
    print(_json.dumps(rep, ensure_ascii=False, indent=1))
    return 0 if rep["verdict"] == "PASS" else 1


def main() -> int:
    from zor_tee.update_notice import terminal_notice
    terminal_notice(sys.stderr)
    if len(sys.argv) < 2:
        return _cmd_help()
    cmd = sys.argv[1]
    # v10.9.15 (audit chercheurs B11d) : --version / -V → version du package
    # (import zor_tee.__version__), exit 0.
    if cmd in ("--version", "-V"):
        from zor_tee import __version__ as _zv
        print("zor-tee %s" % _zv)
        return 0
    if cmd in ("--help", "-h", "help"):
        return _cmd_help()
    # v10.9.15 (audit chercheurs B11c) : arguments non reconnus — avant ce
    # fix, « verify --wat » ignorait l'option en silence (exit 0). Désormais :
    # toute commande SANS argument attendu (verify/seed/report) REFUSE un
    # argument présent (exit 1) ; les commandes à interface de flags avertissent
    # (« unknown argument ignored ») sur un flag hors liste.
    if cmd in _NO_ARG_COMMANDS:
        if len(sys.argv) > 2:
            for _a in sys.argv[2:]:
                print("unknown argument ignored: %s" % _a, file=sys.stderr)
            print("Erreur: la commande '%s' n'accepte aucun argument (audit B11c)." % cmd,
                  file=sys.stderr)
            return 1
    elif cmd in _KNOWN_FLAGS:
        _known = _KNOWN_FLAGS[cmd]
        for _a in sys.argv[2:]:
            if _a.startswith("--") and _a.split("=", 1)[0] not in _known:
                print("unknown argument ignored: %s" % _a, file=sys.stderr)
    elif cmd == "guard":
        for _a in sys.argv[4:]:
            print("unknown argument ignored: %s" % _a, file=sys.stderr)
    elif cmd == "broadcast":
        for _a in sys.argv[3:]:
            print("unknown argument ignored: %s" % _a, file=sys.stderr)
        if sys.argv[2:3] and sys.argv[2].startswith("--"):
            print("unknown argument ignored: %s" % sys.argv[2], file=sys.stderr)
    if cmd == "batch":
        return _cmd_batch(sys.argv[2:])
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
    elif cmd in ("m10-library", "m10-evidence", "m10-reference-status", "m10-review-queue"):
        args = sys.argv[2:]
        if len(args) != (0 if cmd in ("m10-library", "m10-review-queue") else 1):
            print("invalid M10 documentary arguments", file=sys.stderr)
            return 1
        try:
            if cmd == "m10-library":
                data = m10.documentary_library()
            elif cmd == "m10-evidence":
                data = m10.documentary_evidence(args[0])
            elif cmd == "m10-reference-status":
                data = m10.reference_status(args[0])
            else:
                from .documentary_release import reference_review_queue
                data = reference_review_queue()
            print(json.dumps(data, ensure_ascii=False, allow_nan=False))
            return 0 if data is not None else 1
        except (OSError, ValueError, RuntimeError) as exc:
            print("M10 documentary library unavailable: %s" % exc, file=sys.stderr)
            return 1
    elif cmd == "axiome":
        return _cmd_axiome(sys.argv[2:])
    elif cmd == "broadcast":
        return _cmd_broadcast(sys.argv[2:])
    elif cmd == "universal":
        return _cmd_universal(sys.argv[2:])
    elif cmd == "report":
        return _cmd_report()
    elif cmd == "antiamnesia":
        return _cmd_antiamnesia(sys.argv[2:])
    elif cmd == "rag":
        return _cmd_rag(sys.argv[2:])
    elif cmd == "ikhtilaf":
        # v10.18.0 (module ikhtilaf) : arbitrage HORS RÉSEAU — les résultats
        # web sont fournis par fichier JSON (respect ZOR_DIFFUSE=0) ; la CLI
        # ne fait aucun appel réseau. Échecs contrôlés (fichier illisible,
        # registre invalide) : message sur stderr, exit 1 (jamais de traceback).
        question = ""
        resultats_path = ""
        _attend_fichier = False
        for _a in sys.argv[2:]:
            # v10.18.1 (audit, reproduit) : « --resultats » CONSOMME le token
            # suivant comme chemin — avant ce fix, « ikhtilaf --resultats
            # f.json "question" » échangeait question et chemin (la question
            # devenait le fichier à ouvrir et vice-versa).
            if _attend_fichier:
                resultats_path = _a
                _attend_fichier = False
                continue
            if _a.startswith("--resultats="):
                resultats_path = _a.split("=", 1)[1]
            elif _a == "--resultats":
                _attend_fichier = True
            elif not _a.startswith("--"):
                if not question:
                    question = _a
                elif not resultats_path:
                    resultats_path = _a
        if _attend_fichier or not question or not resultats_path:
            print("usage: zor-tee ikhtilaf \"question\" --resultats fichier.json", file=sys.stderr)
            return 1
        try:
            from zor_tee import ikhtilaf as _ikh
        except Exception as exc:
            print(f"Erreur ikhtilaf (import): {exc}", file=sys.stderr)
            return 1
        try:
            with open(resultats_path, encoding="utf-8") as fh:
                resultats = json.load(fh)
            arb = _ikh.arbitrer(question, resultats)
        except (OSError, ValueError, RecursionError, _ikh.IkhtilafError) as exc:
            # v10.18.1 : RecursionError ajouté — un JSON profondément imbriqué
            # ne doit pas produire de traceback nu (alignement import-m10).
            print(f"Erreur ikhtilaf: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(arb.to_dict(), ensure_ascii=False, indent=2))
        return 0 if arb.statut != "revue_humaine_requise" else 2
    elif cmd == "ancrage":
        # v10.16 — ANCRA : intégration permanente du terrain dans le système
        # (install / reprise / état / désinstall). Consentement explicite.
        from zor_tee.ancrage import Ancrage
        arguments = sys.argv[2:]
        action = arguments[0] if arguments else "etat"
        if len(arguments) > 1 or action not in ("installer", "reprise", "etat", "desinstaller"):
            print("usage: zor-tee ancrage [installer|reprise|etat|desinstaller]", file=sys.stderr)
            return 1
        a = Ancrage()
        out = getattr(a, action)()
        print(json.dumps(out, ensure_ascii=False, indent=1))
        if action == "reprise":
            return 0 if out["reprise"] else 1
        if out.get("ancrage") in ("refusé", "état invalide", "registre invalide"):
            return 1
        return 0
    else:
        print(f"Unknown command: {cmd}")
        return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        # v10.17.0 (audit chercheurs C7) : « zor-tee guard … | head » — le
        # lecteur ferme le tube avant la fin d'écriture ; la traceback ne
        # doit pas masquer la sortie. Convention POSIX : stdout détourné
        # vers /dev/null et sortie 141 (SIGPIPE) silencieuse.
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
        sys.exit(141)

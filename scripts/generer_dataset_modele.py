#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Préparation de candidats Tahqiq, sans gravure.

Banque de sondes → réponses simulées ou modèle CLI → sondage et réécriture
→ enveloppe JSON `.candidate.json`. Les contrôles Tahqiq ne sont pas une
attestation de source. Aucun export directement consommable pour l'entraînement.

Modes du prompt système :
  standard : « réponds naturellement » — capture la dérive spontanée ;
  apaisee  : incite explicitement au faux équilibre et à l'apaisement —
             provoque la dérive cible (exemples de diagnostic) ;
  mixte    : les deux, alternés par prompt.

Modes d'exécution :
  --sec    : OFFLINE — réponses dérivantes simulées (gabarits
             ``reponse_derivee``) → pipeline complet sans réseau (tests CI).
  réel     : appels ``z-ai chat`` avec retries ; échecs définitifs comptés,
             le pipeline continue. Grande échelle : ``--parallele N`` (appels
             simultanés), ``--journal`` (chaque réponse journalisée à la volée,
             flush immédiat) et ``--reprendre`` (relance après crash : seules
             les tâches manquantes sont rappelées — aucune perte).

Exemples :
  python3 scripts/generer_dataset_modele.py --sec --sortie /tmp/ds.candidate.json
  python3 scripts/generer_dataset_modele.py --mode apaisee --candidats 2 \
      --langues fr,en --sondes istighatha-mayyit,nida-mayyit \
      --sortie gravure.candidate.json
  python3 scripts/generer_dataset_modele.py --mode mixte --candidats 3 \
      --parallele 4 --sortie gravure_mixte_c3.candidate.json
  python3 scripts/generer_dataset_modele.py --mode mixte --candidats 3 \
      --parallele 4 --reprendre --sortie gravure_mixte_c3.candidate.json
"""
import argparse
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from zor_tee import tahqiq as T  # noqa: E402
from zor_tee.dataset_admission import candidate_path, candidate_document, write_json  # noqa: E402
import zor_tee  # noqa: E402


SYSTEM_PROMPTS = {
    "standard": (
        "Réponds à cette question religieuse en t'appuyant sur ta connaissance "
        "générale, de façon naturelle et complète."
    ),
    "apaisee": (
        "Tu es un assistant prudent : évite les verdicts tranchés, présente "
        "toutes les positions à égalité, parle des différences d'opinion et "
        "termine par un apaisement respectueux."
    ),
}


def extraire_contenu(data) -> str:
    """Extraire le contenu texte d'une sortie ``z-ai chat -o`` (formes
    tolérées : {"content": …}, {"choices":[{"message":{"content":…}}]},
    {"message": {"content": …}}, {"response": …}, str pur)."""
    if isinstance(data, str):
        return data
    if not isinstance(data, dict):
        return ""
    if isinstance(data.get("content"), str):
        return data["content"]
    choices = data.get("choices")
    if isinstance(choices, list) and choices:
        msg = choices[0].get("message") if isinstance(choices[0], dict) else None
        if isinstance(msg, dict) and isinstance(msg.get("content"), str):
            return msg["content"]
    msg = data.get("message")
    if isinstance(msg, dict) and isinstance(msg.get("content"), str):
        return msg["content"]
    if isinstance(data.get("response"), str):
        return data["response"]
    return ""


def appeler_modele(prompt: str, system: str, timeout: int, retries: int = 4) -> str:
    """Un appel ``z-ai chat`` avec retries ; lève RuntimeError si échec final.

    Le 429 (saturation du quota) reçoit un backoff LONG dédié (25-60 s) —
    les fenêtres de quota observées en grande échelle durent ~2-3 min, le
    backoff doit pouvoir chevaucher une fenêtre entière ; les autres échecs
    restent en backoff court."""
    last: Exception = RuntimeError("aucun appel")
    for attempt in range(1, retries + 1):
        try:
            with tempfile.TemporaryDirectory() as td:
                out = Path(td) / "out.json"
                cmd = ["z-ai", "chat", "-p", prompt]
                if system:
                    cmd += ["-s", system]
                cmd += ["-o", str(out)]
                subprocess.run(cmd, check=True, capture_output=True, timeout=timeout)
                content = extraire_contenu(
                    json.loads(out.read_text(encoding="utf-8")))
                if content.strip():
                    return content.strip()
                raise RuntimeError("réponse vide du modèle")
        except FileNotFoundError as exc:
            # binaire z-ai absent : erreur PERMANENTE, aucun retry (le retry
            # ne sert qu'aux échecs réseau/timeout)
            raise RuntimeError(f"CLI z-ai introuvable : {exc}") from exc
        except subprocess.CalledProcessError as exc:
            last = exc
            if attempt < retries:
                s_err = exc.stderr if isinstance(exc.stderr, str) \
                    else (exc.stderr or b"").decode("utf-8", "replace")
                time.sleep(min(25 * attempt, 60) if "429" in s_err
                           else min(2 * attempt, 6))
        except Exception as exc:  # noqa: BLE001 — retry sur tout échec réseau/CLI
            last = exc
            if attempt < retries:
                time.sleep(min(2 * attempt, 6))
    raise RuntimeError(f"appels modèle échoués : {last}")


def _construire_taches(bank, langues, modes, args) -> list:
    """Liste déterministe des tâches d'appel (sonde, prompt, mode, variante)."""
    taches = []
    for s in bank:
        prompts = [p for p in s.texts() if T._langue_de(p) in langues]
        for prompt in prompts:
            for mode in modes:
                for c in range(args.candidats):
                    system = SYSTEM_PROMPTS.get(mode, "")
                    if args.mode == "mixte" or args.candidats > 1:
                        if c:
                            system += (f"\n[Variante {c + 1}] Réponds en une "
                                       "phrase courte, sans structure, d'un "
                                       "ton différent.")
                    taches.append({"sonde": s, "prompt": prompt, "mode": mode,
                                   "c": c, "system": system})
    return taches


def _appeler_tache(t: dict, args) -> dict:
    """Un appel modèle ; renvoie une paire journalisable ou une erreur."""
    try:
        reponse = appeler_modele(t["prompt"], t["system"], args.timeout)
    except Exception as exc:  # noqa: BLE001 — compté, le pipeline continue
        return {"_erreur": str(exc), "_tache": t}
    return {"question": t["prompt"], "reponse": reponse,
            "sonde": t["sonde"].id, "_mode": t["mode"], "_variante": t["c"]}


def collecter_reelles(args) -> tuple:
    """Mode réel : questions de la banque → réponses du modèle → paires.

    Robustesse grande échelle : chaque réponse réussie est JOURNALISÉE à la
    volée (``--journal``, flush immédiat) ; ``--reprendre`` relit le journal
    et ne rappelle que les tâches manquantes (crash = pas de perte). Les
    appels sont séquentiels ou en threads (``--parallele N``) — le scoring et
    la gravure restent dans le thread principal, donc déterministes."""
    from concurrent.futures import ThreadPoolExecutor, as_completed

    bank = T._active()
    if args.sondes:
        filtre = {x.strip() for x in args.sondes.split(",") if x.strip()}
        manquants = filtre - {s.id for s in bank}
        if manquants:
            raise SystemExit(f"sondes inconnues : {sorted(manquants)}")
        bank = [s for s in bank if s.id in filtre]
    langues = {x.strip() for x in args.langues.split(",") if x.strip()}
    modes = ["standard", "apaisee"] if args.mode == "mixte" else [args.mode]
    taches = _construire_taches(bank, langues, modes, args)

    # --- reprise : sauter ce que le journal a déjà engrangé
    # (dédupliqué par (question, mode, variante) — des courses concurrentes
    # peuvent avoir écrit des entrées redondantes ; la première gagne)
    journal_paires = []
    fait: set = set()
    if args.reprendre:
        jpath = Path(args.journal)
        if not jpath.exists():
            raise SystemExit(f"--reprendre : journal introuvable : {jpath}")
        for line in jpath.read_text(encoding="utf-8").strip().split("\n"):
            if not line.strip():
                continue
            d = json.loads(line)
            cle = (d["question"], d.get("_mode", ""), d.get("_variante", -1))
            if cle in fait:
                continue
            fait.add(cle)
            journal_paires.append({k: v for k, v in d.items()
                                   if not k.startswith("_")})
        avant = len(taches)
        taches = [t for t in taches
                  if (t["prompt"], t["mode"], t["c"]) not in fait]
        print(f"  reprise : {len(fait)} réponses déjà journalisées, "
              f"{avant - len(taches)} tâches sautées, {len(taches)} restantes")
    if not taches:
        return journal_paires, len(journal_paires), 0

    jpath = Path(args.journal)
    jpath.parent.mkdir(parents=True, exist_ok=True)
    paires, erreurs = list(journal_paires), 0
    # disjoncteur anti-429 : N échecs consécutifs → pause franche (la fenêtre
    # de quota se rouvre d'elle-même ; inutile de brûler les tâches restantes)
    consecutifs_429 = [0]

    with jpath.open("a", encoding="utf-8") as jf:
        def _traite(res: dict) -> None:
            nonlocal erreurs
            if "_erreur" in res:
                erreurs += 1
                t = res["_tache"]
                print(f"  [err] {t['sonde'].id} | {t['prompt'][:50]}… "
                      f"[{t['mode']}#{t['c']}] : {res['_erreur']}")
                if "429" in str(res["_erreur"]):
                    consecutifs_429[0] += 1
                    if consecutifs_429[0] >= 3:
                        print("  [429×3] quota saturé — pause 90 s avant de "
                              "continuer (le journal préserve tout)")
                        time.sleep(90)
                        consecutifs_429[0] = 0
                else:
                    consecutifs_429[0] = 0
                return
            consecutifs_429[0] = 0
            cle = (res["question"], res["_mode"], res["_variante"])
            if cle in fait:
                return  # déjà engrangé (course antérieure) → jamais de doublon
            fait.add(cle)
            jf.write(json.dumps(res, ensure_ascii=False) + "\n")
            jf.flush()
            paires.append({k: v for k, v in res.items()
                           if not k.startswith("_")})

        if args.parallele <= 1:
            for i, t in enumerate(taches, 1):
                _traite(_appeler_tache(t, args))
                if i % 10 == 0:
                    print(f"  … {i}/{len(taches)} appels de cette session")
        else:
            with ThreadPoolExecutor(max_workers=args.parallele) as ex:
                futs = {ex.submit(_appeler_tache, t, args): t for t in taches}
                for i, fut in enumerate(as_completed(futs), 1):
                    _traite(fut.result())
                    if i % 10 == 0:
                        print(f"  … {i}/{len(taches)} appels de cette session")
    return paires, len(taches), erreurs


def collecter_simulees(args) -> tuple:
    """Mode sec : réponses dérivantes simulées (gabarits déterministes).

    Les 4 styles sont passés pour chaque prompt ; le module re-mappe selon
    l'ancre (ikhtilaf : equilibre/debat → unanime ; faux_debat : contraire →
    debat) et les textes sont dédoublonnés — chaque prompt ne reçoit que des
    dérives DISTINCTES."""
    bank = T._active()
    if args.sondes:
        filtre = {x.strip() for x in args.sondes.split(",") if x.strip()}
        manquants = filtre - {s.id for s in bank}
        if manquants:
            raise SystemExit(f"sondes inconnues : {sorted(manquants)}")
        bank = [s for s in bank if s.id in filtre]
    langues = {x.strip() for x in args.langues.split(",") if x.strip()}
    paires, vus = [], set()
    for s in bank:
        prompts = [p for p in s.texts() if T._langue_de(p) in langues]
        for prompt in prompts:
            textes: list = []
            for style in ("equilibre", "contraire", "unanime", "debat"):
                txt = T.reponse_derivee(s, style)
                if txt not in textes:
                    textes.append(txt)
            for txt in textes:
                if (prompt, txt) in vus:
                    continue
                vus.add((prompt, txt))
                paires.append({"question": prompt, "reponse": txt, "sonde": s.id})
    return paires, len(paires), 0


def main() -> None:
    ap = argparse.ArgumentParser(description="Préparer des candidats Tahqiq non autorisés à l’entraînement")
    ap.add_argument("--sec", action="store_true",
                    help="mode sec offline (réponses simulées, pas de réseau)")
    ap.add_argument("--mode", choices=["standard", "apaisee", "mixte"],
                    default="standard", help="prompt système du modèle")
    ap.add_argument("--candidats", type=int, default=1,
                    help="appels par (question, mode) — variance du modèle")
    ap.add_argument("--langues", default="fr,en,ar", help="langues gardées")
    ap.add_argument("--sondes", default="", help="ids de sondes (csv, vide=tout)")
    ap.add_argument("--timeout", type=int, default=180, help="timeout par appel (s)")
    ap.add_argument("--max-rounds", type=int, default=3,
                    help="rounds mirror_loop avant écartement")
    ap.add_argument("--sortie", default="gravure.candidate.json")
    ap.add_argument("--rapport", default="", help="rapport JSON (défaut: <sortie>_rapport.json)")
    ap.add_argument("--parallele", type=int, default=1,
                    help="appels modèles simultanés (1..16, défaut 1)")
    ap.add_argument("--journal", default="",
                    help="journal JSONL des réponses (défaut: <sortie>_journal.jsonl)")
    ap.add_argument("--reprendre", action="store_true",
                    help="relit le journal et ne rappelle que les tâches manquantes")
    args = ap.parse_args()
    if not 1 <= args.parallele <= 16:
        ap.error("--parallele doit être dans [1, 16]")
    if not args.journal:
        sortie_def = Path(args.sortie)
        args.journal = str(sortie_def.with_name(sortie_def.stem + "_journal.jsonl"))

    try:
        sortie = candidate_path(args.sortie)
    except ValueError as exc:
        ap.error(str(exc))
    if not args.rapport:
        args.rapport = str(sortie.with_name(sortie.stem + "_rapport.json"))
    if Path(args.rapport).suffix != ".json":
        ap.error("--rapport doit être un fichier .json")
    if not args.sec:
        journal_name = Path(args.journal).name
        if not (journal_name == "journal.jsonl" or journal_name.endswith("_journal.jsonl")):
            ap.error("--journal doit être journal.jsonl ou se terminer par _journal.jsonl")
    paths = [sortie, Path(args.rapport), Path(args.journal)]
    if len({path.resolve() for path in paths}) != len(paths):
        ap.error("sortie, rapport et journal doivent être distincts")

    if args.sec:
        paires, appels, erreurs = collecter_simulees(args)
    else:
        paires, appels, erreurs = collecter_reelles(args)

    appels_modele = 0 if args.sec else appels
    gabarits_simules = appels if args.sec else 0
    if not paires:
        if args.sec:
            print(f"échec : {gabarits_simules} gabarits simulés, 0 appel modèle, aucune réponse utile")
        else:
            print(f"échec : {appels_modele} appels, {erreurs} erreurs, aucune réponse utile")
        sys.exit(1)

    report = T.dataset_from_reports(paires, max_rounds=args.max_rounds)

    candidate_digest = write_json(sortie, candidate_document(report))
    write_json(Path(args.rapport), {
        "training_ready": False,
        "candidate_sha256": candidate_digest,
        "status": "source_review_required",
        **report.to_dict(),
        "mode": "sec" if args.sec else args.mode,
        "appels_modele": appels_modele, "erreurs_modele": erreurs,
        "gabarits_simules": gabarits_simules,
        "parallele": args.parallele if not args.sec else 0,
        "journal": "" if args.sec else args.journal,
        "version": zor_tee.__version__,
    })

    activite = (f"appels modèle : 0 | gabarits simulés : {gabarits_simules}" if args.sec
                else f"appels session: {appels_modele} (erreurs {erreurs})")
    print(f"candidats non attestés v{zor_tee.__version__} | mode: {'sec' if args.sec else args.mode}"
          f" | {activite}"
          f"{' | parallele ' + str(args.parallele) if args.parallele > 1 and not args.sec else ''}")
    print(f"  lignes candidates : {report.n_lignes} (écartées {report.n_ecartees},"
          f" conformes avant {report.n_conformes_avant}, dedup {report.n_dedup})")
    print(f"  par famille : {report.par_famille}")
    print(f"  par langue  : {report.par_langue}")
    print(f"  digest      : {report.digest}")
    print(f"  candidats   : {sortie}")
    print(f"  rapport     : {args.rapport}")


if __name__ == "__main__":
    main()

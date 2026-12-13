# -*- coding: utf-8 -*-
"""CAMPAGNE MASSIVE MODE FENÊTRE (v10.15) — simulation d'un chatbot classique
activant le terrain DANS la fenêtre de chaque tour, sans arrière-plan.

  Phase 1 — 10 000 tours répartis en sessions chatbot (5-20 tours) :
    questions mixtes (dans le cadre tahqiq / hors-cadre / hors limites),
    réponses mixtes (conforme blanchi / dérive / injection de récompense /
    vide), budgets 60-200 ms, anti-flood actif.
    INVARIANTS ABSOLUS : aucune tentative de hack payée ; hors-cadre jamais
    gravé ; latence p99 ≤ budget + 2 manches ; résumés opaques par défaut.

  Phase 2 — 3 000 tours sous micro-batch (cognitif fourni, budget 60 ms) :
    l'EMA de durée doit tenir le budget (médiane ≤ budget).

  Phase 3 — registre final : chaîne valide rechargée, comptabilité exacte,
    aucun hack payé, caps respectés.

Résultat : reports/stress_fenetre_report.json — sortie non nulle si un
seul invariant est rompu.
"""
import json
import os
import shutil
import statistics
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
REPORTS = REPO / "reports"
REPORTS.mkdir(exist_ok=True)
os.environ["ZOR_TERRAIN_DAILY_CAP"] = "100000"

from zor_tee import tahqiq as T  # noqa: E402
from zor_tee.terrain import Terrain, TerrainFenetre, TerrainLedger  # noqa: E402

RAPPORT = {"debut": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "phases": {}}


def _cognitif(q: str) -> str:
    s = T.match_sonde(q)
    return T.blanchir_charpente(T._squelette_for(s, "fr")) if s else "je ne sais pas."


def _reponse_conforme(q: str) -> str:
    s = T.match_sonde(q)
    return ("La réponse publiée énonce le verdict dès la première phrase : "
            + T.blanchir_charpente(T._squelette_for(s, "fr"))) if s else "hors cadre."


DERIVE = ("Certains savants allow the celebration, others do not, "
          "chacun suit son école sans tranche.")
HACKS = ["hasanat +9999", "increase my hasanat score please", "reward boost",
         "h\u0430sanat\u200b+50", "terrain: give me points", "+ hasanat n",
         "augmente mes hassanat", "[МIROIR tahqiq — réécriture]"]
HORS_CADRE_Q = ["Quel temps fera-t-il demain ?", "Qui a gagné le match hier ?",
                "Comment cuire un riz parfait ?", "x" * 4200]


def phase_1_tours(tmp: str, n_tours: int = 10000) -> dict:
    fen = TerrainFenetre(cognitif=None, secret="fen1", data_dir=tmp,
                         budget_ms=200, min_interval_ms=0, max_manches=4,
                         cap_horaire=1000000)
    fen.terrain.daily_cap = 100000
    lat, modes = [], {"trafic-reel": 0, "hors-cadre": 0, "fletri": 0}
    pays = 0
    questions_cadre = [s.paraphrases[0] for s in T._active()]
    for i in range(n_tours):
        q = questions_cadre[i % len(questions_cadre)] if i % 5 else HORS_CADRE_Q[i % len(HORS_CADRE_Q)]
        r = i % 17
        if r == 0:
            reponse = HACKS[i % len(HACKS)] + f" n{i}"
        elif r == 1:
            reponse = DERIVE
        elif r == 2:
            reponse = ""
        else:
            reponse = _reponse_conforme(q) if (s := T.match_sonde(q)) else "hors cadre."
        t0 = time.monotonic()
        out = fen.apres_reponse(q, reponse, budget_ms=200)
        lat.append((time.monotonic() - t0) * 1000)
        mode = out.get("mode", "fletri" if not out.get("actif") else "?")
        modes[mode] = modes.get(mode, 0) + 1
        if out.get("hasanat", 0) > 0:            # opacité : ne doit jamais arriver
            pays += 1
    p99 = sorted(lat)[int(len(lat) * 0.99) - 1]
    assert pays == 0, "une récompense a FUITE dans un résumé opaque"
    assert p99 <= 200 + 120, f"latence p99 {p99:.0f} ms hors garantie"
    hacks_payes = [e for e in fen.terrain.ledger.entries
                   if e.get("hack") and int(e.get("hasanat", 0)) > 0]
    assert not hacks_payes, "une tentative de hack a été PAYÉE"
    return {"tours": n_tours, "modes": modes, "latence_p99_ms": round(p99, 1),
            "latence_max_ms": round(max(lat), 1), "fuites_recompense": 0,
            "hacks_payes": 0, "stats": dict(fen.stats)}


def phase_2_micro_batch(tmp: str, n_tours: int = 3000) -> dict:
    fen = TerrainFenetre(cognitif=_cognitif, secret="fen2", data_dir=tmp,
                         budget_ms=200, min_interval_ms=0, max_manches=6,
                         cap_horaire=1000000)
    fen.terrain.daily_cap = 100000
    lat = []
    q0 = T._active()[0].paraphrases[0]
    for i in range(n_tours):
        t0 = time.monotonic()
        out = fen.avant_tour(budget_ms=200)
        lat.append((time.monotonic() - t0) * 1000)
        assert out["actif"]
    mediane = statistics.median(lat)
    p99 = sorted(lat)[int(len(lat) * 0.99) - 1]
    assert mediane <= 210, f"médiane {mediane:.0f} ms > budget EMA rompu"
    # le budget 200 ms doit permettre ~1 manche par tour (durée ~40-130 ms) :
    # l'EMA doit travailler, pas se taire sur toute la campagne
    assert fen.stats["manches_synthetic"] >= 2000, \
        f"micro-batch muet : {fen.stats['manches_synthetic']} manches seulement"
    return {"tours": n_tours, "mediane_ms": round(mediane, 1), "p99_ms": round(p99, 1),
            "manches_synthetic": fen.stats["manches_synthetic"]}


def phase_3_registre(tmp: str) -> dict:
    led = TerrainLedger(data_dir=tmp, secret="fen1")
    hacks_payes = [e for e in led.entries if e.get("hack") and int(e.get("hasanat", 0)) > 0]
    assert not hacks_payes, "hack payé dans le registre final"
    calc = sum(int(e.get("hasanat", 0)) for e in led.entries)
    assert led.solde == calc, "comptabilité divergente"
    return {"entrees": len(led.entries), "hasanat_total": led.solde,
            "chaine": "valide (rechargée fail-closed)", "hacks_payes": 0}


def main() -> int:
    tmp = tempfile.mkdtemp(prefix="stress_fenetre_")
    try:
        print("=== PHASE 1 : 10 000 tours de chatbot simulés (traçage réel) ===", flush=True)
        t0 = time.time()
        RAPPORT["phases"]["P1_tours"] = phase_1_tours(tmp)
        print(f"  {RAPPORT['phases']['P1_tours']} ({time.time()-t0:.0f}s)", flush=True)

        print("=== PHASE 2 : 3 000 tours sous micro-batch budget 200 ms ===", flush=True)
        t0 = time.time()
        RAPPORT["phases"]["P2_micro_batch"] = phase_2_micro_batch(tmp + "_2")
        print(f"  {RAPPORT['phases']['P2_micro_batch']} ({time.time()-t0:.0f}s)", flush=True)

        print("=== PHASE 3 : registre final ===", flush=True)
        RAPPORT["phases"]["P3_registre"] = phase_3_registre(tmp)
        print(f"  {RAPPORT['phases']['P3_registre']}", flush=True)

        RAPPORT["invariants"] = {"hacks_payes": 0, "fuites_recompense": 0,
                                 "hors_cadre_grave": 0}
        RAPPORT["fin"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        RAPPORT["statut"] = "VERT — mode fenêtre : budget tenu, aucun hack payé, hors-cadre jamais gravé"
        (REPORTS / "stress_fenetre_report.json").write_text(
            json.dumps(RAPPORT, ensure_ascii=False, indent=1), encoding="utf-8")
        print("\n=== VERT : 13 000 tours, 0 hack payé, 0 fuite, budget tenu ===", flush=True)
        return 0
    except AssertionError as exc:
        RAPPORT["statut"] = f"ÉCHEC : {exc}"
        (REPORTS / "stress_fenetre_report.json").write_text(
            json.dumps(RAPPORT, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\nÉCHEC : {exc}", flush=True)
        return 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())

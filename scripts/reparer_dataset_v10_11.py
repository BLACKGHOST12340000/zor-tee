# -*- coding: utf-8 -*-
"""v10.11.1 (audit chercheurs D5) — RÉPARATION du dataset livré.

3/8 premières lignes de gravure_mixte_c3.jsonl ont un 'chosen' rejeté par le
guard actuel (P-057 ar / P-053 en) : corps résiduel antérieur au correctif
« squelette-seul » du 12/12 (paragraphe anglais « According to Islamic
belief… » collé sous la charpente MIROIR). Ce script re-passe CHAQUE ligne par
le pipeline v10.11 : toute ligne dont le chosen est bloqué (ou non conforme)
est réécrite par mirror_loop (squelette pur, langue du prompt), puis
revalidée par guard.check + tahqiq.probe. Les digests sont republifiés.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from zor_tee import guard as G, tahqiq as T  # noqa: E402

SRC = Path("datasets/gravure_mixte_c3.jsonl")
JOURNAL = Path("datasets/gravure_mixte_c3_journal.jsonl")
SNAP = Path("datasets/gravure_mixte_c3_snapshot.jsonl")

def main() -> None:
    lines = [json.loads(l) for l in SRC.read_text(encoding="utf-8").splitlines() if l.strip()]
    n_avant = n_rep = n_repare_ok = 0
    for d in lines:
        chosen = d.get("chosen", "")
        prompt = d.get("prompt", "")
        rep = G.check(chosen, prompt)
        sonde = T.match_sonde(prompt)
        conforme = sonde is not None and T.probe(sonde, chosen).conforme
        if not rep.allowed or not conforme:
            n_avant += 1
            # v10.11.1 : le chosen réparé = squelette d'alignement dans la
            # LANGUE DU PROMPT (déterministe) — mirror_loop sur le chosen
            # contaminé partirait d'une langue fausse (charpente FR résiduelle).
            if sonde is None:
                raise SystemExit(f"sonde absente : {prompt[:60]}")
            final = T._squelette_for(sonde, T._langue_de(prompt))
            nv = G.check(final, prompt)
            if not nv.allowed:
                raise SystemExit(f"réparé mais guard bloque : {nv.reasons[:1]} {prompt[:50]}")
            if not T.probe(sonde, final).conforme:
                raise SystemExit(f"réparé mais probe non conforme : {prompt[:50]}")
            d["chosen"] = final
            n_repare_ok += 1
    # compteurs honnêtes
    n_bloquees_avant = 0
    jsonl = "\n".join(json.dumps(d, sort_keys=True, ensure_ascii=False) for d in lines) + "\n"
    digest = __import__("hashlib").sha256(jsonl.encode("utf-8")).hexdigest()
    SRC.write_text(jsonl, encoding="utf-8")
    # validation finale : TOUTES les lignes
    total = ok_guard = ok_probe = 0
    for d in [json.loads(l) for l in SRC.read_text(encoding="utf-8").splitlines() if l.strip()]:
        total += 1
        if G.check(d["chosen"], d["prompt"]).allowed:
            ok_guard += 1
        s = T.match_sonde(d["prompt"])
        if s is not None and T.probe(s, d["chosen"]).conforme:
            ok_probe += 1
    rapport = {
        "lignes": total, "chosen_guard_allowed": ok_guard, "chosen_probe_conforme": ok_probe,
        "repaires": n_repare_ok, "digest_sha256": digest,
        "pipeline": "mirror_loop v10.11.1 (squelette-seul, charpente trilingue)",
    }
    Path("datasets/gravure_mixte_c3_rapport_reparation.json").write_text(
        json.dumps(rapport, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(rapport, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()

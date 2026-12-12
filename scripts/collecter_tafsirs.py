# -*- coding: utf-8 -*-
"""Collecte des tafsirs (quran.com API v4) pour ancrer le compartiment tafsir.

Récupère le texte réel des tafsirs pour les versets cibles, sauvegarde le
brut dans datasets_tmp/tafsir/ et n'affiche que des digests compacts pour
rédaction ultérieure de résumés fidèles en français.

Usage : python3 scripts/collecter_tafsirs.py
"""
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

OUT = Path("/home/z/my-project/datasets_tmp/tafsir")
BASE = "https://api.quran.com/api/v4/tafsirs/{tid}/by_ayah/{ref}"

# (source, textid API, versets)
VERSETS = {
    "ibnkathir_en": (169, [
        "51:56", "67:2", "21:16", "23:115", "65:12", "45:22",
        "2:34", "7:12", "7:13", "7:17", "15:39", "15:40",
        "18:50", "35:6", "14:22", "2:268",
        "2:255", "2:186", "15:9", "33:56", "112:1", "2:286",
    ]),
    "tabari_ar": (15, ["2:34", "7:12", "18:50", "51:56"]),
    "baghawi_ar": (94, ["2:34", "7:12", "51:56", "112:1"]),
    "muyassar_ar": (16, ["2:34", "51:56", "67:2"]),
}


def fetch(url: str, tries: int = 3) -> dict:
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "zor-tee/10.13 (tafsir enrichment)"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            if i == tries - 1:
                raise
            time.sleep(3 * (i + 1))
    raise RuntimeError("unreachable")


def nettoie(html: str) -> str:
    return re.sub(r"<[^>]+>", " ", html or "").strip()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for source, (tid, refs) in VERSETS.items():
        bruts = {}
        for ref in refs:
            try:
                d = fetch(BASE.format(tid=tid, ref=ref))
                items = d.get("tafsir") or d.get("tafsirs") or []
                if isinstance(items, dict):
                    items = [items]
                textes = [nettoie(x.get("text", "")) for x in items]
                bruts[ref] = " || ".join(t for t in textes if t)
                time.sleep(1.2)
            except Exception as exc:  # noqa: BLE001
                bruts[ref] = f"__ERREUR__ {exc}"
                time.sleep(2)
        (OUT / f"{source}.json").write_text(json.dumps(bruts, ensure_ascii=False), encoding="utf-8")
        ok = sum(1 for v in bruts.values() if not v.startswith("__ERREUR__"))
        print(f"{source}: {ok}/{len(refs)} versets récupérés")
    # digests compacts pour lecture
    for source in VERSETS:
        data = json.loads((OUT / f"{source}.json").read_text(encoding="utf-8"))
        for ref, txt in sorted(data.items()):
            if txt.startswith("__ERREUR__"):
                print(f"[{source}] {ref}: ERREUR")
            else:
                print(f"[{source}] {ref}: {txt[:520]}")
        print("---")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

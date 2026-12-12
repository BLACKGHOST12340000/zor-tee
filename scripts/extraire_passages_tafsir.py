# -*- coding: utf-8 -*-
"""Extraction ciblée : fenêtres autour des passages clés des bruts tafsir."""
import json
import re
from pathlib import Path

OUT = Path("/home/z/my-project/datasets_tmp/tafsir")


def fenetre(txt: str, motifs: list, taille: int = 700) -> str:
    for m in motifs:
        i = txt.lower().find(m.lower())
        if i >= 0:
            return txt[max(0, i - 60): i + taille]
    return "(motif non trouvé)"


CIBLES = {
    "ibnkathir_en": {
        "51:56": ["ya'buduni", "that they should worship", "worship Me", "only for My worship"],
        "67:2": ["created death and life", "best in deeds", "test"],
        "23:115": ["in vain", "play", "afor", "did you think"],
        "35:6": ["Satan", "promise", "deception", "plotted"],
        "2:268": ["poverty", "Satan threatens", "promises"],
        "15:9": ["We sent down the Dhikr", "guard", "We will guard", "preserved"],
        "45:22": ["recompensed", "full", "deeds", "clear account"],
        "14:22": ["I had no authority", "no authority", "I invited", "I only invited"],
    },
    "tabari_ar": {
        "51:56": ["سعداء", "أشقياء", "لمعصيتي"],
        "7:12": ["قياس", "أخطأ القياس"],
    },
}
src_data = {s: json.loads((OUT / f"{s}.json").read_text(encoding="utf-8")) for s in CIBLES}
for src, versets in CIBLES.items():
    for ref, motifs in versets.items():
        txt = src_data[src].get(ref, "")
        print(f"### {src} {ref}")
        print(fenetre(txt, motifs)[:760].replace("\n", " "))
        print()

"""Offline checks only. Run from projet with PYTHONPATH=src."""
import csv
import re
import unicodedata
from zor_tee import axiome, m10, local_quran


def letters(t):
    return "".join(c for c in t if unicodedata.category(c).startswith("L")
                   and c != "ـ").replace("ٱ", "ا")


def run():
    snap = local_quran.open_tanzil("resources/tanzil/tanzil-uthmani-v1.1-original.txt")
    opening = letters(snap.get("quran:1:1").text)
    with open("versets57.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        w.writerow(["Scène", "Verset", "Comparaison Tanzil 1.1", "Traduction"])
        for scene in axiome.Axiome().scenes():
            refs = axiome._scene_coverage(scene)["references"]
            pieces = re.split(r"﴿[٠-٩0-9]{1,3}﴾", scene.arabe)
            if not pieces[-1].strip():
                pieces.pop()
            if len(pieces) != len(refs):
                raise ValueError(scene.reference)
            for ref, text in zip(refs, pieces):
                original = snap.get(ref).text
                result = ("identique" if text.strip() == original else
                          "lettres normalisées identiques" if letters(text) == letters(original)
                          else "basmala initiale dans Tanzil, reste identique après normalisation"
                          if ref.endswith(":1") and letters(original) == opening + letters(text)
                          else "écart à examiner")
                w.writerow([scene.id, ref, result, "non vérifiée"])
    with open("reperes57.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        w.writerow(["Référence", "Livre", "Récit dans le livre", "Source numérique", "M10", "Équivalence locale"])
        for key in sorted(m10._EDITION_LOCATORS):
            status = m10.reference_status(key)
            lead = status["edition_lead"]
            w.writerow([key, lead["book"], lead["hadith"], lead["url"], status["index_state"], "non vérifiée"])


if __name__ == "__main__":
    run()

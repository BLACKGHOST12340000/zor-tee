import csv
import re
from audit57 import axiome, letters, local_quran


def scan():
    snap = local_quran.open_tanzil("resources/tanzil/tanzil-uthmani-v1.1-original.txt")
    opening = letters(snap.get("quran:1:1").text)
    for scene in axiome.Axiome().scenes():
        refs = axiome._scene_coverage(scene)["references"]
        parts = re.split(r"﴿[٠-٩0-9]{1,3}﴾", scene.arabe)
        if not parts[-1].strip():
            parts.pop()
        if len(parts) != len(refs):
            raise ValueError(scene.reference)
        for ref, raw in zip(refs, parts):
            original = snap.get(ref).text
            def tokens(t):
                return list(filter(None, map(letters, t.split())))
            left, right = tokens(raw), tokens(original)
            if ref.endswith(":1") and "".join(right) == opening + "".join(left):
                yield ref, "basmala initiale", []
            elif left == right:
                yield ref, "identique" if raw.strip() == original else "lettres normalisées identiques", []
            elif len(left) != len(right):
                yield ref, "segmentation à revoir", [(len(left),len(right))]
            else:
                yield ref, "écart de lettres", [(x,y) for x,y in zip(left,right) if x!=y]


def run():
    rows = list(scan())
    with open("graphies58.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        w.writerow(["Verset", "État", "Paires différentes", "Graphies normalisées Axiome → Tanzil", "Vérification"])
        for ref, status, pairs in rows:
            w.writerow([ref, status, len(pairs), " | ".join(f"{x} → {y}" for x,y in pairs),
                        "Comparer les originaux vocalisés" if pairs else "Aucune certification du sens"])
    obj = axiome.Axiome()
    with open("scenes58.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        w.writerow(["Référence", "Note de lecture proposée", "Libellés en attente", "Correction française", "Validation"])
        for s in obj.scenes():
            w.writerow([s.reference, s.imagerie, " | ".join(sorted(axiome._REVIEW_LABELS.get(s.reference, ()))),
                        "a établi" if s.reference == "55:1-13" else "", "Relecture indépendante requise"])
    print(len(rows), "versets", sum(bool(p) for _,_,p in rows), "écarts", sum(len(p) for _,_,p in rows), "paires")


if __name__ == "__main__":
    run()

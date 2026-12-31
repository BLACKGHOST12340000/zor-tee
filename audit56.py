"""Exact named hadith references in the Tahqiq bank, including scope notes."""
import csv
from collections import defaultdict, Counter
from zor_tee import m10, tahqiq
from zor_tee.citation_observation import observe_hadith_labels


def scan():
    found = defaultdict(set)
    for s in tahqiq._active():
        for kind, refs in (("principale", s.refs_decisives), ("portée", s.refs_distracteurs)):
            for ref in refs:
                for field, text in (("code", ref.code), ("note", ref.doc)):
                    exact, compound = observe_hadith_labels(text)
                    for key in (*exact, *compound):
                        found[key].add((s.id, kind, ref.code, field))
    return found


if __name__ == "__main__":
    found = scan()
    counts = Counter()
    with open("audit56.csv", "w", encoding="utf-8-sig", newline="") as out:
        w = csv.writer(out, delimiter=";", lineterminator="\n")
        w.writerow(["Identifiant", "État M10", "Classement local", "Origine", "Piste numérique à contrôler",
                    "Sondes et emplacement", "Attestation indépendante"])
        for key, locations in sorted(found.items()):
            status = m10.reference_status(key)
            counts[status["index_state"]] += 1
            w.writerow([key, status["index_state"], status["grade"] or "", status["grade_origin"],
                        "https://sunnah.com/"+key, " | ".join(" / ".join(x) for x in sorted(locations)),
                        "requise"])
    print(counts)

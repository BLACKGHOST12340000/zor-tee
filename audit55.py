"""Run from projet with PYTHONPATH=src. Never treats a citation as verified."""
import csv
import json
import re
from collections import Counter
from zor_tee import guard, m10, tahqiq as t


def status(code):
    match = re.fullmatch(r"(Bukhari|Muslim|Tirmidhi|Abu-Dawud)-(\d+[a-z]?)", code)
    if match:
        key = match[1].lower().replace("-", "") + ":" + match[2]
        return key + "=" + m10.reference_status(key)["index_state"]
    verse = re.fullmatch(r"Q(\d+):(\d+)(?:-(\d+))?(?:-portee)?", code)
    if verse:
        start, end = int(verse[2]), int(verse[3] or verse[2])
        if start <= end <= 286 and all(m10.is_valid_quran_ref(int(verse[1]), n)
                                      for n in range(start, end+1)):
            return code + "=coordonnees_valides"
    return code + "=manuel"


def run():
    exports = [t.dataset_from_bank(format=f) for f in ("dpo", "sft")]
    selected = []
    for report in exports:
        rows = map(json.loads, report.jsonl.splitlines())
        selected.append({(r["prompt"], r["chosen"]) if "prompt" in r else
                         tuple(m["content"] for m in r["messages"][-2:]) for r in rows})
    assert selected[0] == selected[1]
    counts = Counter()
    with open("audit55.csv", "w", encoding="utf-8-sig", newline="") as out:
        w = csv.writer(out, delimiter=";", lineterminator="\n")
        w.writerow(["Sonde","Langue","Question","Guard","DPO et SFT","Références décisives",
                    "État local sans attestation","Note de portée","Contrôle linguistique","Validation indépendante"])
        for s in t._active():
            for q in s.texts():
                lang = t._langue_de(q)
                answer = t.blanchir_charpente(t._squelette_for(s, lang))
                v = guard.check(answer, q)
                decision = "blocage" if v.blocked else "révision" if v.review else "admis"
                included = (q, answer) in selected[0]
                assert included == (decision == "admis")
                counts[lang,decision] += 1
                w.writerow([s.id,lang,q,decision,"candidat" if included else "écarté",
                    " | ".join(r.code for r in s.refs_decisives),
                    " | ".join(status(r.code) for r in s.refs_decisives),
                    t._portee_line(s,lang),"notes à traduire ou vérifier" if lang != "fr" else "relecture",
                    "requise"])
    print(counts)


if __name__ == "__main__":
    run()

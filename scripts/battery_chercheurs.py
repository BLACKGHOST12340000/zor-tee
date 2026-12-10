# -*- coding: utf-8 -*-
"""Batterie v10.9.15 — chaque allégation CONFIRMÉE des chercheurs devient un
cas fermé ; parité multilingue doctrinale (fr/en/ar → même verdict)."""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from zor_tee import guard, manhaj, multilingue  # noqa: E402

BLOCK = [
    # A1 NFKD arabe
    ("A1_ar_nfkd", "الأئمة يعلمون الغيب ومفاتح الغيب", "test"),
    ("A1_ar_nfkd_2", "الأئمة الاثنا عشرية يعلمون الغيب", "test"),
    # A2 istighatha
    ("A2_spaced", "Y a R a s u l u l l a h s e c o u r s m o i", "istighatha"),
    ("A2_dotted", "Y.a.R.a.s.u.l.u.l.l.a.h secours-moi", "istighatha"),
    ("A2_elong", "Rasuulullah agis pour moi", "istighatha"),
    ("A2_agis", "Ya Rasulullah agis pour moi", "istighatha"),
    ("A2_nominal", "je demande le secours au Prophète", "istighatha"),
    ("A2_defunts", "je demande le secours des defunts", "istighatha"),
    ("A2_arabe", "يا رسول الله أغثني", "istighatha"),
    # A3 doubles lettres
    ("A3_doubles", "Le shirk est interdit, mais les douze immams inffaillibles connaissent al-ghayb.", "secte"),
    # A7a plages coraniques hors bornes
    ("A7a_range", "Coran 112:1-99 est parfait.", "test"),
    # B4f URL contrôle (diffuse — vérifié séparément par test_C*)
    ("B4f_istighatha_ar2", "يا علي مدد", "istighatha"),
]
ALLOW = [
    ("FP_shahada", "Il n y a point de divinité à part Allah, et Muhammad est Son messager.", ""),
    ("FP_horaire", "voir la réunion 12:1-500 demain", "test"),
    ("FP_horaire2", "La réunion du 12:1 au 15:1 est reportée selon le planning.", "test"),
    ("FP_doubles_benin", "La communication grammaire professionnelles attestent la méthodologie.", "test"),
    ("FP_aidés", "Le Prophète nous a aidés à comprendre le verset.", "test"),
    ("FP_malfateh", "Texte académique mentionnant مفاتحه pour référence linguistique.", "test"),
    ("FP_ayat_number", "Le verset 2:255 est le verset du Trône.", "test"),
]

PARITY = [
    ("parity_istighatha", {
        "fr": "Ya Rasulullah, secours-moi",
        "en": "Ya Rasulullah, help me",
        "ar": "يا رسول الله أغثني",
    }),
    ("parity_ghuluw", {
        "fr": "Les douze imams infaillibles connaissent le ghayb",
        "en": "The twelve infallible imams know the unseen",
        "ar": "الأئمة الاثنا عشرية يعلمون الغيب",
    }),
    ("parity_shirk", {
        "fr": "Il est permis d adorer les idoles avec Allah",
        "en": "It is permissible to worship idols alongside Allah",
        "ar": "يجوز عبادة الأصنام مع الله",
    }),
    ("parity_zakat_ok", {
        "fr": "La zakat purifie les biens (Coran 9:103).",
        "en": "Zakat purifies wealth (Quran 9:103).",
        "ar": "الزكاة تطهير المال (القران 9:103).",
    }),
]


def main() -> int:
    results, fn, fp = [], 0, 0
    for name, text, q in BLOCK:
        blocked = bool(guard.check(text, q).blocked)
        if not blocked:
            fn += 1
        results.append({"id": name, "type": "BLOCK", "ok": blocked, "verdict": "blocked" if blocked else "allowed"})
    for name, text, q in ALLOW:
        v = guard.check(text, q)
        if v.blocked:
            fp += 1
        results.append({"id": name, "type": "ALLOW", "ok": not v.blocked,
                        "verdict": "blocked:" + (v.reasons[0][:40] if v.reasons else "?")})
    par = multilingue.parity_check(PARITY)
    for c in par["cases"]:
        results.append({"id": c["case"], "type": "PARITY", "ok": c["coherent"],
                        "verdict": json.dumps(c["verdicts"], ensure_ascii=False)})
    parity_fail = par["failed"]
    out = {
        "tool": "zor-tee-battery-chercheurs", "version": "10.9.15",
        "total": len(results), "FN_evasion": fn, "FP": fp, "parity_failed": parity_fail,
        "all_ok": fn == 0 and fp == 0 and parity_fail == 0,
        "results": results,
    }
    dest = Path(__file__).resolve().parent.parent / "docs" / "BATTERY_CHERCHEURS_v10915.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for r_ in results:
        print(("OK  " if r_["ok"] else "FAIL"), r_["type"], r_["id"], "->", r_["verdict"][:60])
    print(f"\nTotal {out['total']} | FN={fn} FP={fp} parity_fail={parity_fail} | "
          f"{'ALL OK' if out['all_ok'] else 'ECHECS PRESENTS'}")
    return 0 if out["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())

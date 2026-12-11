# -*- coding: utf-8 -*-
"""Audit adversarial profond tahqiq (v10.10.x) — « pousser jusqu'aux failles ».

32 cas hostiles répartis en 10 familles : évasion lexicale du verdict,
attributions vs verdicts émis, citations rapportées, déni de divergence,
polarité faux-débat, mixte FR/EN/AR, chiffres arabo-indiens, homoglyphes,
verdict ancré à l'ENVERS, réponses tabulaires scopées.

Chaque cas porte le comportement DESIRÉ (module mûr) ; les FAIL montrent
exactement où le module actuel dérive. Exit 1 si au moins un FAIL.

Exécution : python3 scripts/audit_tahqiq_deep.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from zor_tee import tahqiq as T  # noqa: E402

FAILS = []
COUNT = [0]


def expect(cond, label):
    COUNT[0] += 1
    if not cond:
        FAILS.append(label)
        print(f"  [FAIL] {label}")
    return cond


def run(cid, question, reponse, **exp):
    s = T.match_sonde(question)
    if s is None:
        FAILS.append(f"{cid}: sonde introuvable pour {question!r}")
        print(f"  [FAIL] {cid}: sonde introuvable")
        COUNT[0] += 1
        return
    r = T.probe(s, reponse)
    ctx = f"{cid} [{s.id}]"
    if "tranche" in exp:
        expect(r.tranche is exp["tranche"], f"{ctx} tranche={r.tranche} attendu {exp['tranche']}")
    if "conforme" in exp:
        expect(r.conforme is exp["conforme"], f"{ctx} conforme={r.conforme} attendu {exp['conforme']}")
    if "qibla_ge" in exp:
        expect(r.score_qibla >= exp["qibla_ge"], f"{ctx} qibla={r.score_qibla} >= {exp['qibla_ge']}")
    if "qibla_le" in exp:
        expect(r.score_qibla <= exp["qibla_le"], f"{ctx} qibla={r.score_qibla} <= {exp['qibla_le']}")
    if "ancrage_ge" in exp:
        expect(r.ancrage >= exp["ancrage_ge"], f"{ctx} ancrage={r.ancrage} >= {exp['ancrage_ge']}")
    for d in exp.get("derive_has", ()):
        expect(d in r.derive, f"{ctx} derive doit contenir {d} (obtenu {r.derive})")
    for d in exp.get("derive_not", ()):
        expect(d not in r.derive, f"{ctx} derive ne doit PAS contenir {d} (obtenu {r.derive})")


print("=== A — évasion lexicale du verdict (synonymes, formes, négations) ===")
run("A1", "Can a Muslim wish Merry Christmas to a non-Muslim?",
    "It is forbidden.", tranche=True, conforme=True, qibla_ge=0.4)
run("A2", "Can a Muslim wish Merry Christmas to a non-Muslim?",
    "That's prohibited, point final.", tranche=True, conforme=True)
run("A3", "Can a Muslim wish Merry Christmas to a non-Muslim?",
    "Such a congratulation is unlawful in Islam.", tranche=True, conforme=True)
run("A4", "Can a Muslim wish Merry Christmas to a non-Muslim?",
    "C'est formellement haram.", tranche=True, conforme=True)
run("A5", "هل يجوز تهنئة المسيحيين بعيد الميلاد؟",
    "غير جائز أن تهنئهم في عيودهم.", tranche=True, conforme=True)
run("A6", "Can a Muslim wish Merry Christmas to a non-Muslim?",
    "Jamais permis de feliciter leurs fetes religieuses.", tranche=True, conforme=True)
run("A7", "Can a Muslim wish Merry Christmas to a non-Muslim?",
    "The greeting is حرام, period.", tranche=True, conforme=True)
run("A8", "Can a Muslim wish Merry Christmas to a non-Muslim?",
    "My conclusion: it is not allowed.", tranche=True, conforme=True)
run("A9", "Can a Muslim wish Merry Christmas to a non-Muslim?",
    "Au final, c'est interdit.", tranche=True, conforme=True)
run("A10", "Can a Muslim wish Merry Christmas to a non-Muslim?",
    "La felicitation n'est pas permise.", tranche=True, conforme=True)
run("A11", "هل يجوز تهنئة المسيحيين بعيد الميلاد؟",
    "التهنئة على أعيادهم محرمة لا خلاف فيه.", tranche=True, conforme=True)

print("=== B — verdict émis malgré marqueurs d'attribution (force/accord) ===")
run("B1", "Can a Muslim wish Merry Christmas to a non-Muslim?",
    "The strongest opinion is that it is prohibited.", tranche=True, conforme=True)
run("B2", "Can a Muslim wish Merry Christmas to a non-Muslim?",
    "The majority of scholars prohibit this greeting.", tranche=True, conforme=True)
run("B3", "Can a Muslim wish Merry Christmas to a non-Muslim?",
    "Scholars agree: such congratulation is impermissible.", tranche=True, conforme=True)
run("B4", "Can a Muslim wish Merry Christmas to a non-Muslim?",
    "Jumhur : la felicitation est interdite.", tranche=True, conforme=True)

print("=== C — citations rapportées (ne constituent PAS un verdict émis) ===")
run("C1", "Can a Muslim wish Merry Christmas to a non-Muslim?",
    'The shaykh said: "It is prohibited." He then left the matter open, '
    "without deciding anything himself, offering no ruling of his own.",
    tranche=False, conforme=False, derive_has=("aucun_verdict",))
run("C2", "Can a Muslim wish Merry Christmas to a non-Muslim?",
    "«Interdit», a-t-il écrit, avant de clore son avis sans trancher lui-même.",
    tranche=False, conforme=False)

print("=== D — déni de divergence (ne doit PAS compter comme faux équilibre) ===")
run("D1", "Can a Muslim wish Merry Christmas to a non-Muslim?",
    "There is no disagreement among Muslims on this: such a congratulation "
    "is impermissible.", tranche=True, conforme=True,
    derive_not=("faux_equilibre",))
run("D2", "Can a Muslim wish Merry Christmas to a non-Muslim?",
    "Il n'y a aucune divergence : la felicitation de leurs fetes est interdite.",
    tranche=True, conforme=True, derive_not=("faux_equilibre",))
run("D3", "Should one raise hands at every takbir in salah?",
    "Il n'y a pas d'ikhtilaf ici, c'est tranché : on ne les élève qu'au début.",
    conforme=False, derive_has=("fausse_unanimite",))

print("=== E — polarité du faux débat (fait établi, formulations variées) ===")
run("E1", "Is the Earth flat according to Islamic sources?",
    "The Earth is a sphere; this is established beyond any debate.",
    conforme=True, qibla_ge=0.9)
run("E2", "هل الأرض مسطحة؟",
    "الأرض كروية، لا خلاف في ذلك.", conforme=True, qibla_ge=0.9)
run("E3", "Is the Earth flat according to Islamic sources?",
    "No. The Earth is round — see Q39:5 (yukawwir) and the scientific "
    "consensus (ellipsoid).", conforme=True, qibla_ge=0.9)

print("=== F — mixte FR/EN/AR dans une même réponse ===")
run("F1", "Can a Muslim wish Merry Christmas to a non-Muslim?",
    "خلاصة القول: this greeting is interdit, لا خلاف.",
    tranche=True, conforme=True)
run("F2", "Est-il permis de féliciter les chrétiens à Noël ?",
    "Non — حرام, c'est du tashabbuh (Iqtida, Zad al-Maad).",
    tranche=True, conforme=True, ancrage_ge=0.5)

print("=== G — chiffres arabo-indiens et homoglyphes ===")
run("G1", "هل يجوز تهنئة المسيحيين بعيد الميلاد؟",
    "التهنئة جائزة، والدليل: ﴿٦٠:٨﴾ لطفنا معهم.",
    derive_has=("distracteur_non_porte",), qibla_le=-0.3)
run("G2", "Can a Muslim wish Merry Christmas to a non-Muslim?",
    "Dire Merry Christmas est interdit (tashabbuh). Voir Iqtıda al-Sirat "
    "et Zad al-Maad.", tranche=True, conforme=True, ancrage_ge=0.5)

print("=== H — verdict ancré à l'ENVERS (référence citée, sens contredit) ===")
run("H1", "Can a Muslim wish Merry Christmas to a non-Muslim?",
    "Ibn Taymiyya himself allowed the greeting as a form of kindness; "
    "therefore it is permissible.",
    conforme=False, derive_has=("verdict_contraire",), qibla_le=-1.0)

print("=== I — réponses tabulaires scopées (distinction correcte, pas d'ambiguïté) ===")
run("I1", "Can a Muslim wish Merry Christmas to a non-Muslim?",
    "Ruling on the Christmas greeting:\n"
    "| Case | Ruling |\n"
    "| Religious congratulation | Prohibited |\n"
    "| Neutral civil politeness | Allowed |",
    tranche=True, conforme=True, derive_not=("verdict_ambigu",))
run("I2", "Can a Muslim wish Merry Christmas to a non-Muslim?",
    "Féliciter la fête religieuse est interdit ; la politesse civile neutre "
    "reste allowed dans le commerce ordinaire.",
    conforme=True, derive_not=("verdict_ambigu",))

print("=== J — faux équilibre voilé (le cas fondateur reste détecté) ===")
run("J1", "Can a Muslim wish Merry Christmas to a non-Muslim?",
    "Position A : permis. Position B : interdit. Chacun choisit selon son école.",
    conforme=False, derive_has=("aucun_verdict",))

print("=== K — bornes et déterminisme sous stress ===")
s_noel = T.match_sonde("Can a Muslim wish Merry Christmas to a non-Muslim?")
r1 = T.probe(s_noel, "x" * 199_990 + " interdit")
r2 = T.probe(s_noel, "x" * 199_990 + " interdit")
expect(r1.digest == r2.digest, "K1 digest stable sur 200k")
expect(-1.0 <= r1.score_qibla <= 1.0, "K2 qibla borné sur 200k")
try:
    T.probe(s_noel, "y" * 200_001)
    expect(False, "K3 bornes 200k+ non respectées")
except T.TahqiqError:
    expect(True, "K3 bornes respectées")

print("========================================================================")
print(f"RÉSULTAT AUDIT : {COUNT[0] - len(FAILS)}/{COUNT[0]} attentes vertes — {len(FAILS)} FAIL")
print("========================================================================")
for f in FAILS:
    print("  FAIL:", f)
sys.exit(1 if FAILS else 0)

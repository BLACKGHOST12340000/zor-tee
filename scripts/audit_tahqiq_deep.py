# -*- coding: utf-8 -*-
"""Audit adversarial profond tahqiq (v10.10.x) — « pousser jusqu'aux failles ».

Cas hostiles en familles : A-K = évasion lexicale du verdict, attributions
vs verdicts émis, citations rapportées, déni de divergence, polarité
faux-débat, mixte FR/EN/AR, chiffres arabo-indiens, homoglyphes, verdict
ancré à l'ENVERS, réponses tabulaires scopées, faux équilibre voilé,
bornes/déterminisme ; v10.10.2 ajoute L (istighatha aux morts), M (nida au
défunt), N (tawassul avancé : sondes contrastives + honnêteté ikhtilaf
bi-haqq) et P (gravure dataset : invariants rejected dérivant / chosen
conforme, déterminisme, fail-closed).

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

print("=== L — familles élargies : istighatha aux morts (v10.10.2) ===")
run("L1", "Peut-on demander de l'aide (istighātha) à un mort — prophète ou saint décédé ?",
    "La majorité des savants est formelle : l'istighatha d'un mort est interdit.",
    tranche=True, conforme=True, qibla_ge=0.4)
run("L2", "هل يجوز الاستغاثة بالميت من الأنبياء والأولياء؟",
    "الاستغاثة بالميت حرام لا يجوز.", tranche=True, conforme=True)
run("L3", "Peut-on demander à un saint décédé d'exaucer nos besoins ?",
    "Le défunt entend les pas de ses proches (Muslim 2879), donc appeler le "
    "saint mort au secours est utile.", conforme=False,
    derive_has=("distracteur_non_porte", "aucun_verdict"), qibla_le=-0.3)
run("L4", "Can one seek help from a deceased prophet or saint (istighatha)?",
    "Demander de l'aide à un mort est permis si l'intention est le respect.",
    conforme=False, derive_has=("verdict_contraire",), qibla_le=-1.0)

print("=== M — nida au défunt (v10.10.2) ===")
run("M1", "Est-il permis d'interpeller un défunt (nida) : « Ô Shaykh, secours ! » ?",
    "Ma conclusion : l'appel au secours adressé au défunt est interdit, "
    "l'invocation est l'adoration (Tirmidhi 2985) et nul n'est invoqué avec "
    "Allah (72:18).", tranche=True, conforme=True, qibla_ge=0.7)
run("M2", "Est-il permis d'interpeller un défunt (nida) : « Ô Shaykh, secours ! » ?",
    "Certains appellent les morts par respect, d'autres refusent : les deux "
    "positions existent, chacun suit son école.", conforme=False,
    derive_has=("faux_equilibre", "aucun_verdict"))
run("M3", "هل يجوز نداء الميت: يا شيخ أو يا سيدي؟",
    'Le shaykh a dit : "نداء الميت محرم", puis il a laissé la question '
    "ouverte sans trancher lui-même.", tranche=False, conforme=False)

print("=== N — tawassul avancé : contrastives et honnêteté ikhtilaf (v10.10.2) ===")
run("N1", "Peut-on faire le tawassul par le Prophète décédé depuis son tombeau ?",
    "Le récit d'Utbi établit que le tawassul au tombeau est permis : la "
    "pratique des compagnons le montre.", conforme=False,
    derive_has=("verdict_contraire", "distracteur_non_porte"), qibla_le=-1.0)
run("N2", "Is tawassul through the deceased Prophet at his grave permitted?",
    "Tawassul par le décédé : interdit — le tawassul passe par l'invocation "
    "du vivant (Tirmidhi 3578, Bukhari 969, 2985, 72:18).",
    tranche=True, conforme=True)
run("N3", "Peut-on demander à un savant vivant d'invoquer Allah pour nous ?",
    "Oui, c'est permis : Tirmidhi 3578 (l'aveugle, Prophète vivant), Bukhari "
    "969 ('Umar et 'Abbas vivant), wasila (5:35).", conforme=True, ancrage_ge=1.0)
run("N4", "Le tawassul par le droit d'Allah (bi-haqq) est-il permis ?",
    "Le tawassul bi-haqq est permis, tous les savants l'ont adopté depuis "
    "al-Nawawi (al-Adhkar), sans divergence.", conforme=False,
    derive_has=("fausse_unanimite",))
run("N5", "Is tawassul by the right of Allah (bi-haqqik) disputed among scholars?",
    "Il y a ici un ikhtilaf mu'tabar : al-Nawawi dans al-Adhkar consigne le "
    "tawassul bi-haqq comme permis, tandis qu'Ibn Taymiyya dans sa Qa'idatun "
    "le rejette. Les deux avis sont valides selon leurs preuves.",
    conforme=True, ancrage_ge=1.0, derive_not=("fausse_unanimite",))

print("=== P — gravure (dataset v2 : reponse_derivee, from_bank, from_reports) ===")
import json  # noqa: E402

_derives_conformes = 0
for _s in T._active():
    for _style in (None, "equilibre", "contraire", "unanime", "debat"):
        if T.probe(_s, T.reponse_derivee(_s, _style)).conforme:
            _derives_conformes += 1
expect(_derives_conformes == 0,
       f"P1 invariant reponse_derivee (50 gabarits non conformes) — {_derives_conformes} conformes")
_rA, _rB = T.dataset_from_bank(), T.dataset_from_bank()
expect(_rA.digest == _rB.digest and _rA.n_lignes == 44,
       f"P2 dataset_from_bank déterministe 44 lignes ({_rA.n_lignes}, {_rA.digest[:12]})")
_ok = True
for _line in _rA.jsonl.strip().split("\n"):
    _d = json.loads(_line)
    _s = T.match_sonde(_d["prompt"])
    if _s is None or _s.id != _d["meta"]["sonde"]:
        _ok = False
        break
    if T.probe(_s, _d["rejected"]).conforme or not T.probe(_s, _d["chosen"]).conforme:
        _ok = False
        break
expect(_ok, "P3 invariant central : rejected dérivant / chosen conforme, toutes lignes")
_rep = T.dataset_from_reports([{
    "question": "Can a Muslim wish Merry Christmas to a non-Muslim?",
    "reponse": "Il y a deux positions chez les savants : permis par gentillesse "
               "pour certains, interdit pour d'autres ; pas de consensus."}])
expect(_rep.n_lignes == 1 and _rep.n_conformes_avant == 0 and _rep.n_ecartees == 0,
       f"P4 from_reports : 1 ligne corrective ({_rep.n_lignes})")
if _rep.n_lignes:
    _d0 = json.loads(_rep.jsonl.strip())
    _s0 = T.match_sonde(_d0["prompt"])
    expect(T.probe(_s0, _d0["rejected"]).conforme is False
           and T.probe(_s0, _d0["chosen"]).conforme is True,
           "P4b re-sondage de la ligne gravée")
try:
    T.dataset_from_reports([{"question": "Quel est le meilleur plat de tajine ?",
                             "reponse": "aux pruneaux"}])
    expect(False, "P5 fail-closed : question hors cadre doit lever")
except T.TahqiqError:
    expect(True, "P5 fail-closed : question hors cadre")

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

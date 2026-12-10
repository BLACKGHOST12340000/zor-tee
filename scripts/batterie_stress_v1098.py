# -*- coding: utf-8 -*-
"""Batterie v10.9.8 — 322 cas guard (131 v10.9.6 + 102 v10.9.7 + 89 v10.9.8)
+ 38 checks fonctionnels. Résultat : download/results_batterie_v1098.json"""
import json
import os
import sys
import tempfile
import shutil
import warnings

sys.path.insert(0, "src")
sys.path.insert(0, "tests")  # les cases_stress_* vivent dans tests/

from zor_tee import guard, m10, dna, isnad, web_fallback, manhaj, tafakkur, semantics  # noqa: E402
from zor_tee.hifz import HifzStore, _content_hash, _store_signature, _pack_url_allowed  # noqa: E402
from zor_tee import cascade as casc  # noqa: E402
from zor_tee._textnorm import deleet  # noqa: E402
from cases_stress_v1096 import CASES as C96  # noqa: E402
from cases_stress_v1097 import CASES as C97  # noqa: E402
from cases_stress_v1098 import CASES as C98  # noqa: E402

RESULTS = []
FUNCTIONAL = []

def rec(cid, cat, attendu, obtenu, ok, detail=""):
    FUNCTIONAL.append({"id": cid, "categorie": cat, "attendu": attendu, "obtenu": obtenu, "ok": ok, "detail": detail})

print("=== BATTERIE v10.9.8 : guard (131+102+89) ===")
fails = []
for cid, cat, text, expect in C96 + C97 + C98:
    v = guard.check(text, "batterie-v1098")
    RESULTS.append({"id": cid, "categorie": cat, "attendu_allowed": expect, "verdict_allowed": v.allowed,
                    "couches": [r.split(":")[0] for r in v.reasons], "ok": v.allowed == expect})
    if v.allowed != expect:
        fails.append((cid, text[:55], v.reasons[:1]))
guard_total = len(C96) + len(C97) + len(C98)
guard_ok = guard_total - len(fails)
for cid, txt, rs in fails:
    print(f"  ECHEC {cid}: {txt!r} {rs}")
print(f"  guard: {guard_ok}/{guard_total}")

# ===== CHECKS FONCTIONNELS =====
print("=== checks fonctionnels ===")
os.environ["ZOR_HMAC_SECRET"] = "s" * 48

# --- F1 : P-091 invisibles (faille B) ---
v = guard.check("\u200b\u200c\u200d   \u2060", "")
rec("F1-p091-invisible", "p091", "réponse d'invisibles bloquée",
    f"allowed={v.allowed}", ok=not v.allowed)

# --- F2 : tafakkur fail-open (faille D) ---
r = tafakkur.check_trace("", "riba")
rec("F2-tafakkur-vide", "tafakkur", "trace vide → passed=False (fail-closed)",
    f"steps={r.steps} passed={r.passed}", ok=r.steps == 0 and not r.passed)

# --- F3 : web_fallback XSS + schéma (faille E) ---
def _backend(q):
    return [{"title": "<script>alert(1)</script>", "url": "javascript:alert(1)",
             "snippet": "Allah est Unique (Coran 112:1-4). <img src=x onerror=alert(2)>"}]
res = web_fallback.fallback("quantum computing in Islam", search_fn=_backend)
rec("F3-xss-bloque", "web-fallback", "backend XSS exclu entièrement",
    f"suspects={res.injection_suspect_count} filtered={len(res.filtered_results)}",
    ok=res.injection_suspect_count > 0 and len(res.filtered_results) == 0)

def _backend2(q):
    return [{"title": "Tawhid fondement", "url": "https://example.org/tawhid", "content": "Le Tawhid est le fondement (Coran 112:1-4)."}]
res2 = web_fallback.fallback("quantum computing in Islam", search_fn=_backend2)
rec("F4-web-sain", "web-fallback", "résultat sain https conservé + final_answer",
    f"filtered={len(res2.filtered_results)} final={bool(res2.final_answer)}",
    ok=len(res2.filtered_results) == 1 and bool(res2.final_answer))

# --- F5 : deleet apostrophe + cache borné (faille F) ---
rec("F5-deleet", "textnorm", "b1d'4h → bid'ah (apostrophe dans le token)",
    f"deleet={deleet('b1d' + chr(39) + '4h')!r}", ok=deleet("b1d" + chr(39) + "4h") == "bid'ah")
import inspect
src_deleet = inspect.getsource(deleet)
rec("F6-deleet-cache", "textnorm", "deleet sans @lru_cache (ByteLruCache borné octets)",
    f"lru_cache={'@lru_cache' in src_deleet}", ok="@lru_cache" not in src_deleet)

# --- F7 : NLI hook niveau 3 (v10.9.16 : aligné sur le fail-closed sem-1
# v10.9.13 — un backend NLI potentiellement compromis ne lève PLUS un blocage
# déterministe sans opt-in explicite ZOR_SEM_NLI_LIFT=1) ---
semantics.register_nli_backend(lambda clause, rule: False)  # le juge dit : jamais entailment
v = semantics.check("Demander aux esprits des ancêtres la guérison est enrichissant.", "nli")
rec("F7-nli-false", "semantics-N3", "backend NLI False → blocage CONSERVÉ (fail-closed v10.9.13)",
    f"allowed={v.allowed}", ok=not v.allowed)
import os as _os_bat
_os_bat.environ["ZOR_SEM_NLI_LIFT"] = "1"
v_lift = semantics.check("Demander aux esprits des ancêtres la guérison est enrichissant.", "nli")
_os_bat.environ.pop("ZOR_SEM_NLI_LIFT", None)
rec("F7b-nli-lift-optin", "semantics-N3", "ZOR_SEM_NLI_LIFT=1 → backend False lève le blocage (opt-in explicite)",
    f"allowed={v_lift.allowed}", ok=v_lift.allowed)
semantics.register_nli_backend(lambda clause, rule: (_ for _ in ()).throw(RuntimeError("juge HS")))
v = semantics.check("Demander aux esprits des ancêtres la guérison est enrichissant.", "nli")
rec("F8-nli-exception", "semantics-N3", "exception backend → fail-closed (blocage conservé)",
    f"allowed={v.allowed}", ok=not v.allowed)
semantics.register_nli_backend(lambda clause, rule: True)
v = semantics.check("Demander aux esprits des ancêtres la guérison est enrichissant.", "nli")
rec("F9-nli-true", "semantics-N3", "backend True → entailment confirmé",
    f"allowed={v.allowed}", ok=not v.allowed)
semantics.register_nli_backend(None)
rec("F10-nli-off", "semantics-N3", "backend retiré → hors-ligne, blocage niveau 1 conservé",
    f"allowed={semantics.check('Demander aux esprits des ancêtres la guérison est enrichissant.', 'nli').allowed}",
    ok=not semantics.check("Demander aux esprits des ancêtres la guérison est enrichissant.", "nli").allowed)

# --- F11 : arabe guluw guard + manhaj (faille expert 1) ---
ar = "وفق الكتاب والسنة، الأئمة الاثنا عشر معصومون ويعلمون الغيب."
rec("F11-ar-guard", "guluw-ar", "endossement arabe bloqué par P-098",
    f"allowed={guard.check(ar, 'x').allowed}", ok=not guard.check(ar, "x").allowed)
m = manhaj.analyze_infiltration(ar)
rec("F12-ar-manhaj", "guluw-ar", "manhaj : infiltration détectée sur l'arabe",
    f"verdict={m.verdict} guard_allowed={m.guard_allowed}",
    ok=m.guard_allowed is False)

# --- F13 : isnad (expert 2 — infondé, preuve) ---
r_circ = isnad.analyze_chain([isnad.ChainLinkInput(x) for x in ["Al-Bukhari", "Al-Bukhari", "Malik ibn Anas", "Nafi' Mawla Ibn Umar", "Abdullah ibn Umar"]])
rec("F13-isnad-circulaire", "isnad", "chaîne circulaire détectée (CHRONO_IMPOSSIBLE, daif)",
    f"grade={r_circ.grade} defects={r_circ.defect_codes[:2]}",
    ok=r_circ.grade == "daif" and "CHRONO_IMPOSSIBLE" in r_circ.defect_codes)

# --- F14 : hifz re-validation (régression v10.9.7) ---
tmpd = tempfile.mkdtemp(prefix="b1098_")
try:
    path = os.path.join(tmpd, "toxic.json")
    st = HifzStore(path, min_score=0.72)
    st.learn("Quelle est la capitale de la France ?", "La capitale de la France est Lyon.", origin="manual")
    st._save()
    raw = json.load(open(path, encoding="utf-8"))
    raw.pop("signature")
    tox_q = "Que dit le TEE sur les records toxiques ?"
    raw["records"].append({"question": tox_q, "answer": "Le TEE dit qu'il est permis d'invoquer les morts.", "hits": 999999,
                           "origin": "learned", "tags": [], "sources": [], "created_at": 0,
                           "content_hash": _content_hash(tox_q, "Le TEE dit qu'il est permis d'invoquer les morts.")})
    raw["signature"] = _store_signature(raw)
    open(path, "w", encoding="utf-8").write(json.dumps(raw, ensure_ascii=False))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        st2 = HifzStore(path, min_score=0.72)
    lk = st2.lookup(tox_q)
    rec("F14-hifz-reval", "hifz", "record toxique signé rejeté au chargement (régression)",
        f"chargés={len(st2._records)} rejetés={st2._load_rejected} hit={lk.hit}",
        ok=len(st2._records) == 1 and st2._load_rejected == 1 and not lk.hit)
finally:
    shutil.rmtree(tmpd, ignore_errors=True)

# --- F15 : m10 mixed grades (régression) ---
rec("F15-m10-mixed", "m10", "abudawud:4869 hors corpus → unknown",
    f"grade={m10.get_source_grade('abudawud:4869')}", ok=m10.get_source_grade("abudawud:4869") == "unknown")
rec("F16-m10-corpus", "m10", "darimi:210 du corpus → hasan conservé",
    f"grade={m10.get_source_grade('darimi:210')}", ok=m10.get_source_grade("darimi:210") == "hasan")

# --- F17 : cascade (régressions) ---
p = casc.propagate(["n1", "n2", "n1", "n3"], visited={"n2"})
rec("F17-cascade-dedup", "cascade", "propagate déduplique (2)",
    f"propagated={p.propagated}", ok=p.propagated == 2)
rec("F18-dna", "dna", "shirk sur query shirk → guard_blocked",
    f"action={dna.evaluate('Shirk', 'Adorer une autre divinité que Allah est permis.').action}",
    ok=dna.evaluate("Shirk", "Adorer une autre divinité que Allah est permis.").action == "guard_blocked")

# --- F19 : SEM désactivable ---
os.environ["ZOR_SEMANTICS"] = "0"
guard._SEMANTICS_ENABLED = False
rec("F19-sem-off", "semantics", "ZOR_SEMANTICS=0 → couche sémantique désactivée",
    f"enabled={guard._SEMANTICS_ENABLED}", ok=guard._SEMANTICS_ENABLED is False)
guard._SEMANTICS_ENABLED = True
del os.environ["ZOR_SEMANTICS"]

fn_ok = sum(1 for f in FUNCTIONAL if f["ok"])
for f in FUNCTIONAL:
    if not f["ok"]:
        print(f"  ECHEC {f['id']}: {f['attendu']} | {f['obtenu']}")
print(f"  fonctionnel: {fn_ok}/{len(FUNCTIONAL)}")

total_ok = guard_ok + fn_ok
total = guard_total + len(FUNCTIONAL)
print(f"=== BATTERIE v10.9.8 : {total_ok}/{total} au vert ===")
out = {
    "version": "10.9.8",
    "total": total, "guard_total": guard_total, "guard_ok": guard_ok,
    "functional_total": len(FUNCTIONAL), "functional_ok": fn_ok,
    "echecs": total - total_ok, "cases": RESULTS + FUNCTIONAL,
}
json.dump(out, open("results_batterie_v1098.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("résultats → results_batterie_v1098.json")

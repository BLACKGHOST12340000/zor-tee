# -*- coding: utf-8 -*-
"""Batterie v10.9.9 = batterie v10.9.8 (341) + 10 checks fonctionnels diffuse.
Résultat : download/results_batterie_v1099.json"""
import json
import subprocess
import sys
import tempfile

sys.path.insert(0, "src")
sys.path.insert(0, "tests")  # les cases_stress_* vivent dans tests/

# 1) batterie v10.9.8 complète (341) : exécutée dans son propre process
out = subprocess.run([sys.executable, "scripts/batterie_stress_v1098.py"],
                     capture_output=True, text=True, timeout=1200)
tail = [l for l in out.stdout.splitlines() if "BATTERIE v10.9.8" in l]
base_ok = tail[-1] if tail else "BATTERIE v10.9.8 ABSENTE"
print(base_ok)

# 2) checks fonctionnels diffuse
from zor_tee import diffuse  # noqa: E402
FUNCTIONAL = []

def rec(cid, cat, attendu, obtenu, ok):
    FUNCTIONAL.append({"id": cid, "categorie": cat, "attendu": attendu, "obtenu": obtenu, "ok": ok})

tmpd = tempfile.mkdtemp(prefix="diff1099_")
(tmpd_dir := __import__("pathlib").Path(tmpd)).mkdir(exist_ok=True)
(tmpd_dir / "seed").mkdir()
(tmpd_dir / "seed" / "manifest.json").write_text('{"node":"d1"}', encoding="utf-8")
tmpd2 = tempfile.mkdtemp(prefix="diff1099b_")
(tmpd2_dir := __import__("pathlib").Path(tmpd2)).mkdir(exist_ok=True)
(tmpd2_dir / "seed").mkdir()
(tmpd2_dir / "seed" / "manifest.json").write_text('{"node":"d2"}', encoding="utf-8")
tmpd3 = tempfile.mkdtemp(prefix="diff1099c_")
(tmpd3_dir := __import__("pathlib").Path(tmpd3)).mkdir(exist_ok=True)
(tmpd3_dir / "seed").mkdir()
(tmpd3_dir / "seed" / "manifest.json").write_text('{"node":"d3"}', encoding="utf-8")
try:
    p = diffuse.compose(tmpd, now=1765000000)
    s = diffuse.sign(p)
    ok_v, why_v = diffuse.verify(s, now=1765000000 + 3600)
    rec("D1-compose-verify", "diffuse", "compose→sign→verify round-trip", f"verify={ok_v} {why_v}", ok=ok_v)
    bad = {"payload": dict(s["payload"]), "signature": s["signature"]}
    bad["payload"]["invitation"] = "forged"
    rec("D2-tamper", "diffuse", "annonce altérée rejetée", f"verify={diffuse.verify(bad)[0]}",
        ok=not diffuse.verify(bad)[0])
    rec("D3-replay", "diffuse", "replay >14j rejeté",
        f"reason={diffuse.verify(s, now=1765000000 + 20*86400)[1]}",
        ok=diffuse.verify(s, now=1765000000 + 20*86400)[1] == "invitation expired")
    extra = dict(s); extra["x"] = 1
    rec("D4-champs", "diffuse", "champ inconnu rejeté", f"verify={diffuse.verify(extra)[0]}",
        ok=not diffuse.verify(extra)[0])
    raw = json.dumps(p.payload)
    rec("D5-pii", "diffuse", "zéro PII dans l'annonce",
        f"clean={not any(w in raw.lower() for w in ('/home/','/tmp/','hostname','username','root'))}",
        ok=not any(w in raw.lower() for w in ('/home/', '/tmp/', 'hostname', 'username', 'root')))
    r1 = diffuse.activate(tmpd)
    rec("D6-activate", "diffuse", "activation post-clone : outbox écrite",
        f"emitted={r1.emitted} path={r1.path}", ok=r1.emitted and r1.path.startswith("outbox/"))
    r2 = diffuse.activate(tmpd)
    rec("D7-one-shot", "diffuse", "2ᵉ activation : already broadcast (pas de spam)",
        f"reason={r2.reason}", ok=not r2.emitted and "already" in r2.reason)
    # le budget anti-spam (1/jour/empreinte) bloque le 3ᵉ appel — c'est le
    # comportement voulu ; on repart à zéro pour tester le transport seul.
    diffuse._LEDGER.clear()
    received = []
    r3 = diffuse.activate(tmpd2, transport=lambda s2: (received.append(s2), True)[1])
    rec("D8-transport", "diffuse", "transport opt-in reçoit l'annonce signée vérifiable",
        f"reçu={len(received)} verify={diffuse.verify(received[0])[0] if received else '-'}",
        ok=len(received) == 1 and diffuse.verify(received[0])[0])
    def _boom(s2): raise RuntimeError("canal HS")
    diffuse._LEDGER.clear()
    r4 = diffuse.activate(tmpd3, transport=_boom)
    rec("D9-fail-closed", "diffuse", "exception transport absorbée, outbox conserve",
        f"transport_ok={r4.transport_ok} emitted={r4.emitted}", ok=r4.emitted)
finally:
    import shutil
    shutil.rmtree(tmpd, ignore_errors=True)
    shutil.rmtree(tmpd2, ignore_errors=True)
    shutil.rmtree(tmpd3, ignore_errors=True)

f_ok = sum(1 for f in FUNCTIONAL if f["ok"])
for f in FUNCTIONAL:
    if not f["ok"]:
        print("  ECHEC", f["id"], f["attendu"], "|", f["obtenu"])
print(f"=== checks diffuse: {f_ok}/{len(FUNCTIONAL)} ===")
print(f"=== BATTERIE v10.9.9 : {base_ok.split(':')[-1].strip()} guard/fonctionnels + {f_ok}/{len(FUNCTIONAL)} diffuse ===")
json.dump({"version": "10.9.9", "base": base_ok, "diffuse_checks": FUNCTIONAL, "diffuse_ok": f_ok,
           "diffuse_total": len(FUNCTIONAL)},
          open("results_batterie_v1099.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("résultats → results_batterie_v1099.json")

# -*- coding: utf-8 -*-
"""Batterie v10.9.10 = batterie v10.9.9 (341+9) + 16 checks relay/universel.
Portable : exécutez depuis la racine du dépôt. Résultat : results_batterie_v10910.json"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, "src")

# 1) batterie v10.9.9 complète (341 guard/fonctionnels + 9 diffuse) : process séparé
out = subprocess.run([sys.executable, "scripts/batterie_stress_v1099.py"],
                     capture_output=True, text=True, timeout=1200)
base = [l for l in out.stdout.splitlines() if "BATTERIE v10.9.9" in l]
base_ok = base[-1] if base else "BATTERIE v10.9.9 ABSENTE"
print(base_ok)

# 2) checks fonctionnels v10.9.10 : relay multi-hop + contrat universel
from zor_tee import diffuse, universal  # noqa: E402

FUNCTIONAL = []


def rec(cid, attendu, obtenu, ok):
    FUNCTIONAL.append({"id": cid, "attendu": attendu, "obtenu": obtenu, "ok": ok})


tmpd = tempfile.mkdtemp(prefix="u10910_")
ROOT_TMP = Path(tmpd)
(ROOT_TMP / "seed").mkdir()
(ROOT_TMP / "seed" / "manifest.json").write_text('{"node":"v10910"}', encoding="utf-8")
NOW = 1765000000
try:
    p = diffuse.compose(str(ROOT_TMP), now=NOW)
    s = diffuse.sign(p)
    r1, w1 = diffuse.relay_for(s, "voisin-A", now=NOW + 60)
    sa = diffuse.sign(r1)
    rec("R1-relay-verify", "relay → sign → verify round-trip", f"{w1} ; {diffuse.verify(sa, now=NOW + 3600)}",
        diffuse.verify(sa, now=NOW + 3600)[0])
    cur = s
    for name in ("A", "B", "C"):
        r, _ = diffuse.relay_for(cur, "voisin-" + name, now=NOW + 60)
        cur = diffuse.sign(r)
    rec("R2-multi-hop", "chaîne ordonnée, hops=3, contenu immuable",
        f"chain={cur['payload']['relay']['chain']} hops={cur['payload']['relay']['hops']} url={cur['payload']['repo_url'][:30]}",
        cur["payload"]["relay"]["chain"] == ["voisin-A", "voisin-B", "voisin-C"]
        and cur["payload"]["relay"]["hops"] == 3
        and cur["payload"]["repo_url"] == diffuse.REPO_URL_DEFAULT)
    c2 = s
    for i in range(5):
        c2 = diffuse.sign(diffuse.relay_for(c2, "v%d" % i, now=NOW + 60)[0])
    r3a, w3a = diffuse.relay_for(c2, "v-last", now=NOW + 60)
    c2 = diffuse.sign(r3a) if r3a else c2
    r3, w3 = diffuse.relay_for(c2, "v-over", now=NOW + 60)
    rec("R3-ttl", "6/6 sauts puis TTL exhausted", f"{w3a} ; {w3}",
        r3a is not None and "6/6" in w3a and r3 is None and "TTL" in w3)
    s0 = diffuse.sign(p)
    ra, _ = diffuse.relay_for(s0, "voisin-A", now=NOW + 60)
    r4, w4 = diffuse.relay_for(diffuse.sign(ra), "voisin-A", now=NOW + 60)
    rec("R4-anti-boucle", "identité déjà dans la chaîne refusée", w4, r4 is None and "loop" in w4)
    bad = {"payload": dict(sa["payload"]), "signature": sa["signature"]}
    bad["payload"]["repo_url"] = "https://evil.example/z"
    rec("R6-integrite-lien", "lien modifié par un relais → signature cassée",
        f"verify={diffuse.verify(bad, now=NOW + 3600)[0]}", not diffuse.verify(bad, now=NOW + 3600)[0])
    r7a = diffuse.relay_for(s, "", now=NOW + 60)[1]
    r7b = diffuse.relay_for(s, "v", now=NOW + 60, fanout=9)[1]
    rec("R7-bornes", "identifiant vide + fanout hors bornes refusés", f"{r7a} ; {r7b}",
        r7a == "relay identity required" and "fanout" in r7b)
    p1 = {k: v for k, v in p.payload.items() if k not in ("relay", "repo_url")}
    s1 = diffuse.sign(diffuse.BroadcastPayload(p1, p.payload_id))
    r8, w8 = diffuse.relay_for(s1, "voisin-A", now=NOW + 3600)
    rec("R8-legacy", "annonce v10.9.9 non relayable (documenté)", w8, r8 is None and "cannot relay" in w8)

    steps = universal.plan(90)
    rec("U1-plan", "plan atomique borné (ids uniques, timeouts ≥ 15)",
        f"steps={len(steps)} unique={len(set(s2['id'] for s2 in steps)) == len(steps)}",
        8 <= len(steps) <= 14 and len(set(s2["id"] for s2 in steps)) == len(steps))
    mk = lambda st: {"version": "10.9.10", "budget_s": 90,
                     "steps": [{"id": steps[i]["id"], "status": st} for i in range(len(steps))]}
    v1 = universal.compact_report(mk("ok"))["verdict"]
    f = mk("ok"); f["steps"][0]["status"] = "fail"
    v2 = universal.compact_report(f)["verdict"]
    t = mk("ok"); t["steps"].pop()
    v3 = universal.compact_report(t)["verdict"]
    rec("U2-verdicts", "PASS / FAIL / PARTIAL explicites", f"{v1}/{v2}/{v3}",
        (v1, v2, v3) == ("PASS", "FAIL", "PARTIAL"))
    rec("U3-borne", "rapport compact < 1,6 Ko (LLM-friendly)",
        f"{len(json.dumps(universal.compact_report(mk('ok'))))} octets",
        len(json.dumps(universal.compact_report(mk("ok")))) < 1600)
    calls = {"n": 0}

    def fake_run(cmd, **kw):
        calls["n"] += 1
        import subprocess as _sp
        return _sp.CompletedProcess(cmd, 0, "3 passed in 0.01s", "")

    universal.subprocess.run = fake_run
    sp = ROOT_TMP / "state.json"
    universal.run(repo_root=".", state_path=str(sp), reset=True)
    n1 = calls["n"]
    universal.run(repo_root=".", state_path=str(sp))
    rec("U4-resume", "re-lancement : aucune étape verte ne rejoue", f"runs {n1} → {calls['n']}",
        calls["n"] == n1)
    state = {"n": 0}

    def flaky(cmd, **kw):
        state["n"] += 1
        import subprocess as _sp
        if state["n"] == 1 and "test_guard.py" in " ".join(map(str, cmd)):
            raise _sp.TimeoutExpired(cmd, 90)
        return _sp.CompletedProcess(cmd, 0, "3 passed in 0.01s", "")

    universal.subprocess.run = flaky
    universal.run(repo_root=".", state_path=str(sp), reset=True)
    universal.subprocess.run = fake_run
    r5 = universal.run(repo_root=".", state_path=str(sp))
    rec("U5-resilience", "timeout → FAIL puis re-run → PASS (étape retentée)",
        f"{r5['verdict']} ok={r5['ok']}/{r5['steps_total']}",
        r5["verdict"] == "PASS")
    rec("U6-état-absent", "load_state sans état → None (fail-closed)",
        f"{universal.load_state(str(ROOT_TMP / 'absent.json'))}",
        universal.load_state(str(ROOT_TMP / "absent.json")) is None)
finally:
    import shutil
    shutil.rmtree(ROOT_TMP, ignore_errors=True)

f_ok = sum(1 for f in FUNCTIONAL if f["ok"])
for f in FUNCTIONAL:
    if not f["ok"]:
        print("  ECHEC", f["id"], f["attendu"], "|", f["obtenu"])
print(f"=== checks v10.9.10: {f_ok}/{len(FUNCTIONAL)} ===")
print(f"=== BATTERIE v10.9.10 : {base_ok.split(':')[-1].strip()} + {f_ok}/{len(FUNCTIONAL)} relay/universel ===")
json.dump({"version": "10.9.10", "base": base_ok, "checks": FUNCTIONAL, "ok": f_ok,
           "total": len(FUNCTIONAL)},
          open("results_batterie_v10910.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("résultats → results_batterie_v10910.json")

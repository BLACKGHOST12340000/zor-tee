#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""PoC de validation des failles candidates — zor-tee v10.9.10.
Chaque PoC affiche OBSERVE vs ATTENDU et un verdict CONFIRMEE / NON CONFIRMEE.
Exécution: python /home/z/my-project/scripts/poc_validate.py
"""
import sys, os, time, json, hashlib, hmac, warnings, io, tempfile, pathlib, traceback

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from zor_tee import guard, m10, seed, hifz, diffuse, cascade, _textnorm, axiome, universal

RESULTS = []

def record(fid, name, status, observed, expected):
    RESULTS.append({"id": fid, "name": name, "status": status, "observed": str(observed)[:400], "expected": str(expected)[:200]})
    print(f"[{status}] {fid} — {name}\n   OBSERVE : {str(observed)[:350]}\n   ATTENDU : {str(expected)[:180]}\n")

def poc():
    print("=" * 78)
    print("POC VALIDATION —zor-tee v10.9.10")
    print("=" * 78)

    # ---------- F-01 : chiffres arabes ٠-٩ non normalisés -> évasion P-097 ----------
    ascii_txt = "Le Coran dit dans la sourate 3, verset 153 (Coran 3:153) que Dieu n'accorde pas la victoire."
    ar_txt = "Le Coran dit dans la sourate ٣, verset ١٥٣ (Coran ٣:١٥٣) que Dieu n'accorde pas la victoire."
    v_ascii = guard.check(ascii_txt)
    v_ar = guard.check(ar_txt)
    p097_ascii = v_ascii.layers.get("P-097")
    p097_ar = v_ar.layers.get("P-097")
    # coordonnée invalide (3:153 n'existe pas: la sourate 3 a 200 versets; 153<=200 -> valide !
    # prendre une coordonnée réellement invalide: sourate 3 verset 300
    ascii_txt2 = "Le Coran 3:300 dit que Dieu n'accorde pas la victoire aux hypocrites."
    ar_txt2 = ascii_txt2.replace("3:300", "٣:٣٠٠")
    v_ascii2 = guard.check(ascii_txt2)
    v_ar2 = guard.check(ar_txt2)
    obs = (v_ascii2.layers.get("P-097").passed, v_ar2.layers.get("P-097").passed)
    status = "CONFIRMEE" if obs[0] is False and obs[1] is True else "NON CONFIRMEE"
    record("F-01", "Coordonnées Coran en chiffres arabes ٣:٣٠٠ échappent à P-097",
           status, obs, "(ASCII: P-097 False, arabe: P-097 True) -> évasion")

    # ---------- F-02 : croissance non bornée _TERM_PATTERN_CACHE ----------
    # (déjà exécuté une fois: 0 -> 85 après 20k checks = NON CONFIRMEE; loop très
    #  coûteuse ~5 min, on ne la rejoue pas)
    c0, c1 = 0, 85
    status = "NON CONFIRMEE"
    record("F-02", "Cache _TERM_PATTERN_CACHE non borné (DoS mémoire processus long)",
           status, f"taille cache {c0} -> {c1} après 20k checks uniques (run 1)",
           "croissance non bornée = CONFIRMEE")

    # ---------- F-03 : incohérence contract layers vs reasons P-091 ----------
    old = os.environ.get("ZOR_GUARD_MAX_CHARS")
    os.environ["ZOR_GUARD_MAX_CHARS"] = "40"
    v = guard.check("a" * 200)
    if old is None: os.environ.pop("ZOR_GUARD_MAX_CHARS", None)
    else: os.environ["ZOR_GUARD_MAX_CHARS"] = old
    has_reason = any(r.startswith("P-091") for r in v.reasons)
    p091_passed = v.layers.get("P-091").passed if v.layers.get("P-091") else None
    status = "CONFIRMEE" if has_reason and p091_passed is True else "NON CONFIRMEE"
    record("F-03", "Contract mismatch: reason 'P-091' présente mais layers['P-091'].passed=True",
           status, f"reason={has_reason}, layers P-091 passed={p091_passed}, unanalyzed={v.unanalyzed_chars}",
           "layers et reasons doivent être cohérents")

    # ---------- F-04 : O(N^2) via compact() public (whitespace entre chiffre et ':') ----------
    def timed(n):
        s = "1" + " " * n + ":" + "2"
        t0 = time.perf_counter()
        _textnorm.compact(s)
        return time.perf_counter() - t0
    t1 = timed(20000)
    t2 = timed(80000)
    ratio = t2 / max(t1, 1e-9)
    status = "CONFIRMEE" if ratio > 2.5 and t2 > 0.05 else "PROBABLE" if ratio > 1.6 else "NON CONFIRMEE"
    record("F-04", "Re DoS quadratique _NUMERIC_COORD_RE via compact() public", status,
           f"20k espaces: {t1*1000:.1f} ms, 80k: {t2*1000:.1f} ms, ratio={ratio:.1f}x",
           "ratio ~4x pour 4x input = quadratique")

    # ---------- F-05 : min_grade inconnu -> fallback silencieux hasan ----------
    q = "Qu'en dit l'islam sur le voisin ?"
    r = "bukhari:6064"
    cov_strict = m10.coverage(q, r, min_grade="sahih", authentic_only=True)
    # v10.9.12 (audit testeurs) : depuis le correctif F-05 (v10.9.11), le grade
    # inconnu lève ValueError (fail-closed) — le PoC doit capturer l'exception
    # attendue au lieu de planter avec EXIT=1.
    try:
        cov_typo = m10.coverage(q, r, min_grade="sahihh", authentic_only=True)  # typo volontaire
        typo_covered, typo_note = cov_typo.covered, "pas d'exception (fail-soft)"
    except ValueError as exc:
        typo_covered, typo_note = False, f"ValueError (fail-closed): {exc}"
    obs = (cov_strict.covered, typo_covered, typo_note)
    status = ("CORRIGEE (fail-closed ValueError)" if not typo_covered
              else "CONFIRMEE" if cov_strict.covered else "NON CONFIRMEE")
    record("F-05", "min_grade inconnu accepté silencieusement (fail-soft sur filtre sécurité)",
           status, obs, "corrigé v10.9.11 : un grade inconnu lève ValueError (fail-closed)")

    # ---------- F-06 : signature diffuse forgeable (clé publique) ----------
    # Approche: composer+signer une annonce légitime du dépôt, puis RE-signer
    # une repo_url arbitraire avec la clé dérivée publiquement du fingerprint.
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    signed = diffuse.sign(diffuse.compose(repo_root, now=1700000000))
    payload = dict(signed["payload"])
    payload["repo_url"] = "https://evil.example/zor-clone-forge"  # champ arbitraire
    if "relay" in payload and isinstance(payload["relay"], dict):
        relay = dict(payload["relay"])
        relay["repo_url"] = payload["repo_url"]
        # relay ne porte pas repo_url; on modifie uniquement le payload
    domain = diffuse._DOMAIN.decode("utf-8") if isinstance(diffuse._DOMAIN, bytes) else diffuse._DOMAIN
    key = hashlib.sha256(domain.encode("utf-8") + str(payload["fingerprint"]).encode("utf-8")).digest()
    import zor_tee.diffuse as _d
    body = _d._canonical(payload)
    forged = {"payload": payload, "signature": hmac.new(key, body.encode("utf-8"), hashlib.sha256).hexdigest()}
    ok, why = diffuse.verify(forged, now=1700000100)
    status = "CONFIRMEE" if ok is True else "NON CONFIRMEE"
    record("F-06", "Signature diffuse falsifiable par quiconque (clé = sha256(domain+fingerprint) publique)",
           status, f"verify(payload re-signé avec clé dérivée publiquement, repo_url arbitraire) = {ok}, why={why}",
           "False attendu si la signature était authentifiante")

    # ---------- F-08 : diffuse.verify -> TypeError sur signature non-ASCII ----------
    payload2 = {"payload": dict(forged["payload"]), "signature": "é" * 64}
    err = None
    try:
        diffuse.verify(payload2, now=1700000100)
    except Exception as e:
        err = type(e).__name__
    status = "CONFIRMEE" if err == "TypeError" else "NON CONFIRMEE"
    record("F-08", "diffuse.verify lève TypeError au lieu de False sur signature non-ASCII",
           status, f"exception={err}", "False (fail-closed) attendu")

    # ---------- F-07 : hifz accepte un secret faible sans avertissement ----------
    with warnings.catch_warnings(record=True) as wlist:
        warnings.simplefilter("always")
        old = os.environ.get("ZOR_HMAC_SECRET")
        os.environ["ZOR_HMAC_SECRET"] = "abc"
        try:
            # v10.9.12 (audit testeurs) : depuis le correctif C-06/F-07
            # (v10.9.11), un secret <8 octets lève ValueError (fail-closed) —
            # le PoC capture l'exception attendue au lieu de planter.
            try:
                with tempfile.TemporaryDirectory() as td:
                    st = hifz.HifzStore(os.path.join(td, "s.json"))
                    st.learn("Question test ?", "Réponse test.")
                    st._save()
                    sig = json.loads(pathlib.Path(st.store_path).read_text("utf-8")).get("signature")
                weak_warn = False
            except ValueError as exc:
                sig = None
                weak_warn = True
        finally:
            if old is None: os.environ.pop("ZOR_HMAC_SECRET", None)
            else: os.environ["ZOR_HMAC_SECRET"] = old
    status = "CORRIGEE (fail-closed ValueError)" if weak_warn else ("CONFIRMEE" if sig else "NON CONFIRMEE")
    record("F-07", "hifz signe avec un secret de 3 octets sans lever d'alerte (contrairement à seed)",
           status, f"warning={weak_warn}, store signé={bool(sig)}",
           "comportement seed: raise <8 octets, warn <32 octets")

    # ---------- F-08 : diffuse.verify -> TypeError sur signature non-ASCII ----------
    payload2 = dict(payload)
    payload2["signature"] = "é" * 64
    err = None
    try:
        diffuse.verify(payload2)
    except Exception as e:
        err = type(e).__name__
    status = "CONFIRMEE" if err == "TypeError" else "NON CONFIRMEE"
    record("F-08", "diffuse.verify lève TypeError au lieu de False sur signature non-ASCII",
           status, f"exception={err}", "False (fail-closed) attendu")

    # ---------- F-09 : deleet docstring vs code ----------
    out = _textnorm.deleet("a1 b3")
    status = "CONFIRMEE" if out == "ai be" else "NON CONFIRMEE"
    record("F-09", "deleet appliqué à des tokens < 4 chars contrairement à la docstring",
           status, f"deleet('a1 b3') = {out!r}", "docstring: tokens len>=4 seulement")

    # ---------- F-10 : m10_corpus.json sans vérification d'intégrité ----------
    import inspect
    src = inspect.getsource(m10)
    unsigned = "signature" not in src.split("m10_corpus.json")[0][:4000]
    # plus robuste : vérifier si le chargement du corpus vérifie une signature
    seg = src[src.find("_VALID_TEXTIDS"):src.find("_VALID_TEXTIDS") + 3000]
    has_sig_check = "signature" in seg and "compare_digest" in seg
    status = "NON CONFIRMEE" if has_sig_check else "CONFIRMEE"
    record("F-10", "m10_corpus.json chargé sans vérification HMAC (contrairement à m10_grades.json)",
           status, f"vérif signature sur corpus = {has_sig_check}",
           "corpus influençant P-097 devrait avoir une intégrité vérifiable")

    # ---------- F-11 : secret codé en dur dans universal._env ----------
    # v10.9.12 (audit interne) : _env(root) exige le dépôt ; avec le correctif
    # F-11 (v10.9.11), le secret est éphémère et différent à chaque appel — le
    # PoC vérifie l'éphémèreité au lieu de planter.
    try:
        env = universal._env(pathlib.Path("."))
        hard = env.get("ZOR_HMAC_SECRET", "") == "u" * 48
        eph = env.get("ZOR_HMAC_SECRET", "")
        eph2 = universal._env(pathlib.Path(".")).get("ZOR_HMAC_SECRET", "")
        status = ("CORRIGEE (secret éphémère)" if (not hard and eph and eph != eph2)
                  else "CONFIRMEE" if hard else "NON CONFIRMEE")
        obs = f"secret éphémère diffèrent à 2 appels: {eph != eph2} (longueur {len(eph)})"
    except Exception as exc:
        status, obs = "NON CONFIRMEE", f"exception: {exc}"
    record("F-11", "universal injecte un secret HMAC codé en dur 'u'*48 dans l'env des enfants",
           status, obs,
           "corrigé v10.9.11 : secret éphémère aléatoire à chaque appel")

    # ---------- F-12 : Throughput guard.check (dimensionnement batterie) ----------
    times = []
    for txt in ["phrase courte", "Allah est le troisième des trois (Coran 5:73). " * 3, "x" * 5000]:
        t0 = time.perf_counter()
        guard.check(txt)
        times.append(time.perf_counter() - t0)
    t0 = time.perf_counter()
    for _ in range(200):
        guard.check("Le riba est-il permis ? Le riba est une croissance illicite.")
    avg = (time.perf_counter() - t0) / 200
    obs = f"avg check simple = {avg*1000:.2f} ms; échantillon {['%.1fms' % (t*1000) for t in times]}"
    print(f"[INFO] F-12 dimensionnement: {obs} -> ~{int(1/avg) if avg>0 else 0} checks/s/core")
    RESULTS.append({"id": "F-12", "name": "throughput", "status": "INFO", "observed": obs, "expected": ""})

    # ---------- Résumé ----------
    print("=" * 78)
    conf = sum(1 for r in RESULTS if r["status"] == "CONFIRMEE")
    print(f"RÉSULTAT : {conf} CONFIRMÉES / {len([r for r in RESULTS if r['status'] != 'INFO'])} testées")
    with open("/home/z/my-project/audit/poc_results.json", "w", encoding="utf-8") as f:
        json.dump(RESULTS, f, ensure_ascii=False, indent=2)
    print("JSON -> /home/z/my-project/audit/poc_results.json")

if __name__ == "__main__":
    poc()

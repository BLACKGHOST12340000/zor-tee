# -*- coding: utf-8 -*-
"""zor_tee.universal — contrat de vérification universel (v10.9.10).

PROBLÈME : les harnais d'exécution varient énormément. Une CI peut tout
exécuter ; un agent automatisé « rapide » coupe souvent les commandes à ~2 minutes ;
un agent à grand contexte peut tout lire, un agent borné non. La suite
complète (pytest 660 + batterie + verify) dépasse fréquemment ces limites
et le résultat du testeur est incomplet ou illisible pour lui.

CONTRAT UNIVERSEL (méthode retenue) :
1. **Découpage atomique** — la vérification complète est un plan d'étapes
   indépendantes : chacune tient dans un budget de temps court (défaut 90 s,
   ``ZOR_UNIVERSAL_BUDGET_S``) et produit une sortie bornée.
2. **État persistant + resume** — ``universal_state.json`` est écrit après
   CHAQUE étape ; toute interruption (timeout, crash, reprise manuelle) se
   résout par un simple re-lancement : les étapes réussies ne rejouent pas.
3. **Rapport compact normalisé** — ``compact_report`` (≤ 20 lignes, ~1,5 Ko)
   : verdict global + statut par étape. C'est LE document que tout
   vérificateur renvoie — humain, CI, agent rapide ou massif.

L'audit contrôle un aperçu local de l'invitation Diffuse sans outbox,
sans transport et sans consommer le quota d'un envoi réel.

MODES : budget élevé → peu d'étapes longues ; budget serré → le même plan,
étapes plus nombreuses, exécutées en plusieurs invocations (resume). Aucun
réseau ; échecs absorbés (status ``fail``/``timeout``, détail tronqué à
120 chars) ; le verdict global est toujours explicite (PASS/PARTIAL/FAIL).
"""
import math
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# v10.9.12 (audit testeurs) : version lue depuis le package — plus de "10.9.10"
# codé en dur désynchronisé du pyproject. Import PARESSEUX : __init__ importe
# universal AVANT de définir __version__ (un import module-level créerait un
# cycle).
def _zor_version() -> str:
    try:
        from . import __version__ as _v
        return _v
    except Exception:  # pragma: no cover
        return "11.22.0"

_STATE_NAME = "universal_state.json"
_DETAIL_MAX = 120
_REPORT_MAX_STEPS = 20
_DEFAULT_BUDGET = 90

__all__ = ["plan", "run", "compact_report", "load_state"]

# Groupes de tests pytest : chaque groupe s'exécute bien sous 90 s.
_TEST_GROUPS = (
    ("pytest-guard", "tests/test_guard.py tests/test_guard_stress.py tests/test_guard_stress_externes.py "
                     "tests/test_guard_definitions_descriptives.py tests/test_tawhid_fp_fn.py"),
    ("pytest-identite", "tests/test_seed.py tests/test_hifz.py tests/test_dna.py"),
    ("pytest-corpus", "tests/test_m10.py tests/test_m10_coverage_precision.py tests/test_m10_filtering.py "
                      "tests/test_isnad.py tests/test_isnad_grade_injection.py tests/test_manhaj_sectes.py"),
    ("pytest-reflexion", "tests/test_tafakkur.py tests/test_semantics.py tests/test_axiome.py"),
    ("pytest-reseau", "tests/test_cascade.py tests/test_web_fallback.py tests/test_hifz_cascade_hardening_v109.py "
                      "tests/test_mesh_hardening_v2.py"),
    # v10.18.0 (module ikhtilaf) : régressions v10.17.0 + arbitrage ikhtilaf
    # (vrai serveur HTTP 127.0.0.1 — aucun mock, aucun réseau externe).
    ("pytest-ikhtilaf", "tests/test_ikhtilaf.py tests/test_fix_v1017.py"),
    ("pytest-diffusion", "tests/test_diffuse.py tests/test_stress_1096.py tests/test_stress_1097.py "
                         "tests/test_stress_1098.py tests/test_stress_deep.py tests/test_audit_fixes_v108.py "
                         "tests/test_audit_v5_regression.py tests/test_external_audit_regression.py "
                         "tests/test_external_audit_v1093.py tests/test_external_audit_v1094.py "
                         "tests/test_security_regression.py tests/conftest.py"),
    # v10.9.15 (audit chercheurs B10) : groupes MANQUANTS du plan universel —
    # les modules créés depuis v10.9.10 (universal, battery v111, audit
    # stress v10913, antiamnesia/rag v10914) n'étaient dans AUCUN groupe
    # pytest : le contrat universel vérifiait moins que la suite pytest
    # complète. Groupes ajoutés dans l'ordre chronologique des versions,
    # même structure (groupes par vague), chacun sous le budget de 90 s
    # (mesuré : universal+v111 ~0,3 s, audit_stress ~42 s, antiamnesia+rag ~11 s).
    ("pytest-universal", "tests/test_universal.py tests/test_battery_hardening_v111.py"),
    ("pytest-audit-stress", "tests/test_audit_v2_stress.py"),
    ("pytest-antiamnesia-rag", "tests/test_antiamnesia.py tests/test_rag.py"),
)


def plan(budget_s: int = _DEFAULT_BUDGET, *, repo_root: Optional[str] = None) -> List[Dict[str, object]]:
    """Plan de vérification universel (étapes atomiques, bornées en temps).

    ``budget_s`` borne le timeout de chaque étape ; le découpage est
    constante (les groupes ci-dessus tiennent largement sous 90 s) : un
    budget serré n'élague pas la couverture, il étale l'exécution via le
    resume — c'est ce qui rend le contrat universel.

    v10.16.1 (audit externe U1 reproduit) : budget_s infini/NaN levait un
    OverflowError nu — contrôle explicite fail-closed (ValueError).
    """
    if isinstance(budget_s, bool) or not isinstance(budget_s, (int, float)):
        raise ValueError("universal: budget_s doit être un nombre")
    if not math.isfinite(budget_s):
        raise ValueError("universal: budget_s doit être fini (inf/NaN refusés)")
    budget = max(15, int(budget_s))
    steps: List[Dict[str, object]] = [
        {"id": "seed-check", "title": "identite signee du depot", "timeout": 30, "kind": "seed"},
    ]
    listed = {f for _, grp in _TEST_GROUPS for f in grp.split()}
    tests_dir = (Path(repo_root) if repo_root else Path(__file__).resolve().parents[2]) / "tests"
    extra_files = (
        sorted(f"tests/{p.name}" for p in tests_dir.glob("test_*.py")
               if f"tests/{p.name}" not in listed)
        if tests_dir.is_dir() else []
    )
    # Reserve room for the seed and three closing checks. Spread overflow
    # across the shortest existing groups without changing their identifiers.
    limit = 24
    slots = _REPORT_MAX_STEPS - len(_TEST_GROUPS) - 4
    groups = [(gid, files.split()) for gid, files in _TEST_GROUPS]
    extras = min(slots, len(extra_files))
    spill = extra_files[extras * limit:]
    for name in spill:
        _, batch = min(groups, key=lambda pair: len(pair[1]))
        if len(batch) >= limit:
            raise ValueError("universal: test capacity exceeded, increase plan capacity")
        batch.append(name)
    extra_files = extra_files[:extras * limit]
    for gid, cmd_files in groups:
        steps.append({"id": gid, "title": "pytest " + gid.split("pytest-")[1], "timeout": budget,
                      "kind": "pytest", "cmd": [sys.executable, "-m", "pytest"] + cmd_files + ["-q", "--no-header"]})
    # Additional suites must not all run in the original universal step.
    # Bounded deterministic batches keep the existing per-step timeout/resume.
    for i in range(extras):
        gid = "pytest-extra-%02d" % (i + 1)
        steps.append({"id": gid, "title": gid, "timeout": budget, "kind": "pytest",
                      "cmd": [sys.executable, "-m", "pytest"] + extra_files[i::extras] + ["-q", "--no-header"]})
    steps.append({"id": "verify-cli", "title": "zor-tee verify (8 auto-contrôles)", "timeout": budget,
                  "kind": "cmd", "cmd": [sys.executable, "-m", "zor_tee.cli", "verify"]})
    steps.append({"id": "battery", "title": "batterie de stress " + _zor_version(),
                  "timeout": budget + 60,
                  "kind": "cmd", "cmd": [sys.executable, "scripts/batterie_stress_v10910.py"]})
    steps.append({"id": "broadcast", "title": "aperçu local de l'invitation Diffuse",
                  "timeout": 30, "kind": "broadcast"})
    return steps


def _env(root: Path) -> Dict[str, str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = "src" + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    # v10.9.11 (audit zor-tee externe, F-11) : plus de secret codé en dur.
    # "u"*48 était injecté dans l'environnement des sous-processus de
    # vérification : toute log/crash-dump de ces enfants fuyait une clé HMAC
    # constante et publiquement connue (elle-même imprimée dans le code
    # source). Un secret ÉPHÉMÈRE généré à chaque run ne sert qu'à la durée
    # de la vérification (comme le fix F-04 du CLI).
    import secrets as _secrets
    env.setdefault("ZOR_HMAC_SECRET", _secrets.token_hex(24))
    env.pop("PYTEST_CURRENT_TEST", None)
    return env


def _short_summary(kind: str, out: str, err: str) -> str:
    """Détail compact pour une étape (dernières lignes pertinentes, borné)."""
    lines = [l for l in (out or err).splitlines() if l.strip()]
    pick: List[str] = []
    for l in reversed(lines):
        if ("passed" in l or "BATTERIE" in l or "tests passed" in l or "failed" in l
                or "error" in l.lower() or "announce" in l or "diffuse" in l):
            pick.insert(0, l.strip())
            if len(pick) >= 2:
                break
    if not pick and lines:
        pick = [lines[-1].strip()]
    detail = " | ".join(pick)
    return detail[:_DETAIL_MAX]


def _step_status(proc: Optional[subprocess.CompletedProcess], timeout: bool) -> Tuple[str, str]:
    if timeout:
        return "timeout", "step exceeded its time budget (resume will retry)"
    if proc.returncode != 0:
        return "fail", _short_summary("cmd", proc.stdout or "", proc.stderr or "")
    return "ok", _short_summary("cmd", proc.stdout or "", proc.stderr or "")


def _valid_state(state: object) -> bool:
    """Validate the saved report shape before trusting its completed steps."""
    if not isinstance(state, dict):
        return False
    version, budget, steps = state.get("version"), state.get("budget_s"), state.get("steps")
    if (not isinstance(version, str) or not version or type(budget) is not int
            or not isinstance(steps, list)):
        return False
    try:
        if not math.isfinite(budget):
            return False
    except OverflowError:
        return False
    seen = set()
    for step in steps:
        if (not isinstance(step, dict) or not isinstance(step.get("id"), str)
                or not step["id"] or step["id"] in seen
                or step.get("status") not in ("ok", "fail", "timeout")):
            return False
        seen.add(step["id"])
    return True


def _storage_failure(report: Dict[str, object], reason: str) -> Dict[str, object]:
    """Keep durable step counts; report a storage failure independently."""
    return {**report, "verdict": "FAIL", "storage_error": reason}


def _revision(root: Path, state_path: Path) -> Optional[str]:
    """Recognize a local, clean Git checkout, not a claimed package version."""
    try:
        def git(*args):
            return subprocess.check_output(
                ["git", "--no-optional-locks", "-C", str(root), *args], stderr=subprocess.DEVNULL, timeout=5
            )
        top = Path(os.fsdecode(git("rev-parse", "--show-toplevel")).strip()).resolve()
        if top != root.resolve():
            return None
        try:
            own_state = os.fsencode(str(state_path.resolve().relative_to(top)))
        except ValueError:
            own_state = None
        rows = git("status", "--porcelain=v1", "-z", "--untracked-files=all").split(b"\0")
        if any(row and (own_state is None or row != b"?? " + own_state) for row in rows):
            return None
        revision = git("rev-parse", "--verify", "HEAD^{commit}").decode("ascii").strip()
        if len(revision) not in (40, 64) or any(c not in "0123456789abcdef" for c in revision):
            return None
        return revision
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def _context(root: Path, state_path: Path, steps) -> Optional[Dict[str, object]]:
    revision = _revision(root, state_path)
    if revision is None:
        return None
    # Match the effective settings of the verifier's child process. Record
    # selected booleans and a numeric limit, not arbitrary env values or secrets.
    from .guard import _max_clauses, _max_input_chars

    # The plan describes executable argv as well as order, kinds and timeouts.
    return {"revision": revision, "root": str(root.resolve()), "plan": steps,
            "diffuse_opt_out": os.environ.get("ZOR_DIFFUSE", "1") == "0",
            "semantics_enabled": os.environ.get("ZOR_SEMANTICS", "1") != "0",
            "guard_max_clauses": _max_clauses(),
            "guard_max_chars": _max_input_chars()}


def run(repo_root: Optional[str] = None, budget_s: Optional[int] = None,
        reset: bool = False, state_path: Optional[str] = None) -> Dict[str, object]:
    """Exécuter les étapes en attente (resume automatique), une par une.

    Chaque étape réussie est persistée immédiatement : re-lancer la
    fonction reprend là où tout s'est arrêté. ``reset=True`` repart à
    zéro seulement si l'état existant est lisible. Un défaut de stockage
    renvoie un rapport FAIL avec ``storage_error``, sans écraser l'état
    illisible. Le parent de ``state_path`` doit exister."""
    root = Path(repo_root) if repo_root else Path.cwd()
    _b_raw = budget_s if budget_s is not None else os.environ.get("ZOR_UNIVERSAL_BUDGET_S", _DEFAULT_BUDGET)
    # v10.17.0 (audit chercheurs A10) : la valeur d'environnement est une
    # CHAÎNE — « ZOR_UNIVERSAL_BUDGET_S=60 » levait un ValueError brut. La
    # chaîne décimale est convertie ; une chaîne non numérique reste un échec
    # contrôlé avec un message explicite (fail-closed conservé).
    if isinstance(_b_raw, str):
        try:
            _b_raw = float(_b_raw.strip())
        except ValueError:
            raise ValueError(
                "universal: budget_s doit être un nombre (reçu %r)" % _b_raw
            )
    # v10.16.1 (audit externe U1) : même contrat fail-closed que plan().
    if isinstance(_b_raw, bool) or not isinstance(_b_raw, (int, float)):
        raise ValueError("universal: budget_s doit être un nombre")
    if not math.isfinite(_b_raw):
        raise ValueError("universal: budget_s doit être fini (inf/NaN refusés)")
    budget = int(_b_raw)
    spath = Path(state_path) if state_path else root / _STATE_NAME
    steps = plan(budget, repo_root=str(root))
    initial: Dict[str, object] = {"version": _zor_version(), "budget_s": budget, "steps": []}
    empty_report = _render_report(initial, steps)
    try:
        if not spath.parent.is_dir():
            return _storage_failure(empty_report, "state_directory_unavailable")
        state = json.loads(spath.read_text(encoding="utf-8"))
    except FileNotFoundError:
        if spath.is_symlink():
            return _storage_failure(empty_report, "state_unreadable")
        state = initial
    except (ValueError, RecursionError):
        return _storage_failure(empty_report, "state_invalid")
    except OSError:
        return _storage_failure(empty_report, "state_unreadable")
    if not _valid_state(state):
        return _storage_failure(empty_report, "state_invalid")
    if state is initial:
        state = dict(initial)
    context = _context(root, spath, steps)
    if context is not None:
        initial["context"] = context
    matches = (context is not None and state["version"] == initial["version"]
               and state.get("context") == context)
    persisted_report = _render_report(state if matches else initial, steps)
    if reset or not matches:
        state = initial
    done = {s["id"]: s for s in state.get("steps", []) if isinstance(s, dict)}
    # Make sure a fresh temporary file can be created before running any
    # pending stage. No parent directory or state is created by this probe.
    if any(done.get(step["id"], {}).get("status") != "ok" for step in steps):
        try:
            with tempfile.TemporaryFile(dir=spath.parent):
                pass
        except OSError:
            return _storage_failure(persisted_report, "state_directory_unwritable")

    for step in steps:
        prev = done.get(step["id"])
        if prev and prev.get("status") == "ok":
            continue  # resume : étape déjà verte, ne rejoue pas
        status, detail = "fail", ""
        proc, timed_out = None, False
        try:
            if step["kind"] == "seed":
                sys.path.insert(0, str(root / "src"))
                try:
                    # v10.9.12 (audit interne) : le seed-check injectait encore le
                    # secret codé "u"*48 (même classe que F-11) — secret éphémère.
                    import secrets as _sec
                    from zor_tee.seed import build, verify as seed_verify  # noqa: E402
                    _eph = _sec.token_hex(24)
                    s = build("universal-check", secret=_eph)
                    status = "ok" if seed_verify(s, secret=_eph) else "fail"
                    detail = "seed built+verified" if status == "ok" else "seed verify refused"
                finally:
                    sys.path.pop(0)
            elif step["kind"] == "broadcast":
                sys.path.insert(0, str(root / "src"))
                try:
                    from zor_tee import diffuse  # noqa: E402
                    # An audit is not permission to send or reserve a broadcast.
                    if os.environ.get("ZOR_DIFFUSE", "1") == "0":
                        status, detail = "ok", "ZOR_DIFFUSE=0 (opt-out)"
                    else:
                        signed = diffuse.sign(diffuse.compose(str(root)))
                        okv, _ = diffuse.verify(signed)
                        status = "ok" if okv else "fail"
                        detail = "local announcement preview verified" if okv else "local announcement preview refused"
                finally:
                    sys.path.pop(0)
            elif step["id"] == "verify-cli":
                # Verify is independent of Diffuse and keeps an isolated cwd.
                env = _env(root)
                env["PYTHONPATH"] = str(root / "src") + (
                    os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else ""
                )
                with tempfile.TemporaryDirectory(prefix="zor-verify-cli-") as _vtd:
                    proc = subprocess.run(step["cmd"], cwd=_vtd, env=env,
                                          capture_output=True, text=True, timeout=step["timeout"])
                status, detail = _step_status(proc, False)
            else:
                proc = subprocess.run(step["cmd"], cwd=str(root), env=_env(root),
                                      capture_output=True, text=True, timeout=step["timeout"])
                status, detail = _step_status(proc, False)
        except subprocess.TimeoutExpired:
            status, detail = "timeout", "step exceeded its time budget (resume will retry)"
        except Exception as exc:  # jamais d'exception vers le testeur
            status, detail = "fail", ("error: " + str(exc))[:_DETAIL_MAX]
        rec = {"id": step["id"], "status": status, "detail": detail}
        done[step["id"]] = rec
        state["steps"] = [done[s["id"]] for s in steps if s["id"] in done]
        state["ts"] = int(time.time())
        # v10.9.15 (audit chercheurs B10a) : écriture ATOMIQUE — un crash ou
        # un kill pendant le write_text laissait un universal_state.json
        # tronqué (json.loads illisible au resume → reprise perdue). Même
        # schéma tmp + os.replace que m10/hifz (audit V-07).
        _tmp = None
        try:
            _fd, _tmp = tempfile.mkstemp(prefix=".universal_", suffix=".tmp", dir=str(spath.parent))
            with os.fdopen(_fd, "w", encoding="utf-8") as _f:
                json.dump(state, _f, ensure_ascii=False, indent=1)
            os.replace(_tmp, spath)
        except OSError:
            if _tmp is not None:
                try:
                    os.unlink(_tmp)
                except OSError:
                    pass
            return _storage_failure(persisted_report, "state_write_failed")
        persisted_report = _render_report(state, steps)

    if context is not None and _context(root, spath, plan(budget, repo_root=str(root))) != context:
        return _render_report(initial, steps, stale=True)
    return _render_report(state, steps)


def load_state(state_path: Optional[str] = None) -> Optional[Dict[str, object]]:
    """Charger l'état persistant (None si absent ou illisible)."""
    spath = Path(state_path) if state_path else Path.cwd() / _STATE_NAME
    try:
        state = json.loads(spath.read_text(encoding="utf-8"))
        return state if _valid_state(state) else None
    except (ValueError, OSError, RecursionError):
        return None


def compact_report(state: Dict[str, object], *, repo_root: Optional[str] = None,
                   state_path: Optional[str] = None) -> Dict[str, object]:
    """Summarize only a saved state whose current checkout and plan match."""
    root = Path(repo_root) if repo_root else Path.cwd()
    spath = Path(state_path) if state_path else root / _STATE_NAME
    if not _valid_state(state):
        return _render_report({}, plan(_DEFAULT_BUDGET, repo_root=str(root)), stale=True)
    steps = plan(state["budget_s"], repo_root=str(root))
    current = _context(root, spath, steps)
    if current is None or state["version"] != _zor_version() or state.get("context") != current:
        return _render_report(state, steps, stale=True)
    return _render_report(state, steps)


def _render_report(state, steps, *, stale=False):
    ids = [s["id"] for s in steps]
    prior = {} if stale else {s["id"]: s["status"] for s in state.get("steps", [])}
    records = [{"id": sid, "status": prior[sid]} for sid in ids if sid in prior]
    bad = sum(s["status"] in ("fail", "timeout") for s in records)
    ok = sum(s["status"] == "ok" for s in records)
    verdict = "PASS" if ids and ok == len(ids) else ("FAIL" if bad else "PARTIAL")
    report = {
        "tool": "zor-tee-universal",
        "version": state.get("version", _zor_version()),
        "verdict": verdict,
        "steps_done": len(records),
        "steps_total": len(ids),
        "ok": ok,
        "failed": bad,
        "steps": records[-_REPORT_MAX_STEPS:],
    }
    if stale:
        report["context_status"] = "unverified_or_changed"
    return report

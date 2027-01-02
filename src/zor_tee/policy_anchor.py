"""Local policy fingerprint, not a signature or provider/answer attestation.

File hashes are re-read at each check: a stale cached snapshot cannot hide a
change. Runtime settings and the active M10 tables are bound as well. This is
a local drift detector, not a defence against arbitrary process compromise.
"""
from __future__ import annotations
import hashlib
import hmac
import json
import os
from pathlib import Path
from typing import Dict, Tuple
from ._local_storage import checked_path, regular_fd, read_regular

_CRITICAL_MODULES = (
    "guard.py", "context_integrity.py", "proposition_scope.py", "independent_semantic.py", "semantic_triage.py", "source_quorum.py", "independent_invariants.py", "source_entailment.py", "reviewed_proof.py", "auto_improvement.py", "evolution.py", "release_manager.py", "incident_exchange.py", "local_quran.py", "manhaj.py", "semantics.py", "_textnorm.py", "m10.py",
    "citation_observation.py", "tahqiq.py", "terrain.py", "terrain_chat.py", "update_notice.py",
    "documentary_release.py", "terrain_documentary.py", "policy_anchor.py", "host_publication.py",
    "guardian_journal.py", "host_session.py", "_local_storage.py",
    "axiome.py", "tawhid.py",
    "__init__.py", "tafakkur.py", "ancrage.py", "antiamnesia.py",
    "dna.py", "cascade.py", "universal.py", "ikhtilaf.py", "hifz.py",
    "isnad.py", "tafsir.py", "source_fidelity.py", "verified_host.py",
    "terrain_credit.py", "dataset_admission.py", "claim_review.py", "unified_anchor.py",
    "universal_profile.py",
    "checkpoint_registry.py",
)
_CORPUS_FILES = ("m10_corpus.json", "m10_whitelist_overlay.json",
                 "tahqiq_sondes.json", "documentary_1627_manifest.json",
                 "axiome_core.json", "axiome_piliers.json", "m10_documentary_library.json")


def _canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with os.fdopen(regular_fd(path, os.O_RDONLY), "rb") as fh:
        if os.fstat(fh.fileno()).st_size > 64 * 1024 * 1024:
            raise ValueError("policy component too large")
        total = 0
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            total += len(chunk)
            if total > 64 * 1024 * 1024:
                raise ValueError("policy component too large")
            h.update(chunk)
    return h.hexdigest()


def _unique_pairs(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate policy JSON key")
        out[k] = v
    return out


def _invalid_constant(_):
    raise ValueError("nonfinite policy JSON")


def _sealed_axiome_sha256(path, pin):
    # Hash and validate the exact same safely read bytes. A new session
    # must not simply pin an already modified axiome as its new policy.
    raw = read_regular(path, 1024 * 1024)
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs,
                     parse_constant=_invalid_constant)
    if type(obj) is not dict or not hmac.compare_digest(hashlib.sha256(_canonical(obj)).hexdigest(), pin):
        raise ValueError("sealed axiome integrity failure")
    return hashlib.sha256(raw).hexdigest()


def anchor_snapshot() -> Dict[str, object]:
    """Return a fresh independent snapshot; required missing files fail closed."""
    from . import __version__ as version, guard, m10, axiome, semantics as sem, hifz
    pkg_dir = checked_path(__file__).parent
    sealed = {"axiome_core.json": axiome.PINNED_CORE_SHA256,
              "axiome_piliers.json": axiome.PINNED_PILIERS_SHA256}
    # No hidden alternate axiome path is bound under the packaged filename.
    if (checked_path(axiome._CORE_PATH) != pkg_dir / "axiome_core.json"
            or checked_path(axiome._PILIERS_PATH) != pkg_dir / "axiome_piliers.json"):
        raise ValueError("unexpected active axiome path")
    components = {name: (_sealed_axiome_sha256(pkg_dir / name, sealed[name])
                         if name in sealed else _file_sha256(pkg_dir / name))
                  for name in _CRITICAL_MODULES + _CORPUS_FILES}
    # Bind the loaded tables (including validated local imports) rather than
    # leaking data-directory paths or the operator's secret.
    with m10._M10_IMPORT_LOCK:
        components["active_m10"] = hashlib.sha256(_canonical({
            "ids": sorted(m10._VALID_TEXTIDS),
            "grades": dict(m10._PER_HADITH_GRADES),
            "integrity": m10.corpus_integrity(),
        })).hexdigest()
    if not hmac.compare_digest(components["m10_documentary_library.json"],
                               m10._DOCUMENTARY_LIBRARY_SHA256):
        raise ValueError("M10 documentary library integrity failure")
    config = {
        "semantics": bool(guard._SEMANTICS_ENABLED and os.environ.get("ZOR_SEMANTICS", "1") != "0"),
        "max_chars": guard._max_input_chars(), "max_clauses": guard._max_clauses(),
        "sem_nli_lift": os.environ.get("ZOR_SEM_NLI_LIFT", "0") == "1",
        "sem_nli_backend_attached": sem._NLI_BACKEND is not None,
        "terrain_ancrage": os.environ.get("ZOR_TERRAIN_ANCRAGE", "1") != "0",
        "terrain_enabled": os.environ.get("ZOR_TERRAIN_ENABLED", "0") == "1",
        "terrain_strict": os.environ.get("ZOR_TERRAIN_STRICT", "0") == "1",
        "allow_private_pack_hosts": os.environ.get("ZOR_ALLOW_PRIVATE_PACK_HOSTS", "0") == "1",
        "hifz_trust_signed": bool(hifz._TRUST_SIGNED_STORES),
        "m10_corpus_strict": os.environ.get("ZOR_M10_CORPUS_STRICT", "0") == "1",
        "ikhtilaf": os.environ.get("ZOR_IKHTILAF", "0") == "1",
    }
    content = {"version": version, "components": components, "config": config}
    return {**content, "policy_sha256": hashlib.sha256(_canonical(content)).hexdigest()}


def policy_sha256() -> str:
    return str(anchor_snapshot()["policy_sha256"])


def verify_anchor(expected_sha256: str) -> Tuple[bool, str]:
    if (type(expected_sha256) is not str or len(expected_sha256) != 64
            or not all(c in "0123456789abcdef" for c in expected_sha256)):
        return False, "invalid expected policy_sha256"
    try:
        actual = policy_sha256()
    except (OSError, ValueError, RuntimeError):
        return False, "policy snapshot unavailable"
    if not hmac.compare_digest(actual, expected_sha256):
        return False, "policy_sha256 mismatch"
    return True, "ok"


def attach_anchor(payload: Dict[str, object], *, snapshot=None) -> Dict[str, object]:
    snap = anchor_snapshot() if snapshot is None else snapshot
    return {**payload, "policy_version": snap["version"], "policy_sha256": snap["policy_sha256"]}

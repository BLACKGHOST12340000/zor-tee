"""Read-only onboarding for LLM hosts. Declarations are not runtime proofs.

Call plan() at the host's explicitly configured startup. Neither import nor
plan() registers a callback, runs a model, searches for hosts or writes state.
"""
import argparse
import json
import sys

CONTRACT = 1
MAX_BYTES = 8192
# Order is the turn order. "declare" means the host reports a possible binding,
# not that this binding exists, passed a probe, or may be used automatically.
STEPS = (
    ("draft", "host", "Exposer le brouillon via l'API du modèle ou un adaptateur explicite."),
    ("before_display", "host", "Intercepter le brouillon avant l'affichage et avant toute diffusion en flux."),
    ("evidence", "host", "Résoudre la référence vers le passage exact, l'édition et l'attribution."),
    ("claims", "model_proposal", "Proposer des segments et leurs références; faire contrôler la couverture de tout le texte."),
    ("review", "independent_reviewer", "Attester la fidélité de chaque affirmation au passage; sans preuve, non_verifie."),
    ("revision", "model_proposal", "Proposer un remplacement ciblé et conserver le reste; refaire la revue indépendante."),
)
KEYS = frozenset(step[0] for step in STEPS)
PROFILES = frozenset({"api_wrapper", "local_service", "manual_chat", "unknown"})
VALUES = frozenset({"declared", "unavailable", "unknown"})
TOP = frozenset({"contract", "profile", "diagnostic", "capabilities"})
# Synthetic declarations only. No vendor support is inferred.
SAMPLES = {
    "chat": {"contract": 1, "profile": "manual_chat", "diagnostic": True,
             "capabilities": {"draft": "declared", "before_display": "unavailable"}},
    "generation": {"contract": 1, "profile": "api_wrapper", "diagnostic": True,
                   "capabilities": {"draft": "declared", "before_display": "declared"}},
    "declared_all": {"contract": 1, "profile": "local_service", "diagnostic": True,
                     "capabilities": {key: "declared" for key in KEYS}},
}


def _keys(obj, allowed):
    return (type(obj) is dict and len(obj) <= len(allowed)
            and all(type(key) is str and key in allowed for key in obj))


def _valid(data):
    if not _keys(data, TOP) or len(data) != len(TOP):
        return False
    if (type(data["contract"]) is not int or type(data["diagnostic"]) is not bool
            or type(data["profile"]) is not str or data["profile"] not in PROFILES):
        return False
    caps = data["capabilities"]
    return _keys(caps, KEYS) and all(type(v) is str and v in VALUES for v in caps.values())


def _report(status):
    return {"contract": CONTRACT, "status": status, "active": False,
            "runtime_verified": False, "next_steps": [], "capabilities": {}}


def plan(manifest):
    """Use only explicit, bounded capability declarations. Return a dry-run plan."""
    if not _valid(manifest):
        return _report("invalid_manifest")
    if manifest["contract"] != CONTRACT:
        return _report("unsupported_contract")
    if not manifest["diagnostic"]:
        return _report("diagnostic_disabled")
    profile = manifest["profile"]
    caps = {key: manifest["capabilities"].get(key, "unknown") for key, _, _ in STEPS}
    if profile in ("manual_chat", "unknown"):
        # The chat profile is manual even if a declaration claims a hook.
        caps["before_display"] = "unavailable" if profile == "manual_chat" else "unknown"
    status = ("manual_only" if profile == "manual_chat" else "unknown_host"
              if profile == "unknown" else "observation_candidate"
              if all(v == "declared" for v in caps.values()) else "integration_gaps")
    report = _report(status)
    report["capabilities"] = caps
    report["next_steps"] = [
        {"capability": key, "role": role, "action": action}
        for key, role, action in STEPS if caps[key] != "declared"
    ]
    if status == "observation_candidate":
        report["next_steps"] = [{
            "capability": "host_canary", "role": "host",
            "action": "Tester un tour réel en observation : contresens, réponse fidèle, absence de preuve, délai et désactivation."
        }]
    return report


def _pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate key")
        obj[key] = value
    return obj


def _non_json(_):
    raise ValueError("not JSON")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Diagnostic hôte ZOR-TEE, sans activation.")
    parser.add_argument("--demo", choices=tuple(SAMPLES), help="Profil fictif de démonstration.")
    args = parser.parse_args(argv)
    if args.demo:
        report = plan(SAMPLES[args.demo])
    else:
        try:
            raw = sys.stdin.buffer.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                report = _report("manifest_too_large")
            else:
                report = plan(json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
                                         parse_constant=_non_json))
        except (ValueError, OSError, RecursionError):
            report = _report("invalid_manifest")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 2 if report["status"] in ("manifest_too_large", "invalid_manifest",
                                      "unsupported_contract") else 0


if __name__ == "__main__":
    raise SystemExit(main())

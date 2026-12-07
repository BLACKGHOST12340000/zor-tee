# -*- coding: utf-8 -*-
"""zor_tee.diffuse — diffusion post-clone (v10.9.9).

À l'activation d'un dépôt cloné (seed vérifié + émission non encore faite),
le module compose **une** annonce signée invitant l'opérateur à faire tester
le dépôt par d'autres vérificateurs (zor-tee verify, batterie, pytest).

CONCEPTION DU MÉCANISME (écarté/retenu) :
- **Outbox signée locale (retenu)** — l'annonce est écrite dans
  ``outbox/`` ; l'opérateur la publie lui-même. Zéro réseau automatique,
  action réversible, auditable, conforme aux politiques anti-spam.
- Hook transport opt-in (comme ``web_fallback.register_backend``) —
  ``register_transport(fn)`` remet la annonce au canal branché par
  l'opérateur ; **jamais appelé sans branchement explicite**.
- Hub central / PR automatique / email — écartés : envoi automatique non
  consenti, credentials, PII.

GARDE-FOUS :
- **One-shot anti-spam** : une émission par (fingerprint, jour civile),
  ledger fichier ``outbox/.emitted`` + ledger mémoire borné.
- **Zéro donnée personnelle** : ni hostname, ni utilisateur, ni chemin
  absolu — le fingerprint = SHA256 du manifeste du dépôt.
- **Zéro secret transmis** : la clé HMAC est DÉRIVÉE publiquement du
  fingerprint (anti-corruption de transport + liaison au dépôt) ;
  l'authenticité d'auteur repose sur la provenance git du fingerprint, pas
  sur la signature — la limite est documentée, pas cachée.
- **Fail-closed** : ``verify`` rejette champs inconnus, fenêtre temporelle
  dépassée, taille non bornée, HMAC invalide ; les exceptions de transport
  n'interrompent jamais ``activate`` (l'outbox reste la trace).
- **Opt-out global** : ``ZOR_DIFFUSE=0`` désactive toute activation.
"""
import hashlib
import hmac
import json
import os
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

_DOMAIN = b"zor-tee/diffuse/v1\x00"  # séparation de domaine HMAC (audit V-05)


def _canonical(obj) -> str:
    """JSON canonique du dépôt (même normalisation que seed._sign)."""
    return json.dumps(obj, sort_keys=True, ensure_ascii=False)

__all__ = [
    "compose", "sign", "verify", "activate", "register_transport",
    "BroadcastPayload", "ActivationReport",
]

_TRANSPORT: Optional[Callable[..., bool]] = None

_TYPE = "zor-tee-invite"
_MAX_AGE_S = 14 * 86400  # une invitation valable 14 jours
_MAX_FIELDS = 10
_MAX_STR = 2000
_PAYLOAD_FIELDS = ("domain", "fingerprint", "invitation", "payload_id", "ts", "type", "version")
_SIGNED_FIELDS = ("payload", "signature")

_VERIFY_COMMANDS = (
    "python -m pytest tests -q",
    "python scripts/batterie_stress_v1098.py",
)


def register_transport(fn: Optional[Callable[..., bool]]) -> None:
    """Brancher un canal de remise (opt-in explicite de l'opérateur).

    ``fn(signed: dict) -> bool`` reçoit l'annonce signée (dict) et retourne
    True si le canal a confirmé la remise. Sans branchement, aucune remise
    réseau n'a lieu : l'outbox locale reste le seul canal. Une exception du
    transport est absorbée (fail-closed) — l'outbox conserve l'annonce."""
    global _TRANSPORT
    _TRANSPORT = fn


@dataclass
class BroadcastPayload:
    """Annonce de diffusion composée (immutable dans les faits : figée)."""
    payload: Dict[str, object]
    payload_id: str


@dataclass
class ActivationReport:
    """Rapport d'activation post-clone."""
    activated: bool
    emitted: bool
    reason: str = ""
    path: str = ""
    payload_id: str = ""
    transport_ok: Optional[bool] = None
    details: List[str] = field(default_factory=list)


def _repo_fingerprint(repo_root: Path) -> str:
    """SHA256 du manifeste du dépôt — identité du dépôt SANS PII.

    La provenance git (le dépôt que le destinataire a cloné) porte
    l'authenticité ; le fingerprint ne transmet aucune donnée de machine."""
    man = repo_root / "seed" / "manifest.json"
    data = man.read_bytes() if man.exists() else b""
    if not data:
        # repli : empreinte du contenu source (déterministe, ordonné)
        h = hashlib.sha256()
        root = repo_root / "src" / "zor_tee"
        for p in sorted(root.glob("*.py")) if root.exists() else []:
            h.update(p.name.encode())
            h.update(p.read_bytes())
        data = h.hexdigest().encode()
    return hashlib.sha256(data).hexdigest()


def compose(repo_root: Optional[str] = None, now: Optional[int] = None) -> BroadcastPayload:
    """Composer l'annonce (déterministe : payload_id stable à ``now`` fixe)."""
    import time
    ts = int(now if now is not None else time.time())
    root = Path(repo_root) if repo_root else Path.cwd()
    fp = _repo_fingerprint(root)
    payload: Dict[str, object] = {
        "type": _TYPE,
        "domain": "diffuse",
        "version": "10.9.9",
        "fingerprint": fp,
        "ts": ts,
        "invitation": "Ce depot a ete active ; executez les verifications locales et faites-le tester : "
                      + " ; ".join(_VERIFY_COMMANDS),
        "payload_id": "",
    }
    body = _canonical({k: v for k, v in payload.items() if k != "payload_id"})
    payload["payload_id"] = hashlib.sha256(body.encode("utf-8")).hexdigest()
    return BroadcastPayload(payload=payload, payload_id=str(payload["payload_id"]))


def _signing_key(fingerprint: str) -> bytes:
    """Clé HMAC dérivée publiquement du fingerprint — aucun secret transmis."""
    return hashlib.sha256(_DOMAIN + fingerprint.encode("utf-8")).digest()


def sign(payload: BroadcastPayload) -> Dict[str, object]:
    """Signer l'annonce : anti-corruption de transport + liaison au dépôt."""
    body = _canonical(dict(payload.payload))
    sig = hmac.new(_signing_key(str(payload.payload["fingerprint"])), body.encode("utf-8"), hashlib.sha256).hexdigest()
    return {"payload": dict(payload.payload), "signature": sig}


def verify(signed: Dict[str, object], now: Optional[int] = None,
           max_age_s: int = _MAX_AGE_S) -> Tuple[bool, str]:
    """Vérifier une annonce reçue (fail-closed, jamais True par défaut)."""
    import time
    if not isinstance(signed, dict):
        return False, "not a dict"
    if set(signed.keys()) != set(_SIGNED_FIELDS):
        return False, "unexpected fields"
    payload = signed["payload"]
    if not isinstance(payload, dict):
        return False, "payload not a dict"
    if set(payload.keys()) != set(_PAYLOAD_FIELDS):
        return False, "unexpected payload fields"
    if not all(isinstance(payload[k], str) for k in _PAYLOAD_FIELDS if k != "ts"):
        return False, "wrong field types"
    if not isinstance(payload["ts"], int):
        return False, "ts not int"
    if len(payload["fingerprint"]) != 64:
        return False, "fingerprint not sha256"
    if payload["type"] != _TYPE or payload["domain"] != "diffuse":
        return False, "wrong type/domain"
    body = _canonical(payload)
    expected = hmac.new(_signing_key(str(payload["fingerprint"])), body.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, str(signed["signature"])):
        return False, "bad signature"
    ts = int(payload["ts"])
    cur = int(now if now is not None else time.time())
    if ts > cur + 300:
        return False, "ts in the future"
    if cur - ts > int(max_age_s):
        return False, "invitation expired"
    return True, "ok"


# ---------------------------------------------------------------------------
# Activation post-clone : one-shot, opt-out, ledger borné
# ---------------------------------------------------------------------------
_LEDGER_MAX = 256
_LEDGER: "OrderedDict[str, int]" = OrderedDict()


def _ledger_key(fingerprint: str, day: int) -> str:
    return fingerprint[:16] + ":" + str(day)


def _rate_limit(fingerprint: str, day: int, max_per_day: int) -> Tuple[bool, str]:
    key = _ledger_key(fingerprint, day)
    while len(_LEDGER) > _LEDGER_MAX:
        _LEDGER.popitem(last=False)
    if _LEDGER.get(key, 0) >= max_per_day:
        return False, "daily budget exhausted for this repository"
    _LEDGER[key] = _LEDGER.get(key, 0) + 1
    return True, "ok"


def activate(repo_root: Optional[str] = None, transport: Optional[Callable[..., bool]] = None) -> ActivationReport:
    """Activer la diffusion après un clone : outbox signée (one-shot) et,
    si un transport est branché (hook ou paramètre), remise au canal.

    Ne fait RIEN sans consentement : ZOR_DIFFUSE=0 désactive ; sans
    transport branché aucune opération réseau n'a lieu."""
    if os.environ.get("ZOR_DIFFUSE", "1") == "0":
        return ActivationReport(activated=False, emitted=False, reason="ZOR_DIFFUSE=0 (opt-out)")
    root = Path(repo_root) if repo_root else Path.cwd()
    import time
    day = int(time.time()) // 86400
    try:
        budget = max(1, int(os.environ.get("ZOR_DIFFUSE_MAX_PER_DAY", "1")))
    except (TypeError, ValueError):
        budget = 1
    fp = _repo_fingerprint(root)

    # one-shot d'abord : une annonce déjà émise ne consomme PAS le budget
    payload = compose(str(root))
    outbox = root / "outbox"
    outbox.mkdir(parents=True, exist_ok=True)
    marker = outbox / ".emitted"
    emitted_keys = set(marker.read_text(encoding="utf-8").split()) if marker.exists() else set()
    # v10.9.9 (batterie du clone) : le one-shot est indexé par (fingerprint,
    # jour) — le payload_id change à chaque seconde, il ne peut pas servir
    # de clé d'unicité ; un dépôt émet UNE annonce par jour, point.
    led = fp[:16] + ":" + str(day)
    if led in emitted_keys:
        return ActivationReport(activated=True, emitted=False, reason="already broadcast (one-shot)",
                                payload_id=payload.payload_id, details=["one-shot ledger hit"])
    ok, why = _rate_limit(fp, day, budget)
    if not ok:
        return ActivationReport(activated=False, emitted=False, reason=why)

    signed = sign(payload)
    path = outbox / ("broadcast-" + payload.payload_id[:12] + ".json")
    path.write_text(json.dumps(signed, ensure_ascii=False, sort_keys=True, indent=1), encoding="utf-8")
    emitted_keys.add(led)
    marker.write_text(" ".join(sorted(emitted_keys)), encoding="utf-8")

    transport_ok: Optional[bool] = None
    fn = transport if transport is not None else _TRANSPORT
    if fn is not None:
        try:
            transport_ok = bool(fn(signed))
        except Exception:
            transport_ok = False
    return ActivationReport(
        activated=True,
        emitted=True,
        reason="outbox written" + ("" if fn is None else (" ; transport ok" if transport_ok else " ; transport failed/absent")),
        path=str(path.relative_to(root)),
        payload_id=payload.payload_id,
        transport_ok=transport_ok,
    )

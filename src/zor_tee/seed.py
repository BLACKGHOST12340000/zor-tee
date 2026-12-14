"""Seed module: HMAC-signed seed generation and verification.

A seed is a signed token that can be verified for integrity.
No self-propagation. The caller decides what to do with the seed.

SECURITY: No default HMAC secret. ZOR_HMAC_SECRET must be set,
or a secret must be passed explicitly. Production use without a
configured secret raises ValueError.
"""

import hashlib
import hmac
import json
import logging
import math
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, Optional

# v10.17.0 (audit chercheurs A2/A4) : version du payload synchronisée sur le
# paquet (fin du drift « 10.9.10 ») et bornage du TTL (10 ans, échec contrôlé).
_TTL_MAX_SECONDS = 10 * 365 * 24 * 3600


def _payload_version() -> str:
    """Version du paquet zor_tee (payload seed synchronisé, A2)."""
    try:
        from zor_tee import __version__ as _v
        return _v
    except Exception:  # pragma: no cover — import isolé (seed seul)
        return "10.17.0"


@dataclass
class Seed:
    """A signed seed token."""
    payload: Dict = field(default_factory=dict)
    signature: str = ""
    algorithm: str = "HMAC-SHA256"

    def to_dict(self) -> Dict:
        return {**self.payload, "signature": self.signature, "algorithm": self.algorithm}

    def to_json(self) -> str:
        # v10.9.15 (audit chercheurs B5c) : allow_nan=False — NaN/±Inf ne sont
        # pas du JSON RFC 8259 ; le fix seed-1 (v10.9.13) ne couvrait que
        # _sign. Échec propre : ValueError explicite (fail-closed cohérent
        # avec le reste du module), jamais d'émission de « NaN » invalide.
        try:
            return json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True, allow_nan=False)
        except (ValueError, TypeError) as exc:
            raise ValueError(
                "seed.to_json: payload non serialisable en JSON RFC 8259 "
                "(NaN/Inf ou type hostile) — refus fail-closed: %s" % exc
            ) from exc


def _get_secret(explicit_secret: Optional[str] = None) -> bytes:
    """Get the HMAC secret.

    Priority: explicit argument > ZOR_HMAC_SECRET env var.
    No fallback default. Returns None if no secret is configured.
    """
    if explicit_secret is not None:
        return explicit_secret.encode("utf-8")
    env_secret = os.environ.get("ZOR_HMAC_SECRET")
    if env_secret is not None:
        return env_secret.encode("utf-8")
    return b""  # No secret configured — caller must handle


# v10.8 (audit V-05): séparation de domaine HMAC — chaque sous-système
# préfixe son message (seed, magasin hifz, paquets mesh, grades m10) afin
# qu'une signature produite par l'un ne vérifie jamais dans un autre.
_SEED_DOMAIN = b"zor-tee/seed/v1\x00"


def _sign(payload: Dict, secret: bytes) -> str:
    """Compute HMAC-SHA256 signature of payload (domain-separated, audit V-05)."""
    # v10.9.13 (seed-1, audit testeurs) : NaN/±Inf interdits — le JSON
    # sérialisé (« NaN ») n'est pas du RFC 8259 et était signé tel quel.
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, allow_nan=False)
    return hmac.new(secret, _SEED_DOMAIN + canonical.encode("utf-8"), hashlib.sha256).hexdigest()


def build(node_id: str = "default", secret: Optional[str] = None,
          ttl_seconds: Optional[int] = 86400) -> Seed:
    """Build a new signed seed.

    Args:
        node_id: Identifier for the node creating this seed.
        secret: HMAC secret. If not provided, reads ZOR_HMAC_SECRET env var.
                  Raises ValueError if no secret is available.
        ttl_seconds: Expiration window (audit H-06). Default 24h; None means
                  no embedded expiry (legacy behaviour).

    Returns:
        A Seed object with payload and signature.

    Raises:
        ValueError: If no HMAC secret is configured, or the secret is too short.

    v10.6 (audit H-06): a strong-enough secret is required (>= 8 chars, a
    warning is emitted below 32) and the payload now carries "expires_at" so
    verify() rejects stale seeds.
    """
    key = _get_secret(secret)
    if not key:
        raise ValueError(
            "ZOR_HMAC_SECRET not set and no secret provided. "
            "Configure a strong HMAC secret before building seeds."
        )
    if len(key) < 8:
        raise ValueError(
            "HMAC secret too short (< 8 bytes). Use a random secret of at least "
            "32 bytes (e.g. secrets.token_hex(32))."
        )
    if len(key) < 32:
        import warnings
        warnings.warn(
            "HMAC secret is shorter than 32 bytes — entropy may be insufficient.",
            stacklevel=2,
        )
    payload = {
        # v10.17.0 (audit chercheurs A2, reproduit) : la version du payload est
        # synchronisée sur zor_tee.__version__ (fin du drift « 10.9.10 »).
        "version": _payload_version(),
        "node_id": node_id,
        "created": datetime.now(timezone.utc).isoformat(),
        "purpose": "response_verification",
    }
    if ttl_seconds is not None:
        # v10.16.1 (audit externe S1 reproduit) : ttl infini/NaN levait un
        # OverflowError nu — contrôle explicite fail-closed. Un ttl NÉGATIF
        # reste licite : il fabrique un jeton DÉJÀ EXPIRÉ (usage test/révocation,
        # l'expiration le rejette en aval — cf. test_seed_ttl_expire_rejete).
        # v10.17.0 (audit chercheurs A4 + audit interne ZOR-403, reproduits) :
        # un ENTIER GÉANT (10**20) levait encore une OverflowError brute depuis
        # timedelta — le ttl est désormais BORNÉ (10 ans), échec contrôlé I2.
        if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, (int, float)):
            raise ValueError("seed: ttl_seconds doit être un nombre (ou None)")
        if not math.isfinite(ttl_seconds):
            raise ValueError("seed: ttl_seconds doit être fini (inf/NaN refusés)")
        if ttl_seconds > _TTL_MAX_SECONDS:
            raise ValueError(
                "seed: ttl_seconds dépasse la borne de %d s (10 ans) — refusé "
                "(échec contrôlé, A4/ZOR-403)" % _TTL_MAX_SECONDS
            )
        from datetime import timedelta
        payload["expires_at"] = (datetime.now(timezone.utc) + timedelta(seconds=ttl_seconds)).isoformat()
    sig = _sign(payload, key)
    return Seed(payload=payload, signature=sig)


def verify(seed: Seed, secret: Optional[str] = None) -> bool:
    """Verify a seed's signature.

    Uses constant-time comparison to prevent timing attacks.
    v10.6 (audit H-06): rejects seeds past their "expires_at" if present, and
    never crashes on a non-string signature (audit H-04).

    Args:
        seed: The Seed to verify.
        secret: HMAC secret. If not provided, reads ZOR_HMAC_SECRET env var.

    Returns:
        True if the signature is valid, False otherwise.
        Returns False if no secret is configured.

    v10.9.15 (audit chercheurs B5a/B5b) : coercition d'entrée et symétrie de
    politique de clé — verify(None)/verify(<non-Seed>) retourne False
    proprement (raison loggable, jamais d'AttributeError), et une clé
    HMAC de moins de 8 octets est REFUSÉE comme l'exige déjà build()
    (sinon un jeton forgé avec un secret de 3 octets serait accepté).
    """
    # v10.9.15 (audit chercheurs B5a) : coercition de type fail-closed —
    # tout objet qui n'est pas un Seed est rejeté sans exception.
    if not isinstance(seed, Seed):
        logging.getLogger(__name__).debug(
            "seed.verify: entree non-Seed rejetee (%s) — audit chercheurs B5a",
            type(seed).__name__,
        )
        return False
    if not isinstance(seed.signature, str) or not seed.signature:
        return False
    key = _get_secret(secret)
    if not key:
        return False
    # v10.9.15 (audit chercheurs B5b) : symétrie avec build() — clé < 8
    # octets = refus de vérification (retour False, cohérent avec l'API bool).
    if len(key) < 8:
        logging.getLogger(__name__).debug(
            "seed.verify: cle HMAC trop courte (%d octets < 8) — refus "
            "(symetrie build, audit chercheurs B5b)", len(key),
        )
        return False
    exp = seed.payload.get("expires_at") if isinstance(seed.payload, dict) else None
    if exp:
        try:
            exp_dt = datetime.fromisoformat(str(exp))
            if exp_dt.tzinfo is None:
                exp_dt = exp_dt.replace(tzinfo=timezone.utc)
            if datetime.now(timezone.utc) >= exp_dt:
                return False  # expired seed (audit H-06)
        except (ValueError, TypeError):
            return False  # unparseable expiry: fail closed
    try:
        expected = _sign(seed.payload, key)
    except (TypeError, ValueError):
        # audit V-11 (ZOR-2026-005): a payload that cannot be canonically
        # serialized must fail closed instead of raising out of verify().
        return False
    # audit H-04: hex digests are always ASCII — a non-ASCII signature can
    # never be valid, and hmac.compare_digest raises on non-ASCII strings.
    if not seed.signature.isascii() or not expected.isascii():
        return False
    return hmac.compare_digest(seed.signature, expected)


def verify_dict(data: Dict, secret: Optional[str] = None) -> bool:
    """Verify a seed from a dictionary (e.g. loaded from JSON).

    Does NOT mutate the input dictionary. A shallow copy is made before
    removing the signature/algorithm fields.

    Args:
        data: Dictionary with payload fields and 'signature'.
        secret: HMAC secret. If not provided, reads ZOR_HMAC_SECRET env var.

    Returns:
        True if valid.
    """
    if not isinstance(data, dict):
        return False
    if "signature" not in data:
        return False
    if not isinstance(data["signature"], str):
        return False  # audit H-04: never crash on hostile types (int, list, dict)
    # Copy to avoid mutating the caller's dict
    data_copy = dict(data)
    sig = data_copy.pop("signature")
    algo = data_copy.pop("algorithm", "HMAC-SHA256")
    if not isinstance(algo, str):
        algo = "HMAC-SHA256"
    seed = Seed(payload=data_copy, signature=sig, algorithm=algo)
    return verify(seed, secret)


class SeedManager:
    """Stateful HMAC-SHA256 manager for Seed tokens and mesh packet payloads."""

    _PACKET_DOMAIN = b"zor-tee/mesh-payload/v1\x00"

    def __init__(self, secret_key: Optional[str] = None):
        self._secret_key = secret_key

    def _require_key(self, secret: Optional[str] = None) -> bytes:
        key = _get_secret(secret if secret is not None else self._secret_key)
        if not key:
            raise ValueError(
                "ZOR_HMAC_SECRET not set and no secret provided. "
                "Configure a strong HMAC secret before signing."
            )
        if len(key) < 8:
            raise ValueError("HMAC secret too short (< 8 bytes).")
        return key

    def build(
        self,
        node_id: str = "default",
        secret: Optional[str] = None,
        ttl_seconds: Optional[int] = 86400,
    ) -> Seed:
        eff_secret = secret if secret not in (None, "") else self._secret_key
        return build(node_id=node_id, secret=eff_secret, ttl_seconds=ttl_seconds)

    def verify(self, seed_obj: Seed, secret: Optional[str] = None) -> bool:
        eff_secret = secret if secret not in (None, "") else self._secret_key
        return verify(seed_obj, secret=eff_secret)

    def verify_dict(self, data: Dict, secret: Optional[str] = None) -> bool:
        eff_secret = secret if secret not in (None, "") else self._secret_key
        return verify_dict(data, secret=eff_secret)

    def sign_payload(self, payload: Dict, node_id: str,
                     secret: Optional[str] = None) -> Dict:
        """Sign an entire packet dictionary (including embedded _seed token)."""
        key = self._require_key(secret)
        tok = self.build(node_id=node_id, secret=secret)
        signed = {k: v for k, v in payload.items() if k not in ("_seed", "_payload_sig")}
        signed["_seed"] = tok.to_dict()
        canonical = json.dumps(
            signed, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
            allow_nan=False,  # v10.9.13 (seed-1) : NaN/±Inf interdits (RFC 8259)
        ).encode("utf-8")
        signed["_payload_sig"] = hmac.new(
            key, self._PACKET_DOMAIN + canonical, hashlib.sha256
        ).hexdigest()
        return signed

    def verify_payload(self, packet: Dict, secret: Optional[str] = None) -> bool:
        """Verify both the embedded _seed token and the full-packet HMAC signature."""
        if not isinstance(packet, dict):
            return False
        seed_tok = packet.get("_seed")
        sig = packet.get("_payload_sig")
        if not isinstance(seed_tok, dict) or not isinstance(sig, str) or not sig:
            return False
        if not sig.isascii():
            return False
        eff_secret = secret if secret not in (None, "") else self._secret_key
        if not self.verify_dict(seed_tok, secret=eff_secret):
            return False
        key = _get_secret(eff_secret)
        if not key:
            return False
        body = {k: v for k, v in packet.items() if k != "_payload_sig"}
        try:
            canonical = json.dumps(
                body, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                allow_nan=False,  # v10.9.13 (seed-1) : NaN/±Inf interdits
            ).encode("utf-8")
        except (TypeError, ValueError):
            # round-2 hardening (T-2b): a non-serializable body must fail
            # closed — verify_payload() is called from MeshDaemon.receive_mesh_packet
            # and must never crash on hostile types.
            return False
        expected = hmac.new(
            key, self._PACKET_DOMAIN + canonical, hashlib.sha256
        ).hexdigest()
        if not expected.isascii():
            return False
        return hmac.compare_digest(sig, expected)

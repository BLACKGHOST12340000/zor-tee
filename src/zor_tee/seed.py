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
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, Optional


@dataclass
class Seed:
    """A signed seed token."""
    payload: Dict = field(default_factory=dict)
    signature: str = ""
    algorithm: str = "HMAC-SHA256"

    def to_dict(self) -> Dict:
        return {**self.payload, "signature": self.signature, "algorithm": self.algorithm}

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True)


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


def _sign(payload: Dict, secret: bytes) -> str:
    """Compute HMAC-SHA256 signature of payload."""
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hmac.new(secret, canonical.encode("utf-8"), hashlib.sha256).hexdigest()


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
        "version": "10.0.0",
        "node_id": node_id,
        "created": datetime.now(timezone.utc).isoformat(),
        "purpose": "response_verification",
    }
    if ttl_seconds is not None:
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
    """
    if not isinstance(seed.signature, str) or not seed.signature:
        return False
    key = _get_secret(secret)
    if not key:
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
    expected = _sign(seed.payload, key)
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

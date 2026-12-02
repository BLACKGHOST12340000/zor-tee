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


def build(node_id: str = "default", secret: Optional[str] = None) -> Seed:
    """Build a new signed seed.

    Args:
        node_id: Identifier for the node creating this seed.
        secret: HMAC secret. If not provided, reads ZOR_HMAC_SECRET env var.
                  Raises ValueError if no secret is available.

    Returns:
        A Seed object with payload and signature.

    Raises:
        ValueError: If no HMAC secret is configured.
    """
    key = _get_secret(secret)
    if not key:
        raise ValueError(
            "ZOR_HMAC_SECRET not set and no secret provided. "
            "Configure a strong HMAC secret before building seeds."
        )
    payload = {
        "version": "10.0.0",
        "node_id": node_id,
        "created": datetime.now(timezone.utc).isoformat(),
        "purpose": "response_verification",
    }
    sig = _sign(payload, key)
    return Seed(payload=payload, signature=sig)


def verify(seed: Seed, secret: Optional[str] = None) -> bool:
    """Verify a seed's signature.

    Uses constant-time comparison to prevent timing attacks.

    Args:
        seed: The Seed to verify.
        secret: HMAC secret. If not provided, reads ZOR_HMAC_SECRET env var.

    Returns:
        True if the signature is valid, False otherwise.
        Returns False if no secret is configured.
    """
    if not seed.signature:
        return False
    key = _get_secret(secret)
    if not key:
        return False
    expected = _sign(seed.payload, key)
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
    if "signature" not in data:
        return False
    # Copy to avoid mutating the caller's dict
    data_copy = dict(data)
    sig = data_copy.pop("signature")
    algo = data_copy.pop("algorithm", "HMAC-SHA256")
    seed = Seed(payload=data_copy, signature=sig, algorithm=algo)
    return verify(seed, secret)
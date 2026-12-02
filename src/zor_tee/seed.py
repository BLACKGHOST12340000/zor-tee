"""Seed module: HMAC-signed seed generation and verification.

A seed is a signed token that can be verified for integrity.
No self-propagation. The caller decides what to do with the seed.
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


def _get_secret() -> bytes:
    """Get the HMAC secret from environment or default."""
    return os.environ.get("ZOR_HMAC_SECRET", "zor-tee-default-secret").encode("utf-8")


def _sign(payload: Dict) -> str:
    """Compute HMAC-SHA256 signature of payload."""
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hmac.new(_get_secret(), canonical.encode("utf-8"), hashlib.sha256).hexdigest()


def build(node_id: str = "default") -> Seed:
    """Build a new signed seed.

    Args:
        node_id: Identifier for the node creating this seed.

    Returns:
        A Seed object with payload and signature.
    """
    payload = {
        "version": "10.0.0",
        "node_id": node_id,
        "created": datetime.now(timezone.utc).isoformat(),
        "purpose": "response_verification",
    }
    sig = _sign(payload)
    return Seed(payload=payload, signature=sig)


def verify(seed: Seed) -> bool:
    """Verify a seed's signature.

    Uses constant-time comparison to prevent timing attacks.

    Args:
        seed: The Seed to verify.

    Returns:
        True if the signature is valid, False otherwise.
    """
    if not seed.signature:
        return False
    expected = _sign(seed.payload)
    return hmac.compare_digest(seed.signature, expected)


def verify_dict(data: Dict) -> bool:
    """Verify a seed from a dictionary (e.g. loaded from JSON).

    Args:
        data: Dictionary with payload fields and 'signature'.

    Returns:
        True if valid.
    """
    if "signature" not in data:
        return False
    sig = data.pop("signature")
    algo = data.pop("algorithm", "HMAC-SHA256")
    seed = Seed(payload=data, signature=sig, algorithm=algo)
    return verify(seed)
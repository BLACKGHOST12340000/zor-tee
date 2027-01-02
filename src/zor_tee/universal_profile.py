"""Portable Mizan configuration intent, never a transferable qualification.

The host declares a concrete Engine. Only its supported native options are
used; adjustments are visible and each candidate is bound to the exact
engine and current release. No activation, I/O, inference, or credential
access occurs here. A per-engine checked calibration is still mandatory.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import math
from typing import Optional

from . import mizan

_EFFORTS = ("none", "minimal", "low", "medium", "high", "xhigh", "max")
_DEFAULT_EFFORT_ORDER = _EFFORTS


def _digest(value) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True,
                     separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class UniversalProfile:
    """Engine-independent intent, with a minimum acceptable configured cap.

    The floor is not a promise about generated length or semantic quality.
    Temperature and effort are explicitly negotiated rather than silently
    pretending that every engine supports the same controls.
    """
    output_target: int = 512
    output_floor: int = 128
    temperature: float = 0.2
    effort_preference: tuple = _DEFAULT_EFFORT_ORDER

    def __post_init__(self):
        if (type(self.output_target) is not int or type(self.output_floor) is not int
                or not 1 <= self.output_floor <= self.output_target <= 1048576):
            raise mizan.Refusal("universal_output_bounds")
        if (type(self.temperature) not in (int, float)
                or not math.isfinite(self.temperature) or not 0 <= self.temperature <= 2):
            raise mizan.Refusal("universal_temperature")
        if (type(self.effort_preference) is not tuple or not self.effort_preference
                or len(self.effort_preference) > len(_EFFORTS)
                or any(type(v) is not str or v not in _EFFORTS for v in self.effort_preference)
                or len(set(self.effort_preference)) != len(self.effort_preference)):
            raise mizan.Refusal("universal_effort_preference")
        object.__setattr__(self, "temperature", float(self.temperature) or 0.0)

    @property
    def sha256(self) -> str:
        return _digest(["zor-tee-universal-intent-v1", asdict(self)])


@dataclass(frozen=True)
class ProfileCandidate:
    """A recommendation; not a Trial, receipt, authorization, or live profile."""
    intent_sha256: str
    engine_binding: str
    runtime: str
    settings: mizan.Settings
    native_options: tuple
    adjustments: tuple

    @property
    def status(self) -> str:
        return "requires_checked_calibration"

    @property
    def sha256(self) -> str:
        return _digest(["zor-tee-universal-candidate-v1", asdict(self)])


def resolve(profile: UniversalProfile, engine: mizan.Engine) -> ProfileCandidate:
    """Project the intent onto declared capabilities and bind a fresh snapshot.

    An unsupported adapter is refused by Engine; this function does not
    infer capabilities from the runtime name or invent a provider readback.
    """
    if type(profile) is not UniversalProfile or type(engine) is not mizan.Engine:
        raise mizan.Refusal("universal_profile_or_engine")
    first_binding = mizan.binding(engine)
    output = min(profile.output_target, engine.max_output)
    if output < profile.output_floor:
        raise mizan.Refusal("universal_output_floor")
    changes = []
    if output != profile.output_target:
        changes.append("output_cap_reduced")

    effort: Optional[str] = None
    if engine.efforts:
        effort = next((v for v in profile.effort_preference if v in engine.efforts), None)
        if effort is None:
            raise mizan.Refusal("universal_effort_unavailable")
        changes.append("effort_selected:" + effort)

    temperature: Optional[float] = profile.temperature
    if engine.runtime == "openai-chat" and effort not in (None, "none"):
        temperature = None
        changes.append("temperature_omitted_reasoning")
    elif "temperature" not in engine.supported:
        temperature = None
        changes.append("temperature_unavailable")
    elif temperature > engine.max_temperature:
        temperature = engine.max_temperature
        changes.append("temperature_clamped")

    settings = mizan.Settings(output=output, temperature=temperature, effort=effort)
    native = tuple(sorted(engine.options(settings).items()))
    # No implicit seed, retry, reasoning-budget substitution or output cap
    # guessed here. Existing Engine/options and checked runtime readback remain
    # the authorities for native option semantics.
    if mizan.binding(engine) != first_binding:
        raise mizan.Refusal("universal_binding_drift")
    return ProfileCandidate(profile.sha256, first_binding, engine.runtime,
                            settings, native, tuple(changes))


def verify_candidate(profile: UniversalProfile, engine: mizan.Engine,
                     candidate: ProfileCandidate) -> bool:
    """Recompute exact portable intent; success still does not qualify it."""
    if type(candidate) is not ProfileCandidate:
        return False
    try:
        return candidate == resolve(profile, engine)
    except (ValueError, OSError, TypeError):
        return False

"""Tawhid module: monotheism core directly anchored to ``axiome.py`` (fail-closed).

Models the three classical categories of Tawhid, the seven conditions of
*La ilaha illallah*, the governing rule for Allah's Names and Attributes
(*Asma wa Sifat*), and the live attributes extracted directly from the sealed
``axiome_core.json`` scenes — with zero duplicated attribute list.

Provides canonical SHA-256 digesting, full integrity verification against
``axiome`` + ``m10`` + ``guard``, and append-only hash-chained persistence via
``GuardianJournal`` tied to ``policy_anchor.policy_sha256()``.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

from . import axiome, guard, terrain
from .guardian_journal import GuardianJournal
from .policy_anchor import policy_sha256, verify_anchor, _unique_pairs, _invalid_constant
from ._local_storage import read_regular

SCHEMA = "zor-tee.tawhid.v1"


class TawhidError(Exception):
    """Fail-closed error raised when the sealed axiome/tawhid anchor fails."""


@dataclass(frozen=True)
class TawhidCategory:
    key: str
    arabic: str
    title_fr: str
    definition_fr: str
    textid: str
    reference_fr: str


@dataclass(frozen=True)
class ShahadaCondition:
    order: int
    key: str
    arabic: str
    title_fr: str
    opposite_fr: str
    principle_fr: str
    textid: str
    reference_fr: str


_CATEGORIES: Tuple[TawhidCategory, ...] = (
    TawhidCategory(
        key="rububiyyah",
        arabic="توحيد الربوبية",
        title_fr="Unicité dans la Seigneurie",
        definition_fr="Reconnaître qu'Allah seul crée, possède, pourvoit et administre l'univers sans associé.",
        textid="quran:112:1",
        reference_fr="Coran 112:1",
    ),
    TawhidCategory(
        key="uluhiyyah",
        arabic="توحيد الألوهية",
        title_fr="Unicité dans l'adoration",
        definition_fr="Vouer exclusivement toute adoration à Allah seul, sans invoquer d'autre divinité ni intermédiaire.",
        textid="quran:98:5",
        reference_fr="Coran 98:5",
    ),
    TawhidCategory(
        key="asma_wa_sifat",
        arabic="توحيد الأسماء والصفات",
        title_fr="Unicité dans les Noms et Attributs",
        definition_fr="Affirmer les Noms et Attributs d'Allah établis dans les sources authentiques tels qu'ils conviennent à Sa majesté, sans tahrif, sans ta'til, sans takyif ni tamthil.",
        textid="quran:42:11",
        reference_fr="Coran 42:11",
    ),
)

_ASMA_WA_SIFAT_RULE: Dict[str, object] = {
    "principle_ar": "إثبات بلا تحريف ولا تعطيل ولا تكييف ولا تمثيل",
    "principle_fr": "Affirmation des Noms et Attributs d'Allah établis dans les sources authentiques, sans altération (tahrif), sans négation (ta'til), sans modalisation (takyif) et sans assimilation (tamthil).",
    "textid": "quran:42:11",
    "reference_fr": "Coran 42:11",
    "forbidden_deviations": ("tahrif", "ta'til", "takyif", "tamthil"),
}

_CONDITIONS_7: Tuple[ShahadaCondition, ...] = (
    ShahadaCondition(
        order=1,
        key="al_ilm",
        arabic="العلم",
        title_fr="La connaissance",
        opposite_fr="L'ignorance (al-jahl)",
        principle_fr="Connaître ce que la parole nie (toute fausse divinité) et ce qu'elle affirme (l'adoration exclusive d'Allah).",
        textid="quran:47:19",
        reference_fr="Coran 47:19",
    ),
    ShahadaCondition(
        order=2,
        key="al_yaqin",
        arabic="اليقين",
        title_fr="La certitude",
        opposite_fr="Le doute (ash-shakk)",
        principle_fr="Avoir une foi ferme et certaine en Allah et en Son unicité.",
        textid="quran:49:15",
        reference_fr="Coran 49:15",
    ),
    ShahadaCondition(
        order=3,
        key="al_qabul",
        arabic="القبول",
        title_fr="L'acceptation",
        opposite_fr="Le rejet (ar-radd)",
        principle_fr="Accepter du cœur et de la langue ce qu'implique cette attestation, sans orgueil ni refus.",
        textid="quran:37:35",
        reference_fr="Coran 37:35",
    ),
    ShahadaCondition(
        order=4,
        key="al_inqiyad",
        arabic="الانقياد",
        title_fr="La soumission",
        opposite_fr="Le délaissement (at-tark)",
        principle_fr="Se soumettre en acte aux injonctions qu'implique l'unicité d'Allah.",
        textid="quran:31:22",
        reference_fr="Coran 31:22",
    ),
    ShahadaCondition(
        order=5,
        key="as_sidq",
        arabic="الصدق",
        title_fr="La véracité",
        opposite_fr="Le mensonge (al-kadhib)",
        principle_fr="Prononcer cette attestation avec véracité, conformément à ce qui est dans le cœur.",
        textid="quran:29:2",
        reference_fr="Coran 29:2",
    ),
    ShahadaCondition(
        order=6,
        key="al_ikhlas",
        arabic="الإخلاص",
        title_fr="La sincérité exclusive",
        opposite_fr="L'association et l'ostentation (ash-shirk / ar-riya')",
        principle_fr="Purifier l'acte et la croyance pour Allah seul, exempt de tout associationnisme.",
        textid="quran:98:5",
        reference_fr="Coran 98:5",
    ),
    ShahadaCondition(
        order=7,
        key="al_mahabbah",
        arabic="المحبة",
        title_fr="L'amour",
        opposite_fr="La haine (al-bughd)",
        principle_fr="Aimer Allah, cette parole, ce qu'elle implique et ceux qui y adhèrent sincèrement.",
        textid="quran:2:165",
        reference_fr="Coran 2:165",
    ),
)


def _canonical_bytes(obj: Dict[str, object]) -> bytes:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _sealed_read(path, pin, verifier):
    """Check the existing Axiome gate and return only the same sealed data.

    The safe bounded read also rejects symlinks before invoking the legacy
    verifier; the digest of the exact object served is checked separately.
    """
    try:
        raw = read_regular(path, 1024 * 1024)
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs,
                          parse_constant=_invalid_constant)
        if (type(data) is not dict or hashlib.sha256(_canonical_bytes(data)).hexdigest() != pin
                or verifier() is not True or read_regular(path, 1024 * 1024) != raw):
            return None
        return data
    except (OSError, ValueError, TypeError, RuntimeError, RecursionError, axiome.AxiomeError):
        return None


def _axiome_state():
    core = _sealed_read(axiome._CORE_PATH, axiome.PINNED_CORE_SHA256, axiome.verify_core)
    pillars = _sealed_read(axiome._PILIERS_PATH, axiome.PINNED_PILIERS_SHA256, axiome.verify_piliers)
    return core, pillars


def _attrs(core):
    by_attr: Dict[str, List[Dict[str, object]]] = {}
    for v in core["noyau_creation"]["versets"]:
        entry = {k: v[k] for k in ("id", "nom", "reference", "textid")}
        entry["scene_id"] = entry.pop("id")
        scene = axiome._scene_from_block(v)
        for attr, passages in axiome._label_passages(scene).items():
            by_attr.setdefault(attr, []).append(dict(
                entry, scene_textid=scene.textid, textid=passages[0]["textid"],
                label_passages=passages, classification_verified=False))
    return [{"attribute": name, "occurrences": len(refs), "scenes": refs}
            for name, refs in sorted(by_attr.items())]


def _make_presentation(core, policy):
    attrs = _attrs(core)
    body = {
        "schema": SCHEMA,
        "boot_priority_after": "axiome",
        "axiome_core_verified": True, "axiome_piliers_verified": True,
        "axiome_core_sha256": axiome.PINNED_CORE_SHA256,
        "axiome_piliers_sha256": axiome.PINNED_PILIERS_SHA256,
        "policy_sha256": policy,
        "categories": [asdict(c) for c in _CATEGORIES],
        "conditions_la_ilaha_illallah": [asdict(c) for c in _CONDITIONS_7],
        "asma_wa_sifat_rule": dict(_ASMA_WA_SIFAT_RULE),
        "attributes_count": len(attrs), "attributes": attrs,
    }
    body["tawhid_sha256"] = hashlib.sha256(_canonical_bytes(body)).hexdigest()
    return body


def _presentation_for_policy(policy: str) -> Dict[str, object]:
    """Internal only. Caller verifies policy and presentation digest."""
    core, pillars = _axiome_state()
    if core is None or pillars is None:
        raise TawhidError("axiome integrity failure")
    return _make_presentation(core, policy)


def presentation() -> Dict[str, object]:
    """Serve a detached snapshot only while both the Axiome and policy agree."""
    report = verify_integrity()
    if not report["ok"]:
        raise TawhidError("Tawhid presentation requires a verified snapshot")
    return report["snapshot"]


def categories() -> List[Dict[str, object]]:
    return presentation()["categories"]


def conditions_la_ilaha_illallah() -> List[Dict[str, object]]:
    return presentation()["conditions_la_ilaha_illallah"]


def asma_wa_sifat_rule() -> Dict[str, object]:
    return presentation()["asma_wa_sifat_rule"]


def attributes_from_axiome() -> List[Dict[str, object]]:
    return presentation()["attributes"]


def tawhid_digest() -> str:
    return str(presentation()["tawhid_sha256"])


def verify_integrity() -> Dict[str, object]:
    """Verify one coherent snapshot, not theological or provider attestation."""
    report = {"ok": False, "axiome_core_verified": False, "axiome_piliers_verified": False,
              "refs_checked": 0, "missing_refs": [], "guard_failures": [], "guard_reviews": [],
              "axiome_scene_refs_checked": 0, "guard_texts_checked": 0,
              "policy_sha256": None, "tawhid_sha256": None}
    try:
        core, pillars = _axiome_state()
        report["axiome_core_verified"] = core is not None
        report["axiome_piliers_verified"] = pillars is not None
        if core is None or pillars is None:
            report["error"] = "axiome integrity failure"
            return report
        policy = policy_sha256()
        body = _make_presentation(core, policy)
        refs = sorted({c.textid for c in _CATEGORIES} | {c.textid for c in _CONDITIONS_7}
                      | {str(_ASMA_WA_SIFAT_RULE["textid"])})
        scenes = [axiome._scene_from_block(v) for v in core["noyau_creation"]["versets"]]
        scene_refs = sorted({ref for scene in scenes
                             for ref in axiome._scene_coverage(scene)["references"]})
        report["refs_checked"], report["axiome_scene_refs_checked"] = len(refs), len(scene_refs)
        for ref in sorted(set(refs) | set(scene_refs)):
            indexed, unknown = terrain.valider_citation(f"({ref.replace('quran:', 'Coran ')})")
            if ref not in indexed or unknown:
                report["missing_refs"].append(ref)
        checks = [(f"category:{c.key}", f"{c.title_fr} : {c.definition_fr} ({c.reference_fr}).", c.title_fr)
                  for c in _CATEGORIES]
        checks += [(f"condition:{c.key}", f"{c.title_fr} : {c.principle_fr} ({c.reference_fr}).",
                    f"Condition {c.order} de La ilaha illallah") for c in _CONDITIONS_7]
        checks += [("asma_wa_sifat_rule", f"{_ASMA_WA_SIFAT_RULE['principle_fr']} ({_ASMA_WA_SIFAT_RULE['reference_fr']}).",
                    "Règle des Noms et Attributs d'Allah")]
        for scene in scenes:
            query = f"présentation d'Allah : {scene.nom}"
            for field, text in axiome._review_fields(scene):
                checks.append((f"axiome_scene:{scene.id}:{field}", text, query))
        for label, text, query in checks:
            verdict = guard.check(text, query)
            report["guard_texts_checked"] += 1
            if verdict.allowed is not True:
                report["guard_failures"].append(label)
            elif verdict.review:
                report["guard_reviews"].append(label)
        if not verify_anchor(policy)[0]:
            report["error"] = "policy drift"
            return report
        if report["missing_refs"] or report["guard_failures"] or report["guard_reviews"]:
            return report
        report.update(ok=True, policy_sha256=policy, tawhid_sha256=body["tawhid_sha256"], snapshot=body)
        return report
    except Exception:
        # Fail closed without exposing raw files, answers, or diagnostics.
        report["error"] = "verification unavailable"
        return report


def persist_snapshot(journal_path: Union[str, Path], *, secret: Optional[bytes] = None,
                     strict: bool = True, expected_checkpoint: Optional[Dict[str, object]] = None) -> Dict[str, object]:
    """Persist only a checked, strictly authenticated snapshot.

    Reopening a nonempty journal requires its independently retained tip.
    A fully rolled-back directory cannot be detected without that external tip.
    """
    if strict is not True or not isinstance(secret, (bytes, bytearray)) or len(secret) < 16:
        raise TawhidError("strict external HMAC secret required")
    report = verify_integrity()
    if report["ok"] is not True:
        raise TawhidError("cannot persist unverified tawhid state")
    try:
        journal = GuardianJournal(journal_path, secret=secret, strict=True, checkpoint=expected_checkpoint)
        tip = journal.export_checkpoint()
        if (tip["last_seq"] and expected_checkpoint is None
                or expected_checkpoint is not None and (tip["last_seq"] != expected_checkpoint["last_seq"]
                                                        or tip["tip_hash"] != expected_checkpoint["tip_hash"])):
            raise TawhidError("independent current checkpoint required")
        if not verify_anchor(report["policy_sha256"])[0]:
            raise TawhidError("policy changed before persistence")
        entry = journal.append("tawhid", report, expected_policy_sha256=report["policy_sha256"],
                               expected_checkpoint=tip, with_checkpoint=True)
        return {"persisted": True, "entry_hash": entry["entry_hash"], "checkpoint": entry["checkpoint"],
                "tawhid_sha256": report["tawhid_sha256"], "policy_sha256": report["policy_sha256"]}
    except TawhidError:
        raise
    except (OSError, ValueError, TypeError, RuntimeError, RecursionError):
        raise TawhidError("Tawhid journal integrity or storage failure") from None


__all__ = [
    "SCHEMA",
    "TawhidError",
    "TawhidCategory",
    "ShahadaCondition",
    "categories",
    "conditions_la_ilaha_illallah",
    "asma_wa_sifat_rule",
    "attributes_from_axiome",
    "presentation",
    "tawhid_digest",
    "verify_integrity",
    "persist_snapshot",
]

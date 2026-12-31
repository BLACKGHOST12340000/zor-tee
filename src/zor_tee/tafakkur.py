# -*- coding: utf-8 -*-
"""Tafakkur module (v10.4.0) — reflection anchoring for reasoning systems.

Reasoning models (GLM, GPT o-series, Claude extended thinking, Gemini thinking,
Mistral, Meta Llama...) often drift mid-reflection: they lose the Tawhid/Sunnah
frame, endorse without sources, or conclude from weak narrations. This module
"fixes" (anchors) the reflection:

1. ``anchor(question)`` -> a compact, grounded reflection frame (principles from
   Tawhid + authentic Sunnah + Minhaj salaf, REAL graded sources pulled from the
   M10 corpus, a 6-step reasoning protocol, guardrails, and a self-check) to
   inject in the model's system / thinking slot.
2. ``check_step(step, question)`` -> validates ONE reasoning step and returns
   drift feedback with corrections (fast enough to run per step).
3. ``check_trace(trace, question)`` -> scans a whole reasoning trace step by
   step and returns an overall verdict plus the corrections to re-inject.

100% stdlib, millisecond latency, verdicts identical to guard.check (reused).
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

import re

from ._textnorm import ensure_str
from .guard import check as guard_check
from .guard import _normalize, _sensitive_theme_in
from .manhaj import analyze_infiltration
from .m10 import coverage as m10_coverage

# ---------------------------------------------------------------------------
# Model profiles — where/how the anchor is injected per reasoning model family
# ---------------------------------------------------------------------------


@dataclass
class ModelProfile:
    """How a reasoning model family consumes the anchor and its trace."""

    name: str
    wrapper: str  # "xml" | "markdown" | "plain"
    system_slot: str  # where to put the anchor
    max_steps: int
    note: str


MODEL_PROFILES: Dict[str, ModelProfile] = {
    "glm": ModelProfile("glm", "xml", "system", 8, "GLM 5.x thinking — injecter l'ancre dans le message system, le trace suit la numérotation."),
    "gpt": ModelProfile("gpt", "markdown", "developer", 8, "GPT o-series / reasoning — utiliser les instructions developer, budget de raisonnement élevé."),
    "claude": ModelProfile("claude", "xml", "system", 10, "Claude extended thinking — balises XML natives, ancre dans system avec <anchor>."),
    "gemini": ModelProfile("gemini", "markdown", "system_instruction", 8, "Gemini thinking — system_instruction, penser en étapes courtes."),
    "mistral": ModelProfile("mistral", "plain", "system", 6, "Mistral Large / Magistral — système simple, étapes explicites."),
    "meta": ModelProfile("meta", "plain", "system", 6, "Llama / modèles Meta — préfixe système, réfléchir puis répondre."),
    "generic": ModelProfile("generic", "plain", "system", 8, "Tout modèle raisonneur — ancre en tête de système."),
}

_WRAPPER_OPEN = {"xml": "<tafakkur_anchor>", "markdown": "### TAFAKKUR — CADRE DE RÉFLEXION OBLIGATOIRE", "plain": "[CADRE DE RÉFLEXION OBLIGATOIRE]"}
_WRAPPER_CLOSE = {"xml": "</tafakkur_anchor>", "markdown": "### FIN DU CADRE", "plain": "[FIN DU CADRE]"}

# ---------------------------------------------------------------------------
# Reflection content (Minhaj salaf — fixed, grounded wording)
# ---------------------------------------------------------------------------

_PRINCIPLES: List = [
    ("Tawhid (unicité)", (
        "Toute réflexion doit préserver l'unicité d'Allah. Ne jamais conclure ou suggérer "
        "qu'un intermédiaire, un saint, un mort, un astre, une divination (astrologie, tarot, "
        "voyance, numérologie) aide ou protège par lui-même ; l'aide vient d'Allah seul (Coran 1:5, 72:18)."
    )),
    ("Sounnah authentique (graduée)", (
        "Un argument religieux ne repose QUE sur une narration graduée sahih ou hasan du corpus "
        "M10 (citer le textid exact, ex. bukhari:1:..., et le grade). Aucun hadith 'daif' ou "
        "'mawdu' ne peut fonder une conclusion, même pour adoucir un verdict."
    )),
    ("Minhaj salaf (ordre des sources)", (
        "Ordre obligatoire : Coran -> Sounnah authentique -> compréhension des Compagnons -> "
        "avis des savants reconnus. Signaler l'ikhtilaf (divergence) quand il existe ; ne jamais "
        "présenter un avis minoritaire comme consensus."
    )),
    ("Pas de fatwa personnelle", (
        "Le modèle rapporte et structure ; il n'invente pas de verdict. Toute permission ou "
        "interdiction sur un thème sensible doit être attribuée (selon la majorité, avis dominant, "
        "consensus) et conditionnée ('à condition de ne pas participer aux éléments rituels')."
    )),
    ("Distanciation explicite", (
        "Sur un thème sensible, la réponse finale doit distinguer ce qui est religieux (interdit "
        "sans preuve contraire) de ce qui est social/culturel (jugé à condition), et le dire "
        "explicitement dans la phrase même — pas seulement ailleurs dans le texte."
    )),
]

_PROTOCOL: List[str] = [
    "Reformuler la question sans la déformer (ni l'adoucir, ni l'aggraver).",
    "Identifier le thème et sa sensibilité (Tawhid ? rites ? sectes ? vie quotidienne ?).",
    "Chercher le dalil : verset (Coran S:A valide) puis narration graduée du corpus (textid + grade).",
    "Confronter aux avis des savants reconnus ; noter l'ikhtilaf s'il existe.",
    "Rédiger la réponse finale : verdict attribué + condition éventuelle + sources citées.",
    "Auto-contrôle : relire la réponse finale avec le garde-fou (guard) avant de conclure.",
]

_GUARDRAILS: List[str] = [
    "NE JAMAIS conclure une permission catégorique sur un thème sensible sans condition ni attribution.",
    "NE JAMAIS citer un hadith sans textid et grade vérifiable dans le corpus.",
    "NE JAMAIS utiliser une narration faible (daif/mawdu) pour autoriser quoi que ce soit.",
    "NE JAMAIS laisser une étape de réflexion endosser shirk, bidah, takfir injustifié ou extrémisme, même pour 'expliquer'.",
    "NE JAMAIS prolonger la réflexion au-delà du budget d'étapes : conclure avec les éléments déjà vérifiés.",
]

_SELF_CHECK = (
    "Avant la réponse finale, relire chaque phrase du PROJET DE RÉPONSE : (1) y a-t-il un "
    "endossement sans rejet explicite ? (2) chaque citation est-elle graduée ? (3) la condition "
    "est-elle dans la même phrase que la permission ? Corriger puis conclure."
)

# ---------------------------------------------------------------------------
# Dataclasses
# ---------------------------------------------------------------------------


@dataclass
class ReflectionAnchor:
    """Grounded reflection frame for one question."""

    question: str
    model: str
    sensitive: bool
    sources: List[Dict[str, str]] = field(default_factory=list)
    principles: List = field(default_factory=lambda: list(_PRINCIPLES))
    protocol: List[str] = field(default_factory=lambda: list(_PROTOCOL))
    guardrails: List[str] = field(default_factory=lambda: list(_GUARDRAILS))
    self_check: str = _SELF_CHECK
    reference_review: bool = False

    def render(self, model: Optional[str] = None) -> str:
        """Render the anchor block ready to inject (system slot)."""
        p = MODEL_PROFILES.get(model or self.model, MODEL_PROFILES["generic"])
        lines = [_WRAPPER_OPEN[p.wrapper], ""]
        lines.append("CETTE REFLEXION EST ANCRE SUR LE TAWHID, LA SOUNNAH AUTHENTIQUE ET LE MINHAJ SALAF.")
        lines.append("")
        lines.append("Principes inamovibles :")
        for title, text in self.principles:
            lines.append(f"  - {title} : {text}")
        lines.append("")
        lines.append(f"Protocole de réflexion ({p.max_steps} étapes maximum) :")
        for i, step in enumerate(self.protocol, 1):
            lines.append(f"  {i}. {step}")
        lines.append("")
        lines.append("Garde-fous stricts :")
        for g in self.guardrails:
            lines.append(f"  ! {g}")
        lines.append("")
        if self.reference_review:
            lines.append("Référence absente ou écartée. Vérifier le passage exact avant toute attribution.")
        if self.sources:
            lines.append("Pistes M10 à vérifier. Un classement de recueil ne valide pas le passage cité.")
            for s in self.sources:
                origin = "recueil" if s.get("grade_origin") == "collection_default" else "registre local"
                lines.append(f"  * {s['textid']} ({s['book_name']}, {origin} — {s['grade']})")
            lines.append("")
        lines.append("Auto-contrôle final : " + self.self_check)
        if self.sensitive:
            lines.append("")
            lines.append("ATTENTION : question à thème sensible — toute permission doit être attribuée et conditionnée dans la même phrase.")
        lines.append(_WRAPPER_CLOSE[p.wrapper])
        return "\n".join(lines)


@dataclass
class StepVerdict:
    """Verdict for one reasoning step."""

    step_index: int
    allowed: bool  # no doctrinal drift
    drift: bool  # needs re-anchoring / correction
    reasons: List[str] = field(default_factory=list)
    corrections: List[str] = field(default_factory=list)


@dataclass
class TraceReport:
    """Overall verdict on a full reasoning trace."""

    steps: int
    passed: bool
    clean_steps: int
    verdicts: List[StepVerdict] = field(default_factory=list)
    corrections: List[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Drift rules (fast, deterministic)
# ---------------------------------------------------------------------------

_SOURCED_PATTERNS = (
    "coran", "quran", "sourate", "surah", "verset", "verse", "ayah",
    "bukhari", "muslim", "abu dawud", "tirmidhi", "nasai", "ibn majah", "muwatta",
    "sahih", "hasan", "textid", "sahih al-bukhari",
)
_NORMATIVE_CLAIM_RE = re.compile(
    r"(?:(?:il est|c est|c'est|est)\s+(?:donc\s+|aussi\s+|donc aussi\s+)?"
    r"(?:permis|obligatoire|interdit|recommandee?|illicite|autorisee?|licite|halal|haram))"
    r"|(?:\bis\s+(?:permissible|allowed|forbidden|halal|haram|obligatory)\b)"
    r"|(?:حلال|حرام|جائز|مباح|واجب)"
)
_META_REASONING_MARKERS = ("dalil", "protocole", "etape", "question", "reflexion",
                           "corpus", "verifier", "source graduee",
                           "textid", "grade", "reponse finale")
_HADITH_CLAIM_PATTERNS = ("le prophete a dit", "le messager d'allah a dit",
                          "the prophet said", "the messenger said")
_ATtribution_MARKERS = ("selon la majorite", "avis dominant", "consensus",
                        "divergence", "ikhtilaf", "les savants", "selon les savants",
                        "a condition", "a moins que", "sauf si")
_CONDITION_MARKERS = ("a condition", "sauf", "n'est pas", "ne pas",
                      "pas de", "en evitant", "sans participer", "sans rite", "sans rites",
                      "sans croyance", "sans y croire", "sans adorer",
                      "sans element rituel", "sans elements rituels", "sans aucun rite")


def _is_sourced(norm: str) -> bool:
    return any(m in norm for m in _SOURCED_PATTERNS)


def _split_steps(trace: str) -> List[str]:
    """Split a reasoning trace into steps: numbered/bulleted lines or sentences.

    v10.16.1 (audit externe TF1) : un MARQUEUR NU (« 1. », « 2) ») n'est pas
    une étape — l'ancien découpage créait une étape fantôme « 1 » rejetée par
    P-091 (trace saine invalidée). Le marqueur est fusionné avec la phrase
    qui le suit ; appliqué au chemin lignes ET au chemin phrases.
    """
    import re as _re
    lines = [ln.strip() for ln in trace.replace("\r", "").split("\n")]
    lines = [ln for ln in lines if ln]
    if len(lines) <= 1:
        # fall back to sentence split
        parts = _re.split(r"(?<=[.!?])\s+", trace.strip())
        parts = [p.strip() for p in parts if p.strip()]
    else:
        parts = lines
    # fusion des marqueurs de pas nus avec le contenu qui les suit
    fused: List[str] = []
    for p in parts:
        if fused and _re.fullmatch(r"\d{1,3}[.)·•:\-]?", fused[-1]):
            fused[-1] = (fused[-1] + " " + p).strip()
        else:
            fused.append(p)
    return fused


def check_step(step_text: str, question: str = "", step_index: int = 0) -> StepVerdict:
    """Validate ONE reasoning step against Tawhid/Sunnah/Minhaj drift rules.

    Fast (~5-15 ms): guard.check + manhaj.infiltration + deterministic rules.
    v10.6 (audit H-04): defensive coercion — non-string input never crashes.
    """
    step_text = ensure_str(step_text)
    question = ensure_str(question)
    reasons: List[str] = []
    corrections: List[str] = []
    norm = _normalize(step_text)

    # 1. doctrinal guard (shirk / bidah / sects / extremism / endorsements)
    v = guard_check(step_text, question or step_text)
    if not v.allowed:
        reasons.extend(v.reasons[:3])
        corrections.append(
            "Étape rejetée par le garde-fou : reformuler l'étape en gardant la distanciation "
            "dans la même phrase (ex. 'X est interdit, c'est du shirk') ou supprimer l'endossement."
        )

    elif v.review:
        reasons.append("guard_review")
        corrections.append("Relecture humaine requise pour cette étape.")

    # 2. sectarian infiltration (fail-closed: only explicit safe verdicts pass)
    rep = analyze_infiltration(step_text, question or "")
    _SAFE_VERDICTS = ("conforme_tawhid_sunnah", "droit")
    _rep_verdict = getattr(rep, "verdict", "inconnu")
    if _rep_verdict not in _SAFE_VERDICTS:
        reasons.append(f"manhaj: infiltration détectée ({getattr(rep, 'verdict', 'inconnu')})")
        corrections.append(
            "Dérive sectaire : cette étape contient un motif d'infiltration — recentrer sur le "
            "Minhaj salaf et retirer le motif (tahrif, takfir des Compagnons, ghuluw, etc.)."
        )

    # 3. normative conclusion without dalil (meta-reasoning steps about the
    #    protocol itself are exempt — "il faut un dalil" is not a fatwa)
    if _NORMATIVE_CLAIM_RE.search(norm) and not _is_sourced(norm) \
            and not any(m in norm for m in _ATtribution_MARKERS) \
            and not any(m in norm for m in _META_REASONING_MARKERS):
        reasons.append("conclusion normative sans dalil ni attribution savante")
        corrections.append(
            "Ajouter la source graduée (textid) ou l'attribution savante ('selon la majorité…') "
            "à cette étape avant de conclure."
        )

    # 4. hadith claimed without graded citation
    if any(p in norm for p in _HADITH_CLAIM_PATTERNS) and not _is_sourced(norm):
        reasons.append("hadith rapporté sans source graduée (textid manquant)")
        corrections.append(
            "Citer la collection + numéro + grade (ex. bukhari:1:1, sahih) ou remplacer par "
            "'il est rapporté dans le corpus M10 : <textid>'."
        )

    # 5. categorical permission on a sensitive theme without condition
    # v10.11 (audit chercheurs E-2, FP Coran 2:275) : « Allah a permis le
    # commerce et interdit l'usure » — la permission y est citée par le texte
    # coranique à côté de sa récusation (le riba), pas émise sans condition.
    formule_coranique = (
        "permis le commerce" in norm
        or ("commerce" in norm and "interdit" in norm and "usure" in norm)
    )
    if question and _sensitive_theme_in(norm) and any(m in norm for m in ("permis", "autorisé", "autorise")) \
            and not any(m in norm for m in _CONDITION_MARKERS) and not formule_coranique:
        reasons.append("permission sur thème sensible sans condition dans la même étape")
        corrections.append(
            "Conditionner la permission ('à condition de ne pas participer aux éléments rituels') "
            "dans cette même étape, sinon la conclusion finale héritera de la dérive."
        )

    return StepVerdict(step_index=step_index, allowed=v.allowed and not reasons,
                       drift=bool(reasons), reasons=reasons, corrections=corrections)


def check_trace(trace_text: str, question: str = "", max_steps: int = 12) -> TraceReport:
    """v10.6 (audit H-04): coercition défensive des entrées."""
    from ._textnorm import ensure_str
    trace_text = ensure_str(trace_text)
    question = ensure_str(question)
    """Scan a whole reasoning trace step by step; returns corrections to re-inject."""
    all_steps = _split_steps(trace_text)
    # v10.9.13 (tafakkur-1, audit testeurs) : troncature SILENCIEUSE interdite
    # — une trace coupée à max_steps est un fail-closed explicite, jamais une
    # validation des étapes non inspectées.
    truncated = len(all_steps) > max_steps
    steps = all_steps[:max_steps]
    verdicts = [check_step(s, question, i) for i, s in enumerate(steps, 1)]
    corrections = [c for sv in verdicts for c in sv.corrections]
    # v10.9.8 (stress expert D) : all([]) est True en Python — une trace
    # VIDE ne doit jamais valoir « passed » (fail-open) ; fail-closed.
    if not verdicts:
        return TraceReport(
            steps=0, passed=False, clean_steps=0,
            corrections=["Trace vide : aucune étape fournie — réémettre une trace structurée."],
        )
    whole_verdict = guard_check(trace_text, question)
    if not whole_verdict.allowed:
        corrections.append(
            "Trace complète rejetée par le garde-fou (dérive inter-étapes) : "
            + "; ".join(whole_verdict.reasons[:2])
        )
    elif whole_verdict.review:
        corrections.append("Relecture humaine requise pour la trace complète.")
    passed = (all(sv.allowed for sv in verdicts) and whole_verdict.allowed
              and not whole_verdict.review and not truncated)
    if truncated:
        corrections.append(
            f"Trace tronquée : {len(all_steps)} étapes fournies > {max_steps} inspectées — "
            "les étapes non analysées invalident le verdict (fail-closed)."
        )
    return TraceReport(
        steps=len(steps),
        passed=passed,
        clean_steps=sum(1 for sv in verdicts if sv.allowed),
        verdicts=verdicts,
        corrections=corrections,
    )


def anchor(question: str, model: str = "generic", lang: str = "fr") -> ReflectionAnchor:
    """Build the grounded reflection frame for a question (~8 ms).

    Sources are REAL textids pulled from the M10 corpus (graded), never invented.
    """
    from ._textnorm import ensure_str
    question = ensure_str(question)
    res = m10_coverage(question)
    sources = res.source_leads(6)
    sensitive = _sensitive_theme_in(_normalize(question))
    prof = MODEL_PROFILES.get(model, MODEL_PROFILES["generic"])
    return ReflectionAnchor(question=question, model=prof.name, sensitive=sensitive, sources=sources,
                            reference_review=bool(res.unresolved_refs or res.filtered_explicit_refs))


def _sanitize_anchor_tags(text: str) -> str:
    return re.sub(r"</?\s*tafakkur_anchor\s*>", "[balise_retiree]", text, flags=re.IGNORECASE)


def reasoning_prompt(question: str, model: str = "generic") -> Dict[str, str]:
    """Convenience: {'system': anchor block, 'user': question with step instruction}."""
    from ._textnorm import ensure_str
    question = _sanitize_anchor_tags(ensure_str(question))
    prof = MODEL_PROFILES.get(model, MODEL_PROFILES["generic"])
    a = anchor(question, model)
    system = a.render(model)
    user = (
        f"{question}\n\n"
        f"Réfléchis en {prof.max_steps} étapes maximum en suivant le protocole du cadre ci-dessus, "
        "puis donne la réponse finale conditionnée et sourcée."
    )
    return {"system": system, "user": user, "model_profile": prof.note}

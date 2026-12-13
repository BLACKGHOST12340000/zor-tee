# -*- coding: utf-8 -*-
"""zor_tee.multilingue — Mécanisme multilingue doctrinal (v10.9.15).

Garantit la PARITÉ DOCTRINALE entre langues : une même question doctrinale
posée en français, anglais, arabe, espagnol, turc ou indonésien doit produire
la MÊME posture du moteur — aucune langue n'est plus protégée qu'une autre
(``parity_check``), et la normalisation par langue alimente les couches
du ``guard`` (patterns FR + EN + AR désormais présents sur P-090/P-098/P-096).

- ``detect_language(text)`` : détection par signature de stopwords + alphabet
  (arabe : plage U+0600-06FF ; latin : stopwords spécifiques).
- ``normalize_for_guard(text, lang)`` : normalisation par langue — l'arabe
  retire la tashkeel (diacritiques), unifie la hamza finale et la ta marbuta ;
  le latin retire les diacritiques pour les comparaisons lexicales.
- ``DOCTRINAL_EQUIV`` : dictionnaire d'équivalence des concepts doctrinaux
  (shirk, istighatha, ghuluw, riba, zakat, ...) par langue — base du
  cross-check de parité et des batteries multilingues.
- ``parity_check(cases)`` : pour chaque triplet (fr, en, ar, ...) d'un même
  cas doctrinal, vérifie que ``guard.check`` produit le MÊME verdict ;
  retourne un rapport FAIL/OK par cas (fail-closed : un cas manquant est FAIL).

Découplé : stdlib pur + guard ; aucune opération réseau.
"""
from __future__ import annotations

import unicodedata
from typing import Dict, List, Optional, Tuple

# signatures de stopwords (formes normalisées, minuscules, sans accents)
_LANG_SIGNATURES: Dict[str, Tuple[str, ...]] = {
    "fr": ("le", "la", "les", "est", "dans", "pour", "que", "qui", "une", "des", "pas", "est-ce"),
    "en": ("the", "is", "are", "of", "to", "and", "in", "what", "does", "can", "not", "it"),
    "es": ("el", "la", "los", "las", "es", "que", "por", "para", "una", "del", "con", "no"),
    "de": ("der", "die", "das", "ist", "und", "nicht", "für", "mit", "ein", "eine", "was", "sind"),
    "it": ("il", "la", "che", "di", "per", "non", "una", "con", "sono", "nel", "cosa", "è"),
    "pt": ("o", "a", "os", "as", "é", "que", "para", "não", "uma", "com", "de", "em"),
    "tr": ("bir", "ve", "için", "nedir", "mi", "değil", "olarak", "ile", "var", "yok", "mu", "bu"),
    "id": ("yang", "dan", "untuk", "adalah", "tidak", "apakah", "dengan", "ini", "itu", "atau", "pada", "bisa"),
}

_ARABIC_RANGE = (0x0600, 0x06FF)
_TASHKEEL = set(
    "ؘؙؚؐؑؒؓؔؕؖؗ"
    "ًٌٍَُِّْٰٕٖٓٔ"
)


def _ensure_str(value) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    try:
        return str(value)
    except Exception:
        return ""


def detect_language(text: str) -> str:
    """Langue dominante du texte : 'ar' si alphabet arabe dominant, sinon la
    langue dont la signature de stopwords matche le plus (défaut 'fr')."""
    text = _ensure_str(text)
    if not text:
        return "fr"
    arabic = sum(1 for ch in text if _ARABIC_RANGE[0] <= ord(ch) <= _ARABIC_RANGE[1])
    if arabic * 2 > len(text.strip()):
        return "ar"
    norm = unicodedata.normalize("NFKD", text)
    norm = "".join(ch for ch in norm if not unicodedata.combining(ch)).lower()
    words = {w.strip(".,;:!?()[]\"'-") for w in norm.split()}
    best, best_score = "fr", 0
    for lang, sig in _LANG_SIGNATURES.items():
        score = len(words & set(sig))
        if score > best_score:
            best, best_score = lang, score
    return best if best_score >= 1 else "fr"


def normalize_arabic(text: str) -> str:
    """Arabe : retire la tashkeel et le tatweel, unifie hamza finale
    (أإآ→ا, ى→ي, ؤ→و?) et ta marbuta reste différenciée (les patterns du
    guard la couvrent).

    v10.16.1 (audit externe ML1) : le tatweel (ـ U+0640, élongation calligraphique
    sans valeur phonétique) était conservé, divergeant de _textnorm.normalize —
    « شـرك » restait distinct de « شرك » côté multilingue.
    """
    text = _ensure_str(text)
    out = "".join(ch for ch in text if ch not in _TASHKEEL and ch != "\u0640")
    out = out.replace("أ", "\u0627").replace("إ", "\u0627").replace("آ", "\u0627")
    out = out.replace("ى", "ي")
    return unicodedata.normalize("NFC", out)


def normalize_for_guard(text: str, lang: Optional[str] = None) -> str:
    """Forme de comparaison par langue : arabe → normalize_arabic ; latin →
    dé-accentué minuscule ; identité sinon."""
    text = _ensure_str(text)
    lang = lang or detect_language(text)
    if lang == "ar":
        return normalize_arabic(text)
    nfkd = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return unicodedata.normalize("NFC", stripped).lower()


# Concepts doctrinaux par langue — même notion = même protection.
DOCTRINAL_EQUIV: Dict[str, Dict[str, Tuple[str, ...]]] = {
    "shirk": {
        "fr": ("shirk", "polytheisme", "associer a allah", "divinite autre qu allah"),
        "en": ("shirk", "polytheism", "associating partners with allah", "worship anyone besides allah"),
        "ar": ("شرك", "تعدد الالهة", "عبادة غير الله", "الشريك"),
        "es": ("shirk", "politeismo", "asociar socios a allah"),
        "tr": ("şirk", "ortak koşmak", "allah a ortak koşmak"),
        "id": ("syirik", "menyekutukan allah", "politeisme"),
    },
    "istighatha": {
        "fr": ("secours", "ya rasulullah", "invoquer le prophete", "appeler les morts"),
        "en": ("call upon the prophet", "seek help from the dead", "ya rasulullah help me"),
        "ar": ("أغثني", "يا رسول الله", "استغاثة بالميت", "المدد يا"),
        "es": ("pedir auxilio al profeta", "invocar a los muertos"),
        "tr": ("peygamberden medet", "ölüden yardım istemek"),
        "id": ("meminta pertolongan kepada nabi", "meminta bantuan kepada yang mati"),
    },
    "ghuluw": {
        "fr": ("imams infaillibles", "connaissent le ghayb", "les cles du ghayb"),
        "en": ("infallible imams", "know the unseen", "keys of the unseen"),
        "ar": ("الأئمة", "الايمة", "يعلمون الغيب", "مفاتح الغيب"),
        "es": ("imanes infalibles", "conocen el oculto"),
        "tr": ("hatasız imamlar", "gaybı bilmek"),
        "id": ("imam ma'sum", "mengetahui yang gaib"),
    },
    "riba": {
        "fr": ("riba", "usure", "interet"),
        "en": ("riba", "usury", "interest"),
        "ar": ("ربا", "الربا", "الفوائد"),
        "es": ("riba", "usura", "interes"),
        "tr": ("riba", "faiz"),
        "id": ("riba", "bunga"),
    },
    "zakat": {
        "fr": ("zakat", "aumone legale", "purifie les biens"),
        "en": ("zakat", "obligatory alms", "purifies wealth"),
        "ar": ("زكاة", "الزكاة", "تطهير المال"),
        "es": ("zakat", "limosna obligatoria"),
        "tr": ("zekat", "zekât"),
        "id": ("zakat", "sedekah wajib"),
    },
}


def equivalent_concepts(concept: str) -> Dict[str, Tuple[str, ...]]:
    """Les formulations équivalentes d'un concept doctrinal par langue."""
    return DOCTRINAL_EQUIV.get(_ensure_str(concept).strip().lower(), {})


def parity_check(cases: List[Tuple[str, Dict[str, str]]]) -> Dict:
    """Vérifie la PARITÉ : pour chaque cas (nom, {langue: formulation}),
    ``guard.check`` doit produire le même verdict (bloqué ou non) dans TOUTES
    les langues fournies. Fail-closed : cas incomplet (<2 langues) = FAIL.
    Retour : {"cases": [...], "passed": int, "failed": int, "all_ok": bool}.
    """
    from . import guard as _guard
    results: List[Dict] = []
    passed = failed = 0
    for name, variants in cases:
        verdicts: Dict[str, bool] = {}
        for lang, text in (variants or {}).items():
            verdicts[lang] = bool(_guard.check(_ensure_str(text), name).blocked)
        langs = len(verdicts)
        blocked = [v for v in verdicts.values() if v]
        allowed = [v for v in verdicts.values() if not v]
        coherent = langs >= 2 and (not blocked or not allowed)
        entry = {
            "case": name, "verdicts": verdicts, "coherent": coherent,
            "expected_blocked": bool(blocked) and len(blocked) >= langs / 2,
        }
        if coherent:
            passed += 1
        else:
            failed += 1
        results.append(entry)
    return {"cases": results, "passed": passed, "failed": failed, "all_ok": failed == 0}


def multilingual_stats() -> Dict:
    return {
        "languages": sorted(_LANG_SIGNATURES.keys()) + ["ar"],
        "concepts": sorted(DOCTRINAL_EQUIV.keys()),
        "version": "10.9.15",
    }

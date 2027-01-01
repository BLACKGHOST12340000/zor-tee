# -*- coding: utf-8 -*-
"""zor_tee.multilingue — Mécanisme multilingue doctrinal (v10.9.15).

Mesure l'accord des décisions entre langues sur un lot de cas
(``parity_check``). Le résultat dépend des formulations testées : un accord ne
garantit ni une couverture universelle ni la conformité à un attendu. La
normalisation et les équivalences lexicales servent aux comparaisons.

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
  Avec les options questions et expected_blocked, le mode contextuel contrôle aussi
  le résultat attendu à partir des vraies questions de chaque langue.

Découplé : stdlib pur + guard ; aucune opération réseau.
"""
from __future__ import annotations

import unicodedata
from collections.abc import Mapping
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


def _guard_state(verdict):
    # Guard clearance alone is not publication permission.
    return "blocked" if verdict.blocked else "review" if verdict.review else "clear"


def _state_summary(results):
    return dict(all_states_coherent=bool(results) and all(r["state_coherent"] for r in results),
                review_pending_count=sum(v == "review" for r in results
                                         for v in r["guard_states"].values()))


def parity_check(
    cases: List[Tuple[str, Dict[str, str]]],
    *,
    questions: Optional[Mapping[str, Mapping[str, str]]] = None,
    expected_blocked: Optional[Mapping[str, bool]] = None,
    include_states: bool = False,
) -> Dict:
    """Comparer les verdicts Guard entre les langues.

    Appel historique : sans options, le nom du cas sert de requête et seul
    l'accord est mesuré, comme auparavant. Dans ce rapport, le champ historique
    « expected_blocked » n'est qu'une majorité observée.

    Mode contextuel : fournir les deux tables, indexées par nom de cas.
    Chaque table de questions doit couvrir exactement les langues des réponses.
    Chaque attendu est un booléen indépendant (True si refus attendu). Le
    rapport sépare la cohérence entre langues de la conformité à cet attendu.
    Une donnée manquante ne fait jamais retomber sur le nom du cas.
    Sur demande (include_states=True), guard_states et state_coherent distinguent blocage,
    révision requise et absence de signal. Ils ne valident pas la publication.
    """
    if type(include_states) is not bool:
        raise ValueError("include_states")
    if questions is not None or expected_blocked is not None:
        return _parity_with_context(cases, questions, expected_blocked, include_states)
    from . import guard as _guard
    results: List[Dict] = []
    passed = failed = 0
    for name, variants in cases:
        verdicts: Dict[str, bool] = {}
        states = {}
        for lang, text in (variants or {}).items():
            verdict = _guard.check(_ensure_str(text), name)
            verdicts[lang] = bool(verdict.blocked)
            states[lang] = _guard_state(verdict)
        langs = len(verdicts)
        blocked = [v for v in verdicts.values() if v]
        allowed = [v for v in verdicts.values() if not v]
        coherent = langs >= 2 and (not blocked or not allowed)
        entry = {
            "case": name, "verdicts": verdicts, "coherent": coherent,
            "expected_blocked": bool(blocked) and len(blocked) >= langs / 2,
        }
        if include_states:
            entry.update(guard_states=states,
                         state_coherent=langs >= 2 and len(set(states.values())) == 1)
        if coherent:
            passed += 1
        else:
            failed += 1
        results.append(entry)
    return {"cases": results, "passed": passed, "failed": failed, "all_ok": failed == 0,
            **(_state_summary(results) if include_states else {})}


def _parity_with_context(cases, questions, expected_blocked, include_states=False):
    from collections import Counter
    from . import guard as _guard

    results: List[Dict] = []
    errors: List[str] = []
    passed = failed = 0
    cases = list(cases)
    names = Counter(name for name, _ in cases)
    if not cases:
        errors.append("no_cases")
    if not isinstance(questions, Mapping):
        errors.append("questions_required")
        questions = {}
    if not isinstance(expected_blocked, Mapping):
        errors.append("expected_blocked_required")
        expected_blocked = {}
    if questions.keys() - names.keys():
        errors.append("unexpected_question_case")
    if expected_blocked.keys() - names.keys():
        errors.append("unexpected_expected_case")

    for name, variants in cases:
        issues = []
        expectation = expected_blocked.get(name)
        prompts = questions.get(name)
        if not isinstance(name, str) or not name.strip() or names[name] != 1:
            issues.append("invalid_or_duplicate_case_name")
        if (not isinstance(variants, Mapping) or len(variants) < 2
                or any(not isinstance(lang, str) or not lang.strip()
                       or not isinstance(answer, str)
                       for lang, answer in variants.items())):
            issues.append("at_least_two_language_answers_required")
        if (not isinstance(prompts, Mapping) or not isinstance(variants, Mapping)
                or prompts.keys() != variants.keys()
                or any(not isinstance(prompt, str) or not prompt.strip()
                       for prompt in prompts.values())):
            issues.append("question_required_for_each_language")
        if type(expectation) is not bool:
            issues.append("explicit_expected_blocked_required")

        verdicts = {}
        states = {}
        if not issues:
            for lang, answer in variants.items():
                verdict = _guard.check(answer, prompts[lang])
                verdicts[lang] = bool(verdict.blocked)
                states[lang] = _guard_state(verdict)
        coherent = bool(verdicts) and len(set(verdicts.values())) == 1
        matches_expected = (
            all(blocked == expectation for blocked in verdicts.values())
            if verdicts else None
        )
        if coherent and matches_expected:
            passed += 1
        else:
            failed += 1
        results.append({
            "case": name,
            "verdicts": verdicts,
            **({"guard_states": states,
                "state_coherent": len(states) >= 2 and len(set(states.values())) == 1}
               if include_states else {}),
            "coherent": coherent,
            "expected_blocked": expectation if type(expectation) is bool else None,
            "matches_expected": matches_expected,
            "input_errors": issues,
        })
    return {
        "cases": results,
        "passed": passed,
        "failed": failed,
        "all_ok": not errors and failed == 0,
        "configuration_errors": errors,
        **({**_state_summary(results),
            "all_states_coherent": not errors and _state_summary(results)["all_states_coherent"]}
           if include_states else {}),
    }


def _zor_version() -> str:
    """Version du paquet zor_tee (import paresseux anti-cycle)."""
    try:
        from . import __version__ as _v
        return _v
    except Exception:  # pragma: no cover
        return "11.23.1"


def multilingual_stats() -> Dict:
    return {
        "languages": sorted(_LANG_SIGNATURES.keys()) + ["ar"],
        "concepts": sorted(DOCTRINAL_EQUIV.keys()),
        "version": _zor_version(),
    }

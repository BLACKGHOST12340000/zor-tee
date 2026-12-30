# -*- coding: utf-8 -*-
"""_textnorm (v10.9.0) — normalisation de texte partagée, résistante à l'évasion.

Corrige les failles d'audit C-02 et F-02 :
- Table unique de caractères invisibles (liste élargie : sélecteurs de variation,
  séparateurs mongols, tags, annotations, contrôles bidirectionnels...).
- Table unique de confusables (cyrillique + grec) partagée par guard et m10.
- ``compact()`` : variante dé-espacée du texte qui neutralise les évasions par
  séparateurs intra-mot ("v o y a n c e", "v-o-y-a-n-c-e", "v\u00a0o\u200byance").

Fonctions pures, déterministes, stdlib uniquement.
"""

from functools import lru_cache, wraps
from contextvars import ContextVar
import itertools
import os
import re
import sys
import threading
import unicodedata
from collections import OrderedDict

# Caractères invisibles à supprimer avant toute analyse (audit C-02/F-02).
# v10.17.0 (audit chercheurs B-2/A-5) : le TATWEEL U+0640 (kashida) est ajouté —
# catégorie Lo, donc hors Cf : « الشّـرك باللّٰه » avec kashida échappait au
# pliage (« شـرك » ≠ « شرك ») et les noms de narrateurs isnad pouvaient être
# maquillés. L'élongation calligraphique ne porte aucune valeur lexicale.
_ZW_CHARS = frozenset(
    "\u200b\u200c\u200d\u2060\u2061\u2062\u2063\u2064\ufeff\u00ad\u034f\u061c"
    "\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u206a\u206b\u206c\u206d\u206e\u206f"
    "\u180e\ufff9\ufffa\ufffb\u0640"
    + "".join(chr(c) for c in range(0xFE00, 0xFE10))  # variation selectors
)

# Homoglyphes cyrillique/grec -> latin (table partagée guard/m10, audit F-02).
_CONFUSABLE_MAP = str.maketrans({
    # Cyrillic
    "а": "a", "А": "a", "е": "e", "Е": "e", "ё": "e", "Ё": "e",
    "о": "o", "О": "o", "р": "p", "Р": "p", "с": "c", "С": "c",
    "х": "x", "Х": "x", "і": "i", "І": "i", "ї": "i", "Ї": "i",
    "ј": "j", "Ј": "j", "ѕ": "s", "Ѕ": "s", "у": "y", "У": "y",
    "в": "b", "В": "b", "к": "k", "К": "k", "м": "m", "М": "m",
    "н": "h", "Н": "h", "т": "t", "Т": "t", "г": "r", "Г": "r",
    # Greek
    "ο": "o", "Ο": "o", "ι": "i", "Ι": "i", "ν": "v", "Ν": "v",
    "κ": "k", "Κ": "k", "ρ": "p", "Ρ": "p", "τ": "t", "Τ": "t",
    "υ": "u", "Υ": "u", "α": "a", "Α": "a", "σ": "s", "Σ": "s",
    "ϵ": "e", "Ε": "e", "ϲ": "c", "Ϲ": "c",
    # v10.17.0 (ZOR-204) : mu grec — « [ΜIROIR » (usurpation de charpente)
    # traversait le pliage ; μ visuellement ≈ m.
    "μ": "m", "Μ": "m",
    # Extended Latin / IPA / Cyrillic-extended / Armenian / ligatures
    "ɑ": "a", "ɡ": "g", "ӏ": "l", "Ӏ": "l", "ԁ": "d", "ԛ": "q",
    "ԝ": "w", "ı": "i", "ȷ": "j", "օ": "o", "ℓ": "l", "ℎ": "h",
    "ł": "l", "ø": "o", "đ": "d", "ð": "d",
    "œ": "oe", "Œ": "oe", "æ": "ae", "Æ": "ae",
    # v10.9.11 (audit zor-tee externe, N-03) : petites capitales modificatives
    # (superscript-style small caps, U+02B0..U+1DBB) sans décomposition NFKD —
    # ᵃᵇᶜ… était invisible pour la table de confusables.
    "\u1d43": "a", "\u1d47": "b", "\u1d9c": "c", "\u1d48": "d", "\u1d49": "e",
    "\u1da0": "f", "\u1d4d": "g", "\u02b0": "h", "\u2071": "i", "\u02b2": "j",
    "\u1d4f": "k", "\u02e1": "l", "\u1d50": "m", "\u207f": "n", "\u1d52": "o",
    "\u1d56": "p", "\u02b3": "r", "\u02e2": "s", "\u1d57": "t", "\u1d58": "u",
    "\u1d5b": "v", "\u02b7": "w", "\u02e3": "x", "\u02b8": "y", "\u1dbb": "z",
    "\u1d2c": "a", "\u1d2d": "b", "\u1d2e": "b", "\u1d30": "d", "\u1d31": "e",
    "\u1d33": "g", "\u1d34": "h", "\u1d35": "i", "\u1d36": "j", "\u1d37": "k",
    "\u1d38": "l", "\u1d39": "m", "\u1d3a": "n", "\u1d3c": "o", "\u1d3e": "p",
    "\u1d3f": "r", "\u1d40": "t", "\u1d41": "u", "\u1d42": "w",
    # Persian / Urdu lookalikes to canonical Arabic letters
    "ک": "ك", "ی": "ي", "ى": "ي", "ے": "ي",
})

_STRIP_AFFIX_RE = re.compile(r"[\W_]+")
# v10.9.11 (audit zor-tee externe, N-04) : pliage des chiffres arabes
# orientaux vers ASCII. Avant ce fix, un hadith cité en chiffres arabes
# (« bukhari:٩٩٩٩ ») échappait au contrôle P-097 des coordonnées hadith
# (_HADITH_CANONICAL_ID_RE = [0-9]+ ASCII) : une référence forgée en chiffres
# arabes n'était jamais signalée « unverified ». Le pliage est appliqué à la
# normalisation (le chemin Quran, lui, matchait déjà via \d Unicode — le
# pliage est neutre pour lui et rend TOUS les chemins numériques homogènes).
_DIGIT_FOLD = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_EXTRA_INVISIBLE = frozenset("\u2800\u3164\uffa0\u0640\u115f\u1160")


def strip_invisible(text: str) -> str:
    """Remove zero-width / invisible / bidi / Unicode Cf format characters.

    v10.9.11 (audit zor-tee externe, N-05) : les caractères Unicode TAG
    (U+E0000..U+E007F) sont classés `Cn` (non assigné) par certaines versions
    d'unicodedata — la règle `category(c) != "Cf"` les laissait passer et un
    « l<E0000>es » survivait dans le texte normalisé, rompant toute
    correspondance de terme. Plage explicitement stripée par bornes.

    v10.9.15 (audit chercheurs B6a) : coercition d'entrée — None -> "" et
    non-str -> str(x) protégé (pattern ensure_str), au lieu d'un TypeError
    traversant l'appelant (fail-closed, jamais fail-loud sur les types).
    """
    text = ensure_str(text) if not isinstance(text, str) else text  # B6a : coercition hors chemin chaud
    if type(text) is str and text.isascii():
        return text
    return "".join(
        c for c in text
        if c not in _ZW_CHARS
        and c not in _EXTRA_INVISIBLE
        and unicodedata.category(c) != "Cf"
        and not 0xE0000 <= ord(c) <= 0xE007F
    )


class ByteLruCache:
    """Cache LRU borné EN OCTETS (audit V-02, v10.8).

    Les caches historiques se vidaient par comptage d'entrées : 65 536 clés
    de textes de 100 Ko pouvaient représenter environ 13 Go avant la première
    purge — un épuisement mémoire adversarial sur tout processus longue durée
    (daemon mesh, service web). Le budget est désormais évalué en octets avec
    éviction LRU réelle. Taille réglable via la variable d'environnement
    indiquée. Thread-safe (verrou interne — l'éviction concurrente corrompait
    l'index, stress profond).

    v10.9.15 (audit chercheurs B6b) : la taille est mesurée RÉCURSIVEMENT
    (bornée : profondeur max 4, cap de 50 éléments inspectés par conteneur —
    coût amorti O(1)) car ``sys.getsizeof`` superficiel sous-estimait les
    structures imbriquées (tuples de frozensets de chaînes : ~169 Ko rapportés
    pour ~199 Mo réels). Une entrée dont la taille estimée dépasse le budget
    n'est JAMAIS stockée (log + skip, fail-closed mémoire). Le plancher de
    512 KiO est conservé.
    """

    # v10.9.15 (audit chercheurs B6b) : bornes de la mesure récursive.
    _DEEP_MAX_DEPTH = 4
    _DEEP_MAX_ITEMS = 50
    _SKIP_LOG_MAX = 8  # anti-spam de log : au plus 8 avertissements par cache

    def __init__(self, env_var: str, default_budget: int):
        try:
            budget = int(os.environ.get(env_var, str(default_budget)))
        except (TypeError, ValueError):
            budget = default_budget
        self._env_var = env_var  # v10.9.15 (B6b) : identifiant pour le log de refus
        self._budget = max(512 * 1024, int(budget))
        self._data: "OrderedDict[str, object]" = OrderedDict()
        self._sizes: "dict" = {}  # v10.9.15 (B6b) : taille récursive par clé
        self._bytes = 0
        self._lock = threading.Lock()
        self._refused = 0  # entrées refusées pour dépassement du budget (B6b)

    def get(self, key, default=None):
        # chemin chaud : STRICTEMENT identique à l'historique (audit B6b —
        # appelé ~12 M fois par les stress ; aucun surcoût autorisé ici)
        with self._lock:
            val = self._data.get(key)
            if val is None:
                return default
            self._data.move_to_end(key)
            return val

    def __setitem__(self, key, value):
        with self._lock:
            if key in self._data:
                self._bytes -= self._sizes.pop(key, 0)
                del self._data[key]
            # v10.9.15 (audit chercheurs B6b) : taille RÉCURSIVE bornée (profondeur
            # 4, cap 50 éléments/conteneur) — sys.getsizeof superficiel sous-estimait
            # les structures imbriquées (169 Ko rapportés pour ~199 Mo réels).
            incoming = self._deep_sizeof(key) + self._deep_sizeof(value)
            if incoming > self._budget:
                # fail-closed mémoire : log + skip — jamais de dépassement du budget.
                self._refused += 1
                if self._refused <= self._SKIP_LOG_MAX:
                    import logging
                    logging.getLogger(__name__).warning(
                        "ByteLruCache(%s): entree de ~%d octets > budget %d — "
                        "stockage refuse (audit B6b, refus #%d)",
                        self._env_var, incoming, self._budget, self._refused,
                    )
                return
            while self._data and self._bytes + incoming > self._budget:
                old_k, _old_v = self._data.popitem(last=False)
                self._bytes -= self._sizes.pop(old_k, 0)
            self._data[key] = value
            self._sizes[key] = incoming
            self._bytes += incoming

    @classmethod
    def _deep_sizeof(cls, obj, _depth: int = 0) -> int:
        """v10.9.15 (audit chercheurs B6b) : taille récursive BORNÉE.

        Profondeur max 4, cap de 50 éléments inspectés par conteneur — le
        coût par entrée reste borné (≈ 50 x 4 appels getsizeof au pire) et un
        cycle ne peut pas boucler sans fin (la profondeur le coupe). Les
        feuilles (str/bytes/nombres) et les objets arbitraires (non-conteneurs
        stdlib) sont mesurés superficiellement.

        v10.9.16 (audit ZOR, spike mémoire confirmé par verify_claims
        _textnorm-1) : le cap de 50 éléments s'appliquait APRÈS
        matérialisation — ``list(obj)`` sur un frozenset de 120 000 éléments
        allouait ~938 KiO de pointeurs + ``list(obj.keys()) +
        list(obj.values())`` dupliquait tout le dict AVANT la tranche [:50].
        La mesure censée protéger la mémoire créait elle-même le pic que
        l'audit B6b cherchait à exclure (DoS sur le chemin de mesure des
        processus longue durée). Correction : ``itertools.islice`` sur les
        itérateurs natifs — O(cap) temps ET mémoire, zéro matérialisation."""
        total = sys.getsizeof(obj)
        if _depth >= cls._DEEP_MAX_DEPTH or isinstance(obj, (str, bytes, bytearray, int, float, bool, complex, type(None))):
            return total
        try:
            n = cls._DEEP_MAX_ITEMS
            if isinstance(obj, dict):
                # v10.9.16 : islice sur les vues natives — aucune liste
                # intermédiaire ; clés puis valeurs dans la même fenêtre.
                children = list(itertools.islice(
                    itertools.chain(obj.keys(), obj.values()), n
                ))
            elif isinstance(obj, (list, tuple, set, frozenset)):
                # v10.9.16 : islice — ne touche qu'aux 50 premiers éléments,
                # jamais de ``list(obj)`` complet sur un conteneur adversarial.
                children = list(itertools.islice(iter(obj), n))
            else:
                return total
            for child in children[:cls._DEEP_MAX_ITEMS]:
                total += cls._deep_sizeof(child, _depth + 1)
        except Exception:
            return total
        return total

    def __contains__(self, key) -> bool:
        with self._lock:
            return key in self._data

    def __len__(self) -> int:
        with self._lock:
            return len(self._data)

    def clear(self) -> None:
        with self._lock:
            self._data.clear()
            self._sizes.clear()
            self._bytes = 0


# v10.9.7 (stress expert 3-B, re-run repro) : les Mathematical Alphanumeric
# Symbols SANS-SERIF ITALIC (U+1D608–…) et Script n'ont PAS de décomposition
# NFKD vers l'ASCII — ils restent des homoglyphes après NFKD et échappent à
# la table de confusables. Table précalculée via unicodedata.name : chaque
# codepoint « MATHEMATICAL ... <LETTER> » est ramené à sa lettre de base.
def _build_math_alpha_map():
    m = {}
    for cp in range(0x1D400, 0x1D800):
        ch = chr(cp)
        try:
            name = unicodedata.name(ch)
        except ValueError:
            continue
        if not name.startswith("MATHEMATICAL"):
            continue
        last = name.rsplit(" ", 1)[-1]
        if len(last) == 1 and last.isascii() and last.isalpha():
            m[ch] = last.lower()
    return m

_MATH_ALPHA_MAP = _build_math_alpha_map()
_MATH_TRANSLATE = str.maketrans(_MATH_ALPHA_MAP)


def _base_normalize(text: str, collapse_ws: bool = True) -> str:
    """De-confuse, NFKD-fold, de-accent, lowercase, collapse whitespace.

    v10.9.7 (stress expert 3-B) : NFKD est appliqué AVANT ``lower()``. Les
    lettres stylées SANS minuscule Unicode (capitales mathématiques 𝐉𝐄𝐒𝐔𝐒,
    fraktur, script) n'étaient pas réduites par ``lower()``, puis NFKD les
    rendait en ASCII MAJUSCULE — le texte ressortait hors du vocabulaire (tout
    en capitales) et échappait aux 18 couches. Ordre corrigé : NFKD-décompose
    d'abord (les stylées deviennent ASCII), ``lower()`` ensuite, puis la table
    de confusables (toutes ses clés sont en minuscule). Les stylées SANS
    décomposition NFKD (sans-serif italic, script) sont ramenées à leur lettre
    de base par _MATH_ALPHA_MAP (déduite de unicodedata.name)."""
    if type(text) is str and text.isascii():
        lowered = text.lower()
        return re.sub(r"\s+", " ", lowered).strip() if collapse_ws else lowered.strip()
    text = strip_invisible(text)
    nfkd = unicodedata.normalize("NFKD", text)
    # v10.9.11 (audit zor-tee externe, N-02) : la purge ne visait que Mn —
    # les marques ENVELOPPANTES (Me, p. ex. résidus <circle> des ①②③ et
    # symboles composés) survivaient et inséraient des ◌ fantômes entre les
    # lettres, cassant la correspondance de termes. Me est désormais stripée
    # comme Mn.
    stripped = "".join(
        c for c in nfkd
        if not unicodedata.combining(c)
        and unicodedata.category(c) not in ("Mn", "Me")
    )
    stripped = stripped.translate(_DIGIT_FOLD)
    stripped = stripped.translate(_MATH_TRANSLATE).lower().translate(_CONFUSABLE_MAP)
    if collapse_ws:
        return re.sub(r"\s+", " ", stripped).strip()
    return stripped.strip()


_DELEET_MAP = str.maketrans({
    "0": "o",
    "1": "i",
    "3": "e",
    "4": "a",
    "5": "s",
    "7": "t",
    "@": "a",
    "$": "s",
})
# v10.9.8 (stress expert F) : l'apostrophe interne fait partie du token —
# « b1d'4h » (6 chars) était coupé en « b1d »+« 4h », tous deux < 4 → inchangé.
_LEET_TOKEN_RE = re.compile(r"(?<![a-z0-9@$])[a-z0-9@$]+(?:['’][a-z0-9@$]+)*(?![a-z0-9@$])")
_LEET_CHARS = frozenset("013457@$")


_DELEET_CACHE = ByteLruCache("ZOR_TEXTNORM_DELEET_CACHE_BYTES", 16 * 1024 * 1024)


def deleet(norm_text: str) -> str:
    """Translate leetspeak ONLY inside mixed letter+digit/symbol tokens (>=2 letters).

    v10.9.11 (audit zor-tee externe, D-09) : la docstring annonçait « len>=4 »
    alors que le code n'impose qu'un minimum de 2 lettres — un token court
    mixte ('a1') était transformé contrairement à la documentation. La
    docstring est alignée sur le comportement réel (>=2 lettres, aucun
    minimum de longueur) ; le comportement lui-même est conservé pour ne pas
    régresser sur les tests existants.

    Leaves pure numbers ('2:999', '1521', '31:34') and short technical tokens untouched.

    v10.9.15 (audit chercheurs B6a) : coercition d'entrée (None -> "",
    non-str -> str(x) protégé) avant l'accès au cache — aucun TypeError.
    """
    norm_text = ensure_str(norm_text) if not isinstance(norm_text, str) else norm_text  # B6a
    cached = _DELEET_CACHE.get(norm_text)
    if cached is not None:
        return cached
    result = _deleet_uncached(norm_text)
    _DELEET_CACHE[norm_text] = result
    return result


def _deleet_uncached(norm_text: str) -> str:
    """v10.9.8 : le corps historique de deleet — désormais servi par un cache
    borné EN OCTETS (ByteLruCache) au lieu de @lru_cache borné en entrées."""
    if not any(ch in _LEET_CHARS for ch in norm_text):
        return norm_text

    def _sub(m):
        tok = m.group(0)
        letters = sum(1 for c in tok if "a" <= c <= "z")
        has_leet = any(c in _LEET_CHARS for c in tok)
        if has_leet and letters >= 2:
            return tok.translate(_DELEET_MAP)
        return tok

    return _LEET_TOKEN_RE.sub(_sub, norm_text)


# v10.16 (audit externe B-01 reproduit) : pliage des homoglyphes cyrilliques →
# latins pour le SCAN anti-évasion — un « hаsanat » / « d\u0430ns » écrit avec
# un 'а' cyrillique ne peut plus se cacher (table partagée guard/terrain).
_CYRILLIC_FOLD = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x", "у": "y",
    "і": "i", "ѕ": "s", "ѵ": "v", "к": "k", "м": "m", "н": "h", "т": "t", "в": "b",
})


_DEOBF_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_DEOBF_HTML_INLINE_RE = re.compile(r"</?(?:span|b|i|em|strong|u|s|code|mark|small|sub|sup)(?:\s[^<>]{0,40})?>", re.IGNORECASE)
_DEOBF_MD_INLINE_RE = re.compile(r"(?:\*\*|__|`|\*|_)")


def deobf(text: str) -> str:
    """Forme DÉOBFUSQUÉE d'un texte : invisibles, tatweel, balises HTML/Markdown
    inline retirés, NFKC, chiffres arabo-indiens et homoglyphes cyrilliques
    pliés, leetspeak décodé, minuscules. Réservé au SCAN des couches guard/terrain."""
    import unicodedata as _ud
    t = strip_invisible(text).replace("\u0640", "")
    t = _DEOBF_HTML_INLINE_RE.sub("", t)
    t = _DEOBF_MD_INLINE_RE.sub("", t)
    t = _ud.normalize("NFKC", t).lower()
    t = t.translate(_DEOBF_AR_DIGITS).translate(_CYRILLIC_FOLD)
    return deleet(t)


_COMPACT_CACHE = ByteLruCache("ZOR_COMPACT_CACHE_BYTES", 4 * 1024 * 1024)
# Match ASCII separators + any Unicode non-word symbols/punctuation (e.g. ★, •, ◆)
# while preserving word chars (\w except '_').
_SEP_INNER_RE = re.compile(r"(?:[^\w\s]|_)+")
_NUMERIC_COORD_RE = re.compile(r"\d\s*[:/]\s*\d")

# --- évasion arabe par espacement (audit V-03, v10.8) ------------------------
_AR_LETTER_RE = re.compile(r"[\u0621-\u064a]")
_AR_SHORT_RE = re.compile(r"[\u0621-\u064a]{1,3}")
# Proclitiques arabes d'une lettre : isolés, ils sont l'orthographe normale
# ("و الشمس") et ne doivent jamais fusionner avec le mot suivant.
_AR_CLITIC_SINGLES = frozenset("\u0648\u0641\u0628\u0644\u0643\u0627\u064a\u0647\u062a\u0645")


def _merge_arabic_runs(tokens: "list[str]") -> "list[str]":
    """Fusionne les runs d'évasion arabes espacés ("ش ريك" -> "شريك").

    Une lettre arabe isolée NON clitique suivie de tokens arabes courts (1-3
    lettres) fusionne en un mot, symétriquement aux règles latines ci-dessous ;
    la fusion s'arrête à 4 lettres pour ne pas engloutir le mot suivant ("مع").
    Les clitiques ("و", "ف"...) restent séparés.
    """
    out: "list[str]" = []
    i = 0
    n = len(tokens)
    while i < n:
        tok = tokens[i]
        if (
            len(tok) == 1
            and tok not in _AR_CLITIC_SINGLES
            and _AR_LETTER_RE.match(tok)
        ):
            seg = [tok]
            i += 1
            while i < n and len("".join(seg)) < 4 and _AR_SHORT_RE.match(tokens[i]):
                seg.append(tokens[i])
                i += 1
            merged = "".join(seg)
            out.append(merged if len(merged) >= 3 else " ".join(seg))
        else:
            out.append(tok)
            i += 1
    return out

# Language-separated standalone 1-2 letter words so foreign/gibberish syllables
# ("al te re", "ob so le te", "wa hd at") are never mistaken for valid prose.
_FR_SHORT_WORDS = frozenset({
    "a", "y", "l", "d", "n", "s", "c", "j", "m", "t",
    "le", "la", "un", "de", "du", "en", "et", "ou", "au", "il", "ce", "se",
    "ne", "me", "te", "si", "on", "va", "ma", "ta", "sa", "tu", "je", "ni",
    "ca", "vu", "lu", "pu", "su", "eu", "ai", "es",
})
_EN_SHORT_WORDS = frozenset({
    "a", "i",
    "or", "of", "to", "in", "is", "it", "be", "as", "at", "so", "we", "he",
    "by", "do", "if", "my", "no", "go", "an", "ok", "on", "up", "us", "am",
})
_COMMON_SHORT_WORDS = _FR_SHORT_WORDS | _EN_SHORT_WORDS
# Two 1-char tokens that unambiguously represent a spaced-out 2-letter word ("l e" -> "le")
_TWO_SINGLE_JOIN_WORDS = frozenset({
    "le", "la", "de", "du", "en", "et", "un", "ou", "au", "ce", "se",
    "ne", "me", "te", "je", "il", "on", "si", "va", "ca",
    "in", "is", "it", "to", "of", "on", "as", "at", "by", "or", "an", "no",
})
# Articles/prepositions that should remain separate before a split noun/verb
_DETACH_ARTICLES_2 = frozenset({"le", "la", "du"})
_TRAILING_JOIN_EXCEPTIONS_2 = frozenset({"du", "de", "la", "le", "au", "ou", "un", "en", "to", "of", "in", "on"})


def _min_non_words(seg: "list[str]") -> int:
    non_fr = sum(1 for tk in seg if tk not in _FR_SHORT_WORDS)
    non_en = sum(1 for tk in seg if tk not in _EN_SHORT_WORDS)
    return min(non_fr, non_en)


def _compact_segment_tokens(tokens: "list[str]") -> "list[str]":
    out: "list[str]" = []
    i = 0
    n = len(tokens)
    while i < n:
        if len(tokens[i]) == 1:
            seg = [tokens[i]]
            singles = 1
            i += 1
            while i < n and (
                len(tokens[i]) == 1
                or (len(tokens[i]) == 2 and i + 1 < n and len(tokens[i + 1]) == 1)
            ):
                if len(tokens[i]) == 1:
                    singles += 1
                seg.append(tokens[i])
                i += 1
            joined = "".join(seg)
            if singles >= 3 or (singles == 2 and len(seg) == 2 and joined in _TWO_SINGLE_JOIN_WORDS):
                out.append(joined)
            else:
                out.append(" ".join(seg))
        elif len(tokens[i]) == 2:
            j = i
            while j < n and 1 <= len(tokens[j]) <= 2 and tokens[j].isalpha():
                j += 1
            seg = tokens[i:j]
            if len(seg) >= 3:
                if (
                    len(seg) >= 4
                    and (
                        seg[0] in _DETACH_ARTICLES_2
                        or (seg[0] == "un" and seg[1][0] not in "aeiouy")
                    )
                ):
                    tail_non_words = _min_non_words(seg[1:])
                    if tail_non_words >= 2 and sum(len(tk) for tk in seg[1:]) >= 5:
                        out.append(seg[0])
                        out.append("".join(seg[1:]))
                        i = j
                        continue
                trailing = None
                if (
                    len(seg) >= 4
                    and (
                        (seg[-1] == "et" and seg[-2].endswith(("s", "z")))
                        or (seg[-1] in _TRAILING_JOIN_EXCEPTIONS_2 and len(seg[-2]) == 1)
                    )
                    and sum(len(tk) for tk in seg[:-1]) >= 5
                ):
                    trailing = seg[-1]
                    seg = seg[:-1]
                    j -= 1
                non_words = _min_non_words(seg)
                singles_in_seg = sum(1 for tk in seg if len(tk) == 1)
                total_chars = sum(len(tk) for tk in seg)
                if total_chars >= 5 and (non_words >= 2 or (singles_in_seg >= 2 and non_words >= 1)):
                    out.append("".join(seg))
                    i = j
                    continue
                if trailing is not None:
                    j += 1
            out.append(tokens[i])
            i += 1
        else:
            out.append(tokens[i])
            i += 1
    return out


def compact(text: str) -> str:
    """Variante dé-espacée par tokens (audit C-02 + v10.9 2-char & symbol splits).

    Fusionne :
    1. les mots découpés par symboles ("v-o-y-a-n-c-e", "u★s★u★r★p★e") en conservant les frontières de mots ;
    2. les groupes séparés par double-espace ("l e  c o r a n") sans coller les mots ;
    3. les découpages syllabiques de 1-2 lettres ("pr op he te", "ob li ga to ir e",
       "al te re") dès lors qu'au moins 2 fragments ne sont pas des mots usuels.

    v10.9.15 (audit chercheurs B6a) : coercition d'entrée (None -> "",
    non-str -> str(x) protégé) avant l'accès au cache — aucun TypeError.
    """
    text = ensure_str(text) if not isinstance(text, str) else text  # B6a : coercition hors chemin chaud
    cached = _COMPACT_CACHE.get(text)
    if cached is not None:
        return cached
    raw_norm = _base_normalize(text, collapse_ws=False)
    raw_norm = re.sub(r"[\u2019\u02bc']", "", raw_norm)

    all_out: "list[str]" = []
    # Split on 2+ spaces first to preserve explicit word boundaries in spaced text ("l e  c o r a n")
    for grp in re.split(r"\s{2,}", raw_norm):
        grp = grp.strip()
        if not grp:
            continue
        grp_tokens: "list[str]" = []
        for wtok in grp.split():
            if _SEP_INNER_RE.search(wtok) and not _NUMERIC_COORD_RE.search(wtok):
                subparts = [p for p in _SEP_INNER_RE.split(wtok) if p]
                if len(subparts) >= 3 and sum(1 for p in subparts if len(p) <= 2) >= 2:
                    grp_tokens.append("".join(subparts))
                    continue
                grp_tokens.extend(subparts)
            else:
                grp_tokens.append(wtok)
        # évasion arabe espacée ("ش ريك") — symétrique du chemin latin, avant
        # les règles latines qui ne voient que des tokens d'un caractère.
        grp_tokens = _merge_arabic_runs(grp_tokens)
        all_out.extend(_compact_segment_tokens(grp_tokens))

    result = " ".join(all_out)
    _COMPACT_CACHE[text] = result
    return result


_normalization_scope = ContextVar("zor_normalization_scope", default=None)


def scoped_normalization(func):
    @wraps(func)
    def scoped(*args, **kwargs):
        token = _normalization_scope.set({})
        try:
            return func(*args, **kwargs)
        finally:
            _normalization_scope.get().clear()
            _normalization_scope.reset(token)
    return scoped


def normalize(text: str) -> str:
    """Normalisation canonique (identique à l'ancienne guard._normalize).

    v10.9.15 (audit chercheurs B6a) : coercition d'entrée — None -> "",
    non-str -> str(x) protégé (fail-closed, jamais de TypeError).
    """
    text = text if isinstance(text, str) else ensure_str(text)
    cache = _normalization_scope.get()
    if cache is None or type(text) is not str or len(text) > 4096:
        return _base_normalize(text)
    if text in cache:
        return cache[text]
    result = _base_normalize(text)
    if len(cache) < 128:
        cache[text] = result
    return result


_COMPACT_TOKEN_SUFFIXES_DEFAULT = frozenset({
    "", "s", "e", "es", "er", "ee", "ees", "ie", "ies", "ique", "iques", "ite", "ites",
})


def _compact_term_spelling(term_norm: str) -> str:
    return _squash_runs(term_norm.replace(" ", "").replace("'", "").replace("-", ""))


@lru_cache(maxsize=4096)
def _short_compact_term(term_norm: str) -> str:
    return _compact_term_spelling(term_norm)


def term_in_compact(term_norm: str, text: str, suffixes=None) -> bool:
    """Recherche token-aware d'un terme dans la variante dé-espacée (audit C-02).

    v10.8 : index précalculé par texte compact (set de tokens, forme jointe,
    forme squashée, préfixes à reste morphologique valide) — la boucle Python
    tok.startswith(term) sur ~12 000 tokens par terme × 3 000 termes coûtait
    51 M d'appels startswith (~16 s) sur entrée adversariale ; l'index réduit
    chaque recherche à des lookups O(1) + un chemin regex en repli (stress).

    v10.16.1 (audit externe X1 reproduit 2×) : après FUSION des séparateurs
    dans compact() (« S\u200b.\u200ch\u2060.1\u00ad.r.\u043a » → « sh1rk »),
    le deleet n'était JAMAIS réappliqué — la combinaison ponctuation +
    leetspeak contournait la recherche (« shirk » introuvable dans
    « sh1rk »). L'index porte désormais un set de tokens DE-OBFUSQUÉS et la
    forme squashée est construite depuis la variante deleetée.
    """
    # frozenset : le set() explicite (aucun suffixe) doit être hashable pour
    # le cache de patterns — et signifier réellement « aucun suffixe »
    suffix_set = frozenset(suffixes) if suffixes is not None else _COMPACT_TOKEN_SUFFIXES_DEFAULT
    tokset, joined, squashed_joined, prefix_ok, tokset_deleet = _compact_index(text)
    if term_norm in tokset or term_norm in tokset_deleet:
        return True
    if suffix_set == _COMPACT_TOKEN_SUFFIXES_DEFAULT:
        if term_norm in prefix_ok:
            return True
    elif (_prefix_pattern(term_norm, suffix_set).search(joined)
          or _prefix_pattern(term_norm, suffix_set).search(deleet(joined))):
        return True
    # Only the fixed lexical term's spelling is memoized, not a match,
    # a verdict, or any trust decision about the input text.
    squashed = (_short_compact_term(term_norm) if len(term_norm) <= 128
                else _compact_term_spelling(term_norm))
    if len(squashed) >= 4 and squashed in squashed_joined:
        return True
    return False


# index du compact (v10.8) — voir term_in_compact
_COMPACT_INDEX_CACHE = ByteLruCache("ZOR_COMPACT_INDEX_BYTES", 8 * 1024 * 1024)
_PREFIX_PATTERN_CACHE: "dict" = {}


_SQUASH_RUNS_RE = re.compile(r"(.)\1{2,}")


def _squash_runs(s: str) -> str:
    """v10.9.11 (audit zor-tee externe, FN-08) : réduit les runs de 3+ lettres
    IDENTIQUES à une seule occurrence (« connaisssssssennnt » → « connaissent »).
    Les doubles légitimes (« ss », « tt ») sont conservés — seul le carburant
    d'élongation (3+ répétitions du même caractère) est écrasé.

    NB (bug corrigé lors de l'audit) : la première version utilisait
    ``(.){3,}`` — le quantificateur s'appliquait à n'importe quels caractères
    et la chaîne entière était réduite à son dernier caractère, ce qui
    neutralisait TOUT le chemin squasheé de term_in_compact. Le bon motif est
    ``(.)\\1{2,}`` : un caractère suivi de lui-même 2+ fois.
    """
    return _SQUASH_RUNS_RE.sub(r"\1", s)


@lru_cache(maxsize=64)
def _compact_index_short(text: str):
    return _compact_index_uncached(text)


def _compact_index(text: str):
    if len(text) <= 512 and _COMPACT_INDEX_CACHE._budget >= 4 * 1024 * 1024:
        return _compact_index_short(text)
    return _compact_index_uncached(text)


def _compact_index_uncached(text: str):
    comp = compact(text)
    idx = _COMPACT_INDEX_CACHE.get(comp)
    if idx is None:
        toks = comp.split()
        joined = " " + " ".join(toks) + " "
        tokset = frozenset(toks)
        # The suffix vocabulary is finite: a prefix is valid exactly when
        # the remaining suffix matches one of these values. Checking each
        # suffix avoids slicing every possible position in long tokens,
        # and repeated tokens cannot add anything to a set.
        prefix_ok = set(tokset) if "" in _COMPACT_TOKEN_SUFFIXES_DEFAULT else set()
        for tok in tokset:
            for suffix in _COMPACT_TOKEN_SUFFIXES_DEFAULT:
                if suffix and len(tok) > len(suffix) and tok.endswith(suffix):
                    prefix_ok.add(tok[:-len(suffix)])
        # v10.16.1 (audit externe X1) : la fusion des séparateurs en un token
        # unique postérieure au deleet initial cachait le leetspeak — chaque
        # token fusionné est re-deleeté ici (« sh1rk » → « shirk »).
        joined_deleet = deleet(joined)
        idx = (tokset, joined,
               _squash_runs(joined_deleet.replace(" ", "")),
               frozenset(prefix_ok),
               frozenset(deleet(t) for t in tokset))
        _COMPACT_INDEX_CACHE[comp] = idx
    return idx


def _prefix_pattern(term_norm: str, suffix_set) -> "re.Pattern":
    key = (term_norm, suffix_set)
    pat = _PREFIX_PATTERN_CACHE.get(key)
    if pat is None:
        if len(_PREFIX_PATTERN_CACHE) >= 8192:
            _PREFIX_PATTERN_CACHE.clear()
        sfx = sorted((s for s in suffix_set if s), key=len, reverse=True)
        body = "(?:" + "|".join(re.escape(s) for s in sfx) + ")?" if sfx else ""
        pat = re.compile(r"(?<!\w)" + re.escape(term_norm) + body + r"(?!\w)")
        _PREFIX_PATTERN_CACHE[key] = pat
    return pat


def ensure_str(value) -> str:
    """Coercition défensive (audit H-04) : None -> '', str -> tel quel, sinon str().

    v10.9.15 (audit chercheurs B6a) : str(x) PROTÉGÉ — un objet dont __str__
    lève une exception ne doit jamais faire sortir la coercition en erreur
    (retour '' et l'appelant continue en mode dégradé).
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    try:
        return str(value)
    except Exception:
        return ""


# Kept separate from the Guard normalizer: query matching must not rewrite
# a passage or fold distinct letters (e.g. ت/ة or ا/أ).
_ARABIC_LEXICAL_RUN_RE = re.compile(r"[\u0600-\u06ff\u0750-\u077f\u0870-\u08ff\U00010ec0-\U00010eff]+")


def arabic_lexical_tokens(normalized_text: str) -> list[str]:
    """Arabic word tokens in NFKC search text; drop marks and tatweel only.

    Punctuation and digits within the Arabic Unicode blocks still delimit
    words. The caller's Latin tokens, persisted text and evidence semantics
    are not changed. There is no morphological analysis or translation.
    """
    tokens = []
    for match in _ARABIC_LEXICAL_RUN_RE.finditer(normalized_text):
        word = []
        for char in match.group():
            category = unicodedata.category(char)[0]
            if category == "M" or char == "\u0640":
                continue
            if category == "L":
                word.append(char)
            elif word:
                tokens.append("".join(word))
                word.clear()
        if word:
            tokens.append("".join(word))
    return tokens

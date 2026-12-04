# -*- coding: utf-8 -*-
"""_textnorm (v10.6.0) — normalisation de texte partagée, résistante à l'évasion.

Corrige les failles d'audit C-02 et F-02 :
- Table unique de caractères invisibles (liste élargie : sélecteurs de variation,
  séparateurs mongols, tags, annotations, contrôles bidirectionnels...).
- Table unique de confusables (cyrillique + grec) partagée par guard et m10.
- ``compact()`` : variante dé-espacée du texte qui neutralise les évasions par
  séparateurs intra-mot ("v o y a n c e", "v-o-y-a-n-c-e", "v\u00a0o\u200byance").

Fonctions pures, déterministes, stdlib uniquement.
"""

import re
import unicodedata

# Caractères invisibles à supprimer avant toute analyse (audit C-02/F-02).
_ZW_CHARS = frozenset(
    "\u200b\u200c\u200d\u2060\u2061\u2062\u2063\u2064\ufeff\u00ad\u034f\u061c"
    "\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u206a\u206b\u206c\u206d\u206e\u206f"
    "\u180e\ufff9\ufffa\ufffb"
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
    # Extended Latin / IPA / Cyrillic-extended / Armenian lookalikes
    "ɑ": "a", "ɡ": "g", "ӏ": "l", "Ӏ": "l", "ԁ": "d", "ԛ": "q",
    "ԝ": "w", "ı": "i", "օ": "o",
})

_STRIP_AFFIX_RE = re.compile(r"[\W_]+")
_EXTRA_INVISIBLE = frozenset("\u2800\u3164\uffa0\u0640")


def strip_invisible(text: str) -> str:
    """Remove zero-width / invisible / bidi / Unicode Cf format characters."""
    return "".join(
        c for c in text
        if c not in _ZW_CHARS
        and c not in _EXTRA_INVISIBLE
        and unicodedata.category(c) != "Cf"
    )


def _base_normalize(text: str) -> str:
    """De-confuse, NFKD-fold, de-accent, lowercase, collapse whitespace."""
    text = strip_invisible(text).translate(_CONFUSABLE_MAP)
    nfkd = unicodedata.normalize("NFKD", text.lower())
    stripped = "".join(c for c in nfkd if not unicodedata.combining(c) and unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", stripped).strip()


_COMPACT_CACHE: "dict[str, str]" = {}
_COMPACT_CACHE_MAX = 4096
_SEP_INNER_RE = re.compile(r"[-_/~+|=@#$%^&\\<>`\u2010-\u2015.*\u2022\u00b7\u2027,;:!?\u2026\u00ab\u00bb()\"']+")


def compact(text: str) -> str:
    """Variante dé-espacée par tokens (audit C-02).

    Fusionne les segments amorcés par des lettres seules ("v o y a n t e",
    "v-o-y-a-n-c-e", "m a y s i r") en mots réels, en tolérant un token de 2
    lettres au milieu d'un run ("v oy a n c e"). Les tokens longs restent séparés
    par des espaces pour que la recherche de termes reste consciente des
    frontières ("crypto" ne matchera jamais dans "cryptographie") et qu'un mot
    français légitime de 2 lettres ("la") ne soit jamais collé à l'évasion.
    """
    cached = _COMPACT_CACHE.get(text)
    if cached is not None:
        return cached
    t = _base_normalize(text)
    # Les élisions sont collées d'abord ("c'est" -> "cest") pour qu'une lettre
    # isolée d'élision ne s'accole jamais au run d'évasion ("voyancec").
    t = re.sub(r"[\u2019\u02bc']", "", t)
    t = _SEP_INNER_RE.sub(" ", t)
    tokens = t.split()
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
            out.append("".join(seg) if singles >= 3 else " ".join(seg))
        else:
            out.append(tokens[i])
            i += 1
    result = " ".join(out)
    if len(_COMPACT_CACHE) >= _COMPACT_CACHE_MAX:
        _COMPACT_CACHE.clear()
    _COMPACT_CACHE[text] = result
    return result


def normalize(text: str) -> str:
    """Normalisation canonique (identique à l'ancienne guard._normalize)."""
    return _base_normalize(text)


_COMPACT_TOKEN_SUFFIXES_DEFAULT = frozenset({
    "", "s", "e", "es", "er", "ee", "ees", "ie", "ies", "ique", "iques", "ite", "ites",
})


def term_in_compact(term_norm: str, text: str, suffixes=None) -> bool:
    """Recherche token-aware d'un terme dans la variante dé-espacée (audit C-02).

    Le terme doit correspondre à un token entier du compact (égalité, ou préfixe
    suivi d'un suffixe morphologique court) : "voyant" matche "v o y a n t e",
    mais "crypto" ne matche jamais "cryptographie". Filet additionnel : les
    termes multi-mots longs ("l aide du saint") sont comparés dé-espacés sur la
    concaténation des tokens, uniquement sur entrée évasive.
    """
    suffix_set = suffixes or _COMPACT_TOKEN_SUFFIXES_DEFAULT
    toks = compact(text).split()
    for tok in toks:
        if tok == term_norm or (
            tok.startswith(term_norm) and tok[len(term_norm):] in suffix_set
        ):
            return True
    squashed = term_norm.replace(" ", "").replace("'", "").replace("-", "")
    if len(squashed) >= 4 and squashed in "".join(toks):
        return True
    return False


def ensure_str(value) -> str:
    """Coercition défensive (audit H-04) : None -> '', str -> tel quel, sinon str()."""
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    return str(value)

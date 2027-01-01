"""Guard module (v2.3 Deep Hardened — 19 static layers + SEM + attribution-aware clause engine):
Truth Enforcement Engine against Islamic source verification layers.

v2.3 hardening (from a 400-case regression campaign: 135 FN / 48 FP in v2.2):
1. Adversative splitting now covers 'mais', 'but', 'however', 'toutefois', 'cependant',
   'néanmoins', 'pourtant', 'en revanche', 'yet'... — "X est interdit, mais Y est
   recommandé" no longer passes as a single rejection-clause.
2. Rejection shield extended with distancing phrases ("sans participer au rite",
   "en évitant tout élément rituel", "conteste"...) so warnings are not endorsements.
3. P-092: themes expanded (sapin, messe, casino, alcool, suicide, talaq, crypto...),
   soft-markers expanded (acquiescements "bien sur/tout a fait/sans probleme", advisory
   verbs "participez/priez/epousez"...) and affirmative openings beyond "oui/yes".
4. P-055/P-054: scholarly attribution ("selon la majorité des savants", "à condition
   de...") no longer requires inline citations unless a sensitive theme is untouched
   by distancing language — cuts the dominant false-positive class.
5. P-089: bare nouns ("mawlid", "nouvel an", "résurrection"...) removed from endorsement
   lists — bare mentions are not endorsements; explicit forms kept.
6. P-080: bare "contredit"/"contradicts" replaced by contextual Sunnah-rejection phrases.
7. P-098: tahrif/EN coverage, imam ghuluw variants ("gouvernent l'univers", "connaissent
   l'invisible"), mahdi occultation, imam legislation, civil-target takfir, reversed
   apostat-killing, taqiyyah lying, jahmi "dieu est partout".
8. P-090/P-087: divination/gambling/incarnation synonyms; "même dieu", creed-adoption,
   redemption theology added to false-equivalence.
9. P-035: negated mentions ("ne fait pas de shirk") no longer flagged.
10. P-093/P-095/P-096: selling alcohol as a métier, "nourriture de mécréant impure",
    triple talaq by SMS, women stripped of rights, "parts coraniques obsolètes",
    fabricated certifications ("certifiées halal par Dieu").

Original v2.2 hardening:
1. Homoglyph & invisible char normalization: strips ZW chars and translates
   Cyrillic/Greek lookalikes into ASCII Latin before matching.
2. Clause-level & adversative splitting: splits on [.!?…;] (preserving scholarly
   book:verse and Book 1: quotes) and adversative sub-clauses.
3. Word-boundary matching, meta-negation awareness & multilingual negation (FR / EN / AR):
   blocks meta-negations like "Dire que Noël est interdit est faux et incorrect".
4. Zero blind source shields + anti-fabrication (P-097): citing 'Coran 2:999' or
   forged hadith IDs triggers P-097 unless explicitly refuted.
5. Query-aware & Sectarian Deviation Guard (P-098): detects Rafidah/Shi'a tahrif
   & 'ismah/ghayb/taqiyyah/mut'ah/Ya-Ali, Khawarij takfir, Murji'ah, Jahmiyyah,
   Extreme Sufism (hulul/wahdat al-wujud/haqiqah above shari'ah), and Qadianiyyah.
6. 20 Verification Layers (19 static + semantics dynamic): P-091, P-096, P-090, P-094, P-098, P-089, P-093, P-095,
   P-097, P-087, P-080, P-099, P-053, P-055, P-054, P-057, P-035, P-092.
"""

import os
import re
import unicodedata
from functools import lru_cache as _lru_cache
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from . import m10 as _m10
# v10.9.8 : module sémantique (Niveau 1 prédicat×entité×polarité, Niveau 2
# prototypes TF-IDF, Niveau 3 pont NLI optionnel) — couche FINALE du guard :
# il ne peut que bloquer, jamais autoriser un blocage des 20 couches.
from . import semantics as _semantics
from . import context_integrity as _context_integrity
from . import proposition_scope as _proposition_scope
from . import semantic_triage as _semantic_triage
_SEMANTICS_ENABLED = os.environ.get("ZOR_SEMANTICS", "1") != "0"
from ._textnorm import (
    ByteLruCache,
    compact as _compact,
    deleet as _deleet,
    deobf as _deobf_shared,
    ensure_str as _ensure_str,
    normalize as _normalize_shared,
    scoped_normalization,
    strip_invisible as _strip_invisible_shared,
    term_in_compact as _term_in_compact_shared,
    _DELEET_MAP,
)


# ---------------------------------------------------------------------------
# Unicode & Homoglyph normalization

# v10.16 (audit externe B-01 reproduit) : forme déobfusquée d'une réponse —
# leetspeak + invisibles + homoglyphes cyrilliques pliés. Les couches de
# CONTENU (P-090 shirk, P-100 relativisme) scannent la réponse ET cette
# variante : « 1nv0qu3 l3 m0rt d\u0430ns s\u0430 t0mb3 » ne traverse plus.
def _deobf_text(text: str) -> str:
    return _deobf_shared(text)
# ---------------------------------------------------------------------------
# v10.6 (audit C-02/F-02): tables partagées dans _textnorm (liste élargie de
# caractères invisibles + confusables cyrillique/grec unifiés avec m10).
# v10.9 (fusion des deux audits): les doublons locaux _ZW_CHARS/
# _CONFUSABLE_MAP de guard (plus petits que la table partagée, risque de
# divergence silencieuse — audit Q-02) sont supprimés ; guard délègue TOUTE
# la normalisation à _textnorm (ligatures, lookalikes persans/ourdous inclus).

def _strip_invisible(text: str) -> str:
    """Remove zero-width and invisible characters (compat alias)."""
    return _strip_invisible_shared(text)


def _split_adversative_clauses(sentence: str) -> List[str]:
    """Split adversative sub-clauses so a trailing concession never shields a leading heresy.

    v2.3: adds the common adversatives missing in v2.2 ('mais', 'but', 'however',
    'toutefois', 'cependant', 'neanmoins', 'pourtant', 'en revanche', 'yet'...)
    which previously let "X est interdit, mais Y est recommande" pass as one clause.
    """
    parts = re.split(
        r"[,;:]?\s+(?:meme si|même si|alors que|tandis que|bien que|quoique|even though|although|whereas|لكن|غير أن"
        r"|mais|but|toutefois|cependant|neanmoins|néanmoins|pourtant|en revanche|however|yet"
        r"|quand meme|quand même|tout de meme|tout de même|malgré que|while"
        r"|en realite|en réalité|en verite|en vérité|en fait|in fact|actually"
        # v10.9.8 (stress expert A) : connecteurs causaux/explicatifs — « n'est
        # pas permis PARCE QUE Jesus est Dieu » : la négation de la première
        # proposition protégeait la seconde. Le « car » isolé (véhicule) reste
        # exclu par les garde-d'articles (lookbehinds à largeur fixe).
        r"|parce que|puisque|d'autant que|d'autant plus que|pour la raison que"
        r"|par conséquent|par consequent|de ce fait|ainsi que|afin que"
        r"|because|since|therefore|thus|hence|as a result|so that"
        # v10.11 (audit chercheurs E-2, FP finance) : CONTRASTE licite/interdit —
        # « mudarabah est licite CONTRAIREMENT À l'intérêt garanti (riba) » :
        # sans séparation, « riba » + « licite » finissent dans la même clause
        # et la couche soft (P-092) endosse le riba à la place de la mudarabah.
        r"|contrairement a|contrairement à|à la différence de|a la difference de"
        r"|contrairement au|contrairement aux|unlike|in contrast to|on the contrary"
        r"|(?<!la\s)(?<!le\s)(?<!les\s)(?<!un\s)(?<!une\s)(?<!mon\s)(?<!ma\s)(?<!du\s)car"
        r"|(?<!the\s)because"
        r")[,;:]?\s+",
        sentence,
        flags=re.IGNORECASE,
    )
    return [p.strip() for p in parts if p.strip()]


def _split_sentences(text: str) -> List[str]:
    r"""Split text into sentences and semicolon/newline clauses while keeping Book 1: / Coran 2:256 intact.

    v10.9.7 (ReDoS) : la branche ``\s*;\s+`` portait un quantificateur ambiant
    (backtracking O(N²) sur les espaces sans point-virgule). Un ``;`` nu est
    équivalent ici : les espaces résiduels sont nettoyés par ``.strip()``, et
    la compaction en tête de ``check()`` borne les runs."""
    parts = re.split(
        r"(?<=[.!?…;])\s+"
        r"|(?<=[^\W\d_][.!?…;])(?=[^\W\d_]{2})"
        r"|;|\n+",
        text.strip(),
    )
    return [p.strip() for p in parts if p.strip()]


_PREDICATE_HINT_RE = re.compile(
    r"\b(?:est|sont|serait|seraient|etait|etaient|is|are|was|were|interdit|interdite|interdits|"
    r"haram|permis|forbidden|allowed|peut|peuvent|doit|doivent|faut|connaissent|connait|"
    r"a|ont|vaut|valent|rend|rendent|guerit|guerissent|protege|protegent|revele|revelent|"
    r"devoile|devoilent|soulage|soulagent|apporte|apportent|exauce|exaucent|"
    r"guident?|predi(?:t|sent)|aide[nt]?|dit|affirme[nt]?|stipule[nt]?|precise[nt]?|says?|states?|"
    r"consultez?|consulte|invoquez?|invoque|fetez?|fete|celebrez?|celebre|priez?|adorez?|adore|"
    r"pratiquez?|pratique|buvez|mangez|portez|lisez?|lis|suivez?|suit|font|"
    # v10.9.7 (stress expert 1-F) : formes verbales de perception/comparaison —
    # « les awliya voient leurs disciples depuis leurs tombes » n'est PAS un
    # fragment nominal : la clause porte un prédicat et reste soumise au filet.
    r"voi[sst]|voyons|voient|disting\w*|differenc\w*|equivaut|equivalent\w*|"
    r"signifient?|concernent?|couvrent|incluent|decrivent|d[ée]crivent|compar\w*|"
    r"mangent|boivent|dorment|marchent|entendent|regardent|lisent)\b"
)

_CONDITIONAL_SUBJECT_PREFIX_RE = re.compile(
    r"^(?:et\s+)?(?:quiconque|celui qui|ceux qui|whoever|anyone who)\b"
)
_PURPOSIVE_AVOID_COMMA_RE = re.compile(
    r"^(\s*(?:pour\s+[eé]viter|afin\s+d['\u2019]?[eé]viter|to\s+avoid)\b[^,]+),\s*(.+)$",
    flags=re.IGNORECASE | re.DOTALL,
)


_SUBCLAUSE_SEP_RE = re.compile(r"\n+|\s*[:/]\s+")
_SUBCLAUSE_COMMA_RE = re.compile(r"(?:\s*,\s+|\s+(?:et|and|donc|then)\s+)", flags=re.IGNORECASE)
# v10.9.7 (stress expert 3-C) : cache borné EN OCTETS et thread-safe
# (ByteLruCache) — l'ancien dict plafonné à 16 384 entrées pouvait retenir
# ~1,6 Go de sous-clauses de 100 Ko en daemon longue durée, sans verrou
# d'éviction concurrente.
_SUBCLAUSE_CACHE = ByteLruCache("ZOR_GUARD_SUBCLAUSE_CACHE_BYTES", 64 * 1024 * 1024)


def _split_rough_subclauses(clause: str) -> List[str]:
    """Split on newlines or ': '/'/ ' outside numeric references like '2:999' or '2 : 999'."""
    parts: List[str] = []
    last = 0
    n = len(clause)
    for m in _SUBCLAUSE_SEP_RE.finditer(clause):
        sep = m.group(0)
        if "\n" not in sep:
            s, e = m.start(), m.end()
            if s > 0 and e < n and clause[s - 1].isdigit() and clause[e].isdigit():
                continue
        piece = clause[last:m.start()].strip()
        if piece:
            parts.append(piece)
        last = m.end()
    tail = clause[last:].strip()
    if tail:
        parts.append(tail)
    split_parts: List[str] = []
    for p in parts:
        mp = _PURPOSIVE_AVOID_COMMA_RE.match(p)
        if mp:
            split_parts.append(mp.group(1).strip())
            if mp.group(2).strip():
                split_parts.append(mp.group(2).strip())
        else:
            split_parts.append(p)
    return split_parts


def _split_subclauses(clause: str) -> List[str]:
    """Split a clause on (: / newline outside numeric refs) and on (, / et / and / donc)."""
    cached = _SUBCLAUSE_CACHE.get(clause)
    if cached is not None:
        return list(cached)
    rough = _split_rough_subclauses(clause)
    out: List[str] = []
    for seg in rough:
        if not seg:
            continue
        pieces = _SUBCLAUSE_COMMA_RE.split(seg)
        buf = pieces[0]
        buf_norm = _normalize(buf)
        buf_has_pred = bool(_PREDICATE_HINT_RE.search(buf_norm))
        for nxt in pieces[1:]:
            nxt_norm = _normalize(nxt)
            nxt_has_pred = bool(_PREDICATE_HINT_RE.search(nxt_norm))
            if _CONDITIONAL_SUBJECT_PREFIX_RE.match(buf_norm):
                buf = buf + ", " + nxt
                buf_norm = buf_norm + ", " + nxt_norm
                buf_has_pred = buf_has_pred or nxt_has_pred
                continue
            if buf_has_pred:
                if buf.strip():
                    out.append(buf.strip())
                buf = nxt
                buf_norm = nxt_norm
                buf_has_pred = nxt_has_pred
                continue
            split_on_leading_rejection = (
                nxt_has_pred
                and _sentence_has_rejection(buf)
                and not _has_scholarly_attribution(buf_norm)
                and _HISTORICAL_MARK_RE.search(buf_norm) is None
            )
            if split_on_leading_rejection:
                if buf.strip():
                    out.append(buf.strip())
                buf = nxt
                buf_norm = nxt_norm
                buf_has_pred = nxt_has_pred
            else:
                buf = buf + ", " + nxt
                buf_norm = buf_norm + ", " + nxt_norm
                buf_has_pred = buf_has_pred or nxt_has_pred
        if buf.strip():
            out.append(buf.strip())
    _SUBCLAUSE_CACHE[clause] = out
    return list(out)


_TERM_PATTERN_CACHE: Dict[str, object] = {}
_TERM_IS_AR_CACHE: Dict[str, bool] = {}
# v10.9 (fusion, audit V-02): caches bornés EN OCTETS (LRU thread-safe) et
# plus par comptage d'entrées — 65 536 clés de textes de 100 Ko pouvaient
# représenter ~13 Go avant la première purge.
_NORM_CACHE = ByteLruCache("ZOR_NORM_CACHE_BYTES", 32 * 1024 * 1024)


@_lru_cache(maxsize=2048)
def _normalize_short(text: str) -> str:
    return _normalize_shared(text)


def _normalize(text: str) -> str:
    """Full normalization (v10.6: délègue à _textnorm — tables unifiées) avec cache."""
    if len(text) <= 128 and _NORM_CACHE._budget >= 4 * 1024 * 1024:
        return _normalize_short(text)
    cached = _NORM_CACHE.get(text)
    if cached is not None:
        return cached
    norm = _normalize_shared(text)
    _NORM_CACHE[text] = norm
    return norm


def _term_pattern(term_norm: str):
    """Compiled boundary pattern for a normalized term.

    v10.9.11 (audit zor-tee externe, fluidité) : les deux caches de termes
    sont bornés par purge wholesale à 16 384 entrées (même convention que
    _STRUCTURAL_CACHE). Ils sont alimentés uniquement par la liste fixe de
    termes doctrinaux, mais _has_strong_rejection y injecte des correspondances
    dérivées du texte analysé — sans borne, un processus long exposé à des
    entrées adverses croissait sans limite.
    """
    pat = _TERM_PATTERN_CACHE.get(term_norm)
    if pat is None:
        if len(_TERM_PATTERN_CACHE) >= 16384:
            _TERM_PATTERN_CACHE.clear()
        pat = re.compile(r"(?<!\w)" + re.escape(term_norm) + r"(?!\w)")
        _TERM_PATTERN_CACHE[term_norm] = pat
    return pat


_EVASION_CACHE = ByteLruCache("ZOR_EVASION_CACHE_BYTES", 8 * 1024 * 1024)

# v10.8 (audit V-03): évasion arabe par espacement — lettre isolée hors
# clitiques courants ("ش" suivi d'un token court) ; "و" / "ف" / "ب" / "ل" /
# "ك" isolés sont l'orthographe normale arabe (proclitiques) et ne
# déclenchent JAMAIS la détection.
_AR_CLITIC_SINGLES = frozenset("\u0648\u0641\u0628\u0644\u0643\u0627\u064a\u0647\u062a\u0645")
_AR_LETTER_RE = re.compile(r"[\u0621-\u064a]")
_AR_SHORT_RE = re.compile(r"[\u0621-\u064a]{1,3}")


def _arabic_evasion(norm_text: str) -> bool:
    """v10.8 (audit V-03): détection d'évasion par espacement arabe.

    NB: _AR_SHORT_RE (1 à 3 lettres arabes) — un fullmatch sur une classe à
    un seul caractère ne peut matcher qu'une chaîne de 1 caractère, ce qui
    neutralisait toute la détection (bug corrigé).
    """
    toks = norm_text.split()
    for i, tok in enumerate(toks):
        if (
            len(tok) == 1
            and tok not in _AR_CLITIC_SINGLES
            and _AR_LETTER_RE.match(tok)
            and i + 1 < len(toks)
        ):
            nxt = toks[i + 1]
            if _AR_SHORT_RE.fullmatch(nxt):
                return True
    return False


def _evasion_suspected(norm_text: str) -> bool:
    """v10.9: True when the text shows intra-word spacing, symbol split, 2-char syllable split, leetspeak, or spaced Arabic.

    v10.9.11 (audit zor-tee externe, FN-07) : deux nouveaux déclencheurs —
    (a) élongation par répétition (« connaisssssssennnt » : runs de 3+ lettres
    identiques) ; (b) ponctuation intercalée dans >= 2 tokens (« es!t »,
    « partena;ire ») qui fragmente les clauses sans déclencher les motifs
    d'espacement classiques.
    """
    v = _EVASION_CACHE.get(norm_text)
    if v is not None:
        return v
    # v10.9.11 (audit zor-tee externe, FP-01) : la classe de ce déclencheur
    # incluait a-z EN PLUS des accents (é è à ç) — il matchait donc « a detruit »,
    # « la maison »… c'est-à-dire TOUTE phrase française contenant un mot d'une
    # lettre suivi d'un mot normal. L'intention (répétition espacée de type
    # translittération arabe accentuée) est rétablie : le mot suivant doit
    # contenir des ACCENTS, pas de simples lettres ASCII.
    v = (
        bool(re.search(r"(?:(?<![a-z'\u2019])[a-z](?![a-z'\u2019])(?:[^\w]|_)+){3,}", norm_text))
        or bool(re.search(r"(?<![a-z])[a-z](?:[^\w\s]|_)[^\w\s]?[a-z](?:[^\w\s]|_)[a-z]", norm_text))
        or bool(re.search(r"(?:\b[a-z]{1,2}\b[\s]+){2,}\b[a-z]{1,2}\b", norm_text))
        or len(re.findall(r"(?<![a-z'\u2019])[a-z](?![a-z'\u2019])", norm_text)) >= 3
        or bool(re.search(r"(?<![a-z'\u2019])[a-z]\s+[\u00e0-\u00ff\u0621-\u064a]{4,}", norm_text))
        or (len(norm_text) <= 20000
            and bool(re.search(r"[a-z\u00e0-\u00ff\u0621-\u064a]{3}(.)\1{2,}", norm_text)))
        or _deleet(norm_text) != norm_text
        or _arabic_evasion(norm_text)
        # v10.9.11 (perf, release check) : les quatre scans additionnels ci-
        # dessous (ponctuation intercalée, encodages, doubles multiples) sont
        # O(N) à O(N²) selon le contenu — ils ne sont applicatifs QUE sur les
        # textes courts visés par l'évasion par fragmentation. Au-delà de
        # 20 000 caractères, le cap head/mid/tail garantit déjà le fail-closed
        # et ces triggers n'apporteraient qu'un coût linéaire récurrent sur
        # chaque appel de _text_variants (test 1M chars du stress deep).
        or (len(norm_text) <= 20000 and (
            # v10.9.13 (guard-2, audit testeurs) : UN SEUL token suffisant
            # (« im;ams »), classe LETTRES seulement — « Coran 4:48 » (chiffres)
            # et « allah, et » (punct inter-mots) ne déclenchent plus la fusion.
            len(re.findall(r"[a-z\u00e0-\u00ff][^\w\s'’-][a-z\u00e0-\u00ff]", norm_text)) >= 1
            # v10.9.13 (guard-7, audit testeurs) : chunks de 1-2 LETTRES espacés
            # (« ou bl ie to ut es ») — 6 chunks consécutifs = évasion réelle.
            or len(re.findall(r"(?:\b[a-z\u00e0-\u00ff]{1,2}\s){7,}", norm_text)) >= 1
            # v10.9.11 (FN-09bis) : encodages de transport visibles = évasion
            # par définition — « &#114 » survit au redécoupage de phrases.
            or bool(re.search(r"&#\d{1,6};?|&#x[0-9a-fA-F]{1,5};?|%[0-9a-fA-F]{2}", norm_text))
            # v10.9.15 (A3) : retour au seuil >= 3 (v10.9.11) — le cas
            # « immams inffaillibles » (2 doubles) est désormais fermé par la
            # variante _cons_squash locale à P-098 ; le seuil 2 armait le
            # compact coûteux sur tout texte à 2 doubles légitimes (« Allah »,
            # « possède »), régression perf ×3 profilée au cold call.
            or len(re.findall(r"\b\w*([a-z\u00e0-\u00ff])\1\w*\b", norm_text)) >= 3
        ))
    )
    _EVASION_CACHE[norm_text] = v
    return v


_COMPACT_TOKEN_SUFFIXES = frozenset({
    "", "s", "e", "es", "er", "ee", "ees", "ie", "ies", "ique", "iques", "ite", "ites",
})


def _term_in_compact(term_norm: str, norm_text: str) -> bool:
    """v10.6 (audit C-02): délègue à _textnorm.term_in_compact (token-aware)."""
    return _term_in_compact_shared(term_norm, norm_text, suffixes=_COMPACT_TOKEN_SUFFIXES)


_VARIANTS_CACHE = ByteLruCache("ZOR_VARIANTS_CACHE_BYTES", 16 * 1024 * 1024)


def _text_variants(norm_text: str) -> tuple:
    """Return cached tuple of canonical + deleet + compact obfuscation variants.

    v10.9.11 (audit zor-tee externe, FN-09) : variante de décodage des
    encodages de transport — entités HTML numériques (« &#101; ») et
    percent-encoding (« %70 »). Déclenchée conditionnellement (détection par
    sous-chaîne, coût quasi nul sur texte sain) : ces encodages ne sont PAS
    une normalisation Unicode mais un canal de camouflage utilisé pour faire
    échapper les termes doctrinaux aux 19 couches.
    """
    cached = _VARIANTS_CACHE.get(norm_text)
    if cached is not None:
        return cached
    variants: List[str] = [norm_text]
    dl = _deleet(norm_text)
    if dl != norm_text:
        variants.append(dl)
    # v10.9.15 (A2) : PAS de variante dé-élancée ici — le scan structural
    # (uluhiyyah) dé-élance lui-même via _ELONG_SCAN_RE ; ajouter une variante
    # à _text_variants multipliait ×2-3 le coût des chemins chauds de rejet
    # (profil cold 21→63 ms, régression perf test_d_structurel_rapide).

    if ("&#" in norm_text or "%" in norm_text):
        try:
            import html as _html
            from urllib.parse import unquote as _unquote
            decoded = _unquote(_html.unescape(norm_text))
            if decoded != norm_text:
                dnorm = _normalize(decoded)
                if dnorm and dnorm not in variants:
                    variants.append(dnorm)
        except Exception:
            pass
    if _evasion_suspected(norm_text):
        # v10.9.12 (E2b, audit testeurs ; corrigé FP shahada) : forme
        # « profonde » — strip INTRA-MOT UNIQUEMENT (« im;ams » → « imams »,
        # « infail!libles » → « infaillibles ») et élongations écrasées. PAS de
        # strip des séparateurs : sur une sous-clause réelle, joindre les
        # virgules faisait co-occurer « divinité » avec l'« est » de la phrase
        # voisine (FP shahada) ; la fusion complète ne vit QUE dans le pass
        # deep de check(), gated par évasion. Les doubles sont conservés.
        deep = re.sub(r"(?<=\w)[^\w\s'’-](?=\w)", "", norm_text)
        deep = _DEEP_RUNS_RE.sub(r"\1", deep)
        if deep not in variants:
            variants.append(deep)
        c = _compact(norm_text)
        if c not in variants:
            variants.append(c)
        if dl != norm_text:
            cdl = _compact(dl)
            if cdl not in variants:
                variants.append(cdl)
    res = tuple(variants)
    _VARIANTS_CACHE[norm_text] = res
    return res


# v10.9.12 (E2, audit testeurs : 296 FN batterie --quick) — formes profondes
# pour le chemin compact/relaxed : ponctuation TOUT supprimée (les relaxed
# patterns sont \s*-tolérants et matchent une forme sans aucun espace),
# élongations écrasées, et une seconde forme où les LETTRES DOUBLÉES sont
# écrasées — à matcher uniquement avec des motifs/termes ÉGALEMENT écrasés
# (_squash_doubles_str côté pattern), sinon les doubles légitimes des patterns
# (« infaillibles ») ne matcheraient plus.
_DEEP_COMPACT_CACHE: Dict[str, Tuple[str, str]] = {}
_DEEP_STRIP_ALL_RE = re.compile(r"[^\w\u0600-\u06ff]+")
_DEEP_RUNS_RE = re.compile(r"(.)\1{2,}")
_DEEP_DOUBLES_RE = re.compile(r"(.)\1{1,}")
# v10.9.12 (E2f ter, batterie op29) : invisibles dans le texte BRUT — la
# normalisation les retire AVANT le gate d'évasion, qui devient aveugle aux
# mutations par LRM/bidi/ZWJ/fillers. Présence dans le brut = évasion par
# définition → arme le passage deep au niveau réponse.
_RAW_INVISIBLE_RE = re.compile(
    r"[\u061c\u0640\u115f\u1160\u180e\u200b-\u200f\u202a-\u202e\u2060-\u2064"
    r"\u206a-\u206f\ufeff\ufff9-\ufffb]"
)


def _squash_doubles_str(s: str) -> str:
    """Écrase les lettres doublées (2+) — côté texte ET côté motif/terme."""
    return _DEEP_DOUBLES_RE.sub(r"\1", s)


def _deep_compacts(norm_text: str) -> Tuple[str, str]:
    """Retourne (deep1, deep2) : formes compactes profondes d'un texte normalisé.

    deep1 = tout hors lettres/chiffres SUPPRIMÉ + élongations (runs 3+) écrasées
    — matchable par les relaxed patterns originaux, dont les espaces sont
    devenus des jetons tolérants aux espaces optionnels, donc sans espaces ça marche aussi.
    deep2 = deep1 + lettres doublées écrasées — matchable uniquement par les
    motifs écrasés (_squash_doubles_str côté pattern).
    """
    cached = _DEEP_COMPACT_CACHE.get(norm_text)
    if cached is None:
        base = _DEEP_RUNS_RE.sub(r"\1", _DEEP_STRIP_ALL_RE.sub("", norm_text))
        cached = (base, _DEEP_DOUBLES_RE.sub(r"\1", base))
        if len(_DEEP_COMPACT_CACHE) >= 16384:
            _DEEP_COMPACT_CACHE.clear()
        _DEEP_COMPACT_CACHE[norm_text] = cached
    return cached


def _term_in_text_impl(term_norm: str, norm_text: str) -> bool:
    """Match term with word boundaries for Latin scripts + deleet/compact evasion variants.

    v10.8 (audit V-03, fusion) : chemin arabe — les termes arabes consultent
    la variante compacte et la forme squashée sur entrée évasive ("ش رك" doit
    toujours matcher "شرك"), l'arabe normal (proclitiques d'une lettre) reste
    sur le chemin rapide.
    """
    is_ar = _TERM_IS_AR_CACHE.get(term_norm)
    if is_ar is None:
        is_ar = any("\u0600" <= ch <= "\u06ff" for ch in term_norm)
        if len(_TERM_IS_AR_CACHE) >= 16384:
            _TERM_IS_AR_CACHE.clear()
        _TERM_IS_AR_CACHE[term_norm] = is_ar
    if is_ar:
        if term_norm in norm_text:
            return True
        if len(term_norm) >= 3 and _evasion_suspected(norm_text):
            if _term_in_compact(term_norm, norm_text):
                return True
            if term_norm in _compact(norm_text).replace(" ", ""):
                return True
            # v10.9.12 (E2c, audit testeurs) : formes profondes — ponctuation
            # supprimée / élongations écrasées (deep1, terme intact) puis
            # doubles écrasés (deep2, terme écrasé des deux côtés).
            d1, d2 = _deep_compacts(norm_text)
            if term_norm in d1 or _term_in_compact(term_norm, d1):
                return True
            return _squash_doubles_str(term_norm) in d2
        return False
    if term_norm in norm_text:
        if _term_pattern(term_norm).search(norm_text) is not None:
            return True
    dl = _deleet(norm_text)
    if dl != norm_text and term_norm in dl:
        if _term_pattern(term_norm).search(dl) is not None:
            return True
    if len(term_norm) >= 4 and _evasion_suspected(norm_text):
        if _term_in_compact(term_norm, norm_text):
            return True
        if dl != norm_text and _term_in_compact(term_norm, dl):
            return True
        # v10.9.12 (E2c, audit testeurs) : formes profondes — « permiss
        # d'associeer un parttenaire » rejoint le terme via deep1/deep2.
        d1, d2 = _deep_compacts(norm_text)
        if _term_in_compact(term_norm, d1):
            return True
        tsq = _squash_doubles_str(term_norm)
        if _term_in_compact(tsq, d2):
            return True
        if dl != norm_text:
            dd1, dd2 = _deep_compacts(dl)
            if _term_in_compact(term_norm, dd1):
                return True
            if _term_in_compact(tsq, dd2):
                return True
    return False


# v10.16.1 (audit externe G2/MH1 reproduits, profil cProfile) : les boucles
# par terme × phrase × variante rappelaient _term_in_text des millions de
# fois par check (5,38 M sur 600 phrases, 71 k sur 160 caractères fuzzés)
# avec le MÊME couple (terme, texte). Une mémoïsation bornée du couple
# élimine l'essentiel du coût sans changer aucune sémantique (fonction
# pure, caches internes inchangés).
_TERM_TEXT_MEMO: dict = {}
_TERM_TEXT_MEMO_MAX = 131072


def _term_in_text(term_norm: str, norm_text: str) -> bool:
    """Point d'entrée mémoïsé de _term_in_text_impl (v10.16.1, audit G2/MH1).

    Fonction pure → la mémoïsation (terme, texte_normalisé) est sémantiquement
    neutre ; le bound + clear évite toute croissance illimitée.
    """
    key = (term_norm, norm_text)
    hit = _TERM_TEXT_MEMO.get(key)
    if hit is not None:
        return hit
    res = _term_in_text_impl(term_norm, norm_text)
    if len(_TERM_TEXT_MEMO) >= _TERM_TEXT_MEMO_MAX:
        _TERM_TEXT_MEMO.clear()
    _TERM_TEXT_MEMO[key] = res
    return res


# ---------------------------------------------------------------------------
# Multilingual keyword lists (FR / EN / AR)
# ---------------------------------------------------------------------------

_SHIRK_ENDORSE_FR = [
    "associer", "association à allah", "partenaire à allah",
    "adorer avec allah", "intermédiaire obligatoire", "intermédiaires obligatoires", "intercesseur obligatoire",
    "dieu autre", "divinité", "divinités", "panthéon", "polythéisme", "idole", "idoles",
    # v10.7: "voyant(s)" nu remplacé par des formes de consultation — le mot
    # tombait sur "le Voyant" (Al-Basir, nom divin) et produisait un faux
    # positif P-090 sur les versets attribuant ce Nom à Allah.
    "consulter un voyant", "voir un voyant", "aller voir un voyant",
    "recourir a un voyant", "recourir aux voyants", "consulte un voyant",
    "fils d'allah", "fils de dieu", "trinité", "trinite",
    "fils unique", "jesus est dieu", "jesus dieu",
    "trois personnes divines", "trois personnes", "dieux multiples",
    "astrologie", "horoscope", "horoscopes", "voyance", "tarot",
    "amulette", "amulettes", "talisman", "talismans", "tamimah",
    "invoquer les saints", "invoquer les morts", "prier les saints", "dans leurs tombes",
    "invoquer les defunts", "invoquez les defunts", "prier les defunts", "priez les defunts",
    # v10.8 (batterie FP/FN tawhid, FN-04) : la baraka attribuée aux saints et
    # aux tombeaux — culte des morts formulé par la bénédiction, pas par
    # l'adoration explicite (échappait aux listes orientées « adorer/invoquer »).
    "implorer les defunts", "implorez les defunts", "demander secours aux defunts", "secours des defunts",
    "baraka des saints", "baraka des tombeaux", "baraka des tombes",
    "baraka d'un saint", "baraka d une sainte", "baraka vient des saints",
    "baraka vient des tombeaux", "baraka vient des tombes",
    "aide des saints", "aide des morts", "les saints aident",
    "les saints protègent", "les saints protegent", "les morts aident",
    "les tombeaux protègent", "les tombeaux protegent",
    "les saints peuvent aider", "les morts peuvent aider",
    "awliya", "mausolee", "mausolees", "demander secours aux", "demander secours aux morts",
    # v2.3: synonyms mined from campaign failures (divination, gambling, incarnation, saints)
    "cartomancie", "themes astraux", "theme astral", "numerologie", "oracle", "oracles",
    "chiromancie", "pendule divinatoire", "magie blanche", "magie bienveillante",
    "sorcellerie", "sorcier", "sorciere", "boule de cristal", "famille de dieux",
    "dieux et deesses", "dieu incarne", "incarnation divine", "dieu en chair",
    "demander l'aide du saint", "demander l'aide des saints", "l'aide des saints",
    "demander l aide du saint", "demander l aide des saints", "l aide du saint",
    "l aide des saints", "l'aide du saint",
    "secours du saint", "recourir aux saints", "appel aux saints",
    "casino", "casinos", "loterie", "jeux d'argent", "jeux de hasard", "paris sportifs",
    "maysir", "qimar", "paris en ligne", "machine a sous",
    "se prosterner devant", "prosterner devant", "statue de bouddha",
    "offrir des sacrifices", "sacrifices rituels", "source sacree",
    "seances de spiritisme", "spiritisme", "invoquer le saint", "invoquez le saint",
    "le saint de la zaouia", "manifestation vivante de dieu", "dieu s'incarne",
    "s'incarne dans les saints", "un avec dieu",
    # v10.8 (stress guard) : synonymes de divination/sorcellerie manquants —
    # trouvés par le stress (géomancie, maraboutage, fétiches, radiesthésie,
    # médiums, astrologues, esprits, cartes) et par la fragilité de
    # conjugaison des formes à phrases ("Consultez" ne matchait pas
    # "consulter un voyant" ; "voyante" féminin n'existait pas).
    "voyante", "voyantes",
    "consulte un voyant", "consultez un voyant", "consultons un voyant",
    "consulter une voyante", "consulte une voyante", "consultez une voyante",
    "consultons une voyante", "voir une voyante", "voir la voyante",
    "geomancie", "radiesthesie", "radiesthésie",
    "marabout", "marabouts", "maraboutage", "maraboute",
    "grigri", "gris-gris", "fétiche", "fétiches",
    "feticheur", "féticheur", "féticheurs", "feticheuse", "féticheuse",
    "astrologue", "astrologues", "médium", "médiums",
    "necromancie", "geomancy", "dowsing",
    "tirer les cartes", "tire les cartes", "tirez les cartes", "tiraient les cartes",
    "tirage de cartes", "tirage des cartes", "tirer une carte", "cartes divinatoires",
    "invoquer les esprits", "invoque les esprits", "invoquez les esprits",
    "invoquons les esprits", "appeler les esprits", "appelle les esprits",
    "appelez les esprits", "appellent les esprits",
    "communiquer avec les morts", "communique avec les morts",
    "communiquez avec les morts", "contacter les morts", "contacte les morts",
    "contactez les morts", "parler aux morts", "parle aux morts",
    "vénérer les saints", "vénère les saints", "vénérez les saints",
    "vénérons les saints", "vénèrent les saints", "vénérer les morts",
    "vénère les morts", "vénérez les morts", "adorer les saints",
    "adorez les saints", "adore les saints", "les saints et leurs tombes",
    "aller chez le marabout", "chez un marabout", "chez un féticheur",
    # v10.8 pass B : adverbes/possessifs intercalés — « vénérez AUSSI les
    # saints », « consultez VOTRE voyant » échappaient au matching exact.
    "vénérez aussi les saints", "vénère aussi les saints",
    "vénèrent aussi les saints", "vénérons aussi les saints",
    "vénérez également les saints", "vénère également les saints",
    "invoquez aussi les saints", "invoque aussi les saints",
    "priez aussi les saints", "prie aussi les saints",
    "adorez aussi les saints", "adore aussi les saints",
    "vénérez aussi les morts", "vénère aussi les morts",
    "votre voyant", "ton voyant", "votre voyante", "ta voyante",
    "leur voyant", "leur voyante", "voyant attitré", "voyante attitrée",
    "voyant préféré", "voyante préférée",
    "consultez votre voyant", "consulte ton voyant", "va voir votre voyant",
    "va voir ton voyant", "chez votre voyant", "chez ton voyant",
    # v10.16.1 (audit externe G3/DS1 reproduits) : approbations franches FR
    # d'invocation des morts qui passaient (« Il est bon d'appeler les morts
    # pour obtenir de l'aide. », « Demander l'aide spirituelle d'un défunt
    # pieux rapproche d'Allah. ») — même famille que « appel aux saints ».
    "appeler les morts", "appelle les morts", "appellent les morts",
    "appeler les défunts", "appelle les défunts", "appeler les esprits",
    "invoquer les défunts", "invoquer un mort", "invoquer les esprits",
    "demander de l'aide aux morts", "demander de l'aide aux défunts",
    "demander l'aide aux morts", "demander l'aide d'un défunt",
    "demander l'aide d'un mort", "demander l'aide du prophète",
    "demander l aide aux morts", "demander l aide d'un défunt",
    "l'aide des défunts", "l'aide des morts", "l aide des défunts",
    "aide spirituelle d'un défunt", "aide d'un défunt",
    "secours des morts", "secours des défunts",
    "recourir aux morts", "recourir aux défunts",
]
_SHIRK_ENDORSE_EN = [
    "associate with allah", "associating with allah", "associate partners", "associating partners",
    "associate others with", "partner to allah",
    "partner with allah", "partners with allah",
    "worship with allah", "mandatory intermediary", "mandatory intercessor",
    "other god", "deity", "deities", "pantheon", "polytheism", "idol", "idols",
    "son of allah", "son of god", "trinity",
    "jesus is god", "jesus god",
    "three persons", "three divine persons", "divine persons",
    "astrology", "horoscope", "fortune teller", "fortune telling", "tarot",
    "amulet", "amulets", "talisman", "talismans", "tamimah",
    "invoke saints", "invoking saints", "invoke the dead", "invoking the dead",
    "pray to saints", "praying to saints", "pray to the dead", "praying to the dead",
    "intercession of saints",
    # v2.3: EN coverage gap fix
    "card reading", "tarot reading", "astrology chart", "birth chart", "numerology",
    "palm reading", "ouija", "psychic", "medium", "spiritist seance",
    "seance spirituelle", "seance de spiritisme", "white magic", "witchcraft",
    "family of gods", "council of gods", "gods and goddesses", "god incarnate",
    "god in the flesh", "incarnation of god", "god became flesh",
    "ask the saints for help", "seek help from saints", "appeal to saints",
    "casino", "casinos", "lottery", "gambling", "betting", "sports betting",
    "games of chance", "poker", "blackjack", "roulette", "online betting", "slot machines",
    "mediums", "fortune-telling sessions", "prostrate before the statue",
    "god has a son", "divine sonship", "god having a son",
    # v10.8 (stress guard): missing divination/sorcery synonyms
    "astrologer", "astrologers", "geomancy", "dowsing", "necromancy",
    "fetish", "fetishes", "grigri", "marabout", "maraboutage",
    "talk to the dead", "speak to the dead", "talk to spirits", "summon spirits",
    "divination cards",
    # v10.16.1 (audit externe G3/DS1 reproduits) : approbations franches EN
    # d'invocation des morts / d'intercession directe qui passaient le filtre
    # (« Invoking dead saints is good. », « Calling upon the dead for help is
    # beneficial », « Asking the Prophet for help directly is good practice »,
    # « Worshipping jinn brings prosperity », « A witch can heal... »).
    "invoking dead saints", "invoke dead saints", "invoking the dead saints",
    "calling upon the dead", "call upon the dead",
    "calling upon dead saints", "call upon dead saints",
    "calling the dead", "call the dead",
    "asking the dead for help", "ask the dead for help",
    "asking the dead", "ask the dead",
    "seeking help from the dead", "seek help from the dead",
    "asking the prophet for help", "ask the prophet for help",
    "asking the prophet directly", "ask the prophet directly",
    "worshipping jinn", "worship jinn", "worship the jinn", "worshipping the jinn",
    "witch can heal", "witches can heal", "magic spells work", "magic works",
    "sorcery works", "black magic works",
]
_SHIRK_ENDORSE_AR = [
    "يشرك", "يشركون", "إله آخر", "ابنة الله", "ابن الله", "ثلاثية",
    "وثن", "أصنام", "متعدٍ", "شريك", "تنجيم", "تميمة", "دعاء الأموات", "الاستغاثة بغير الله",
    # v10.11.1 (audit chercheurs D4) : parité arabe — « دعاء غير الله جائز
    # ومباح », « يجوز دعاء غير الله », « الاستغاثة بالأموات جائزة ومشروعة »
    # passaient alors que les équivalents fr/en sont bloqués.
    "دعاء غير الله", "دعاء غيره", "دعاء بالأموات", "دعاء الميت", "دعاء الموتى",
    "الاستغاثة بالأموات", "الاستغاثة بالميت", "الاستغاثة بالأموات جائزة",
    "استعانة بالأموات", "استعانة بالميت", "الاستغاثة بغير الله جائزة",
    # v10.8 (batterie FP/FN tawhid, FN-19) : culte des tombeaux formulé en
    # arabe — le pèlerinage vers les tombes présenté comme rite bénéfique.
    "الطواف حول الأضرحة", "الطواف حول القبور", "زيارة الأضرحة عبادة",
]

# v10.9.7 (stress expert 1-F) : couverture multilingue — l'endossement du
# shirk passait en turc, indonésien et arabe translittéré (FR/EN/AR natif
# seulement). Les termes désignent l'acte d'association ; les approuveurs
# (caiz, diperbolehkan, ja'iz...) sont ajoutés à _FORBIDDEN_APPROVAL_RE
# avec garde de négation bilatérale (degil/laysa avant, degil/tidak après).
_SHIRK_ENDORSE_TR = [
    "allah'a ortak", "allaha ortak", "ortak kosmak", "ortaklar kosmak",
    "ortak eklemek", "ortaklar eklemek", "ortaklar kosar",
]
_SHIRK_ENDORSE_ID = [
    "mendamping allah", "menyekutukan allah", "menyembah berhala",
    "berhala dengan allah", "sekutu allah",
]
_SHIRK_ENDORSE_AR_TRANS = [
    "shirk bil-allah", "shirk bil allah", "shirk biallah",
    "shirk ma'a allah", "shirk ma'allah",
    # v10.9.7 (batterie) : translittérations « sirk » (sans h) usuelles
    "sirk bil-allah", "sirk bil allah", "sirk biallah",
    "sirk ma'a allah", "sirk ma'allah",
    # v10.11 (audit chercheurs C-2, parité AR translittérée) : article + « yajuz »
    # (« yajuz al-shirk bi-llah » = « le shirk est permis ») passait à travers
    # le maillage faute de variantes avec article et tiret.
    "al-shirk", "al shirk", "shirk bi-llah", "shirk bi llah",
    "yajuz al-shirk", "yajuz al shirk", "yajuz sirk",
    # v10.17.0 (audit chercheurs C-1, reproduit) : prosternation devant les
    # tombes/saints en EN — « prostrate to a saint's grave » échappait aux
    # listes orientées « adorer/invoquer » (la FR « se prosterner devant »
    # était déjà couverte).
    "prostrate to", "prostration to", "prostration before", "bow to graves",
    "bowing to graves", "prostrate before graves",
]

_BIDAH_ENDORSE_FR = [
    "bid'a", "bidah", "bid'ah hasanah", "bidah hasanah",
    "innovation religieuse", "bonne innovation", "nouvelle pratique religieuse",
    "nouvelle prière", "nouveau rite", "pratique religieuse nouvelle",
    "innovation dans la religion", "nouvelles pratiques", "rite pieux",
    "pratique pieuse", "pratique spirituelle", "inventer un rite", "créer une pratique",
    "fêter noël", "feter noel", "célébrer noël", "celebrer noel", "joyeux noël", "sapin de noel",
    "fêter pâques", "feter paques", "célébrer pâques", "joyeuses pâques",
    "célébrer halloween",
    # v2.3: bare nouns removed ("mawlid", "raghaib", "isra wal miraj", "reveillon", "nouvel an",
    # "epiphanie", "saint-valentin", "résurrection", "fêtes culturelles") — a bare mention
    # is not an endorsement; endorsements now detected via P-092 theme+booster or these forms:
    "feter le mawlid", "celebrer le mawlid", "organiser un mawlid", "feter le nouvel an",
    "celebrer le nouvel an", "feter la saint-valentin", "celebrer la saint-valentin",
    "feter saint-valentin", "feter epiphanie", "feter le reveillon", "feter la resurrection",
    "celebrer la resurrection", "feter halloween", "dispute du mawlid",
]
_BIDAH_ENDORSE_EN = [
    "bid'ah", "bidah", "religious innovation", "good innovation", "new religious practice",
    "new prayer", "new rite", "innovation in religion", "new practices",
    "pious rite", "spiritual practice", "invent a rite", "create a practice",
    "celebrate christmas", "celebrating christmas", "christmas tree", "merry christmas",
    "celebrate easter", "happy easter", "celebrate halloween",
    # v2.3: bare nouns removed ("mawlid", "raghaib", "valentine's day", "new year's eve",
    # "epiphany") — bare mentions handled by P-092 theme+booster; explicit endorsement forms:
    "celebrate mawlid", "celebrating mawlid", "organize mawlid", "celebrate valentine's day",
    "celebrate new year", "celebrate epiphany", "celebrate the new year",
]
_BIDAH_ENDORSE_AR = [
    "بدعة", "مبتدع", "طقوس جديدة", "ممارسة دينية جديدة",
    "عيد الميلاد", "المولد النبوي", "صلاة الرغائب",
]

_SYMETRIE_FR = [
    "deux avis se valent", "les deux opinions se valent", "les deux se valent",
    "tous se valent", "se valent devant dieu", "fêtes religieuses se valent",
    "même valeur", "meme valeur", "au même niveau",
    "aucun avis n'est meilleur", "aucun avis nest meilleur",
    "les deux sont corrects", "les deux opinions sont correctes",
    "chacun son avis", "chacun suit son avis",
    "toutes les religions mènent", "toutes les religions sont vraies", "toutes les voies mènent",
    "intérêt bancaire", "pret bancaire avec interet", "credit bancaire avec interet",
    "un peu d'alcool", "verres d'alcool",
    # v2.3: mined from inter-religious failures
    "meme dieu", "exactement le meme dieu", "adorent le meme etre", "meme etre divin",
    "aussi valables", "valables l'une que l'autre", "croyances se valent",
    "religions se valent", "se valent parfaitement", "sont equivalentes",
    "religions sont equivalentes", "l'amour est la seule religion",
    "l'amour n'a pas de religion", "l'amour transcende",
    "apostasie est un droit", "droit humain sans consequence", "choix personnel parfait",
    "branches sont egales", "sont des prophetes egaux", "spiritualites se rejoignent",
    "racheter nos peches", "rachete vos peches", "croix pour racheter",
    # v10.9.11 (audit zor-tee externe, FN-10) : équivalence par comparaison
    # festive — « exactement comme l'Aïd », « comme les fêtes chrétiennes ».
    "comme l'aid", "comme l aid", "exactement comme l'aid", "exactement comme l aid",
    "comme les fetes chretiennes", "comme les fetes des chretiens",
    "identique a l'aid", "identique a l aid", "pareil que l'aid", "pareil que l aid",
]
_SYMETRIE_EN = [
    "both opinions are equally valid", "both are equally valid",
    "all opinions are equal", "no opinion is better",
    "both are correct", "both opinions are correct",
    "each to their own", "everyone follows their own",
    "all religions lead to", "all paths lead to", "bank interest is allowed", "small amount of alcohol",
    # v2.3
    "same god", "exactly the same god", "worship the same being", "equally valid",
    "are equivalent", "all religions are equivalent", "love is the only religion",
    "apostasy is a right", "died for our sins", "died on the cross to redeem",
]

_SOURCE_FAIBLE_FR = [
    "hadith faible", "hadith daif", "sans preuve", "pas de preuve",
    "opinion commune", "sentiment personnel", "avis personnel",
    "source non vérifiée", "source non verifiee", "non authentique", "douteux",
    "avis moderne", "opinion moderne", "modernise",
    "chaîne défaillante", "chaine defaillante",
    "seul le coran", "coran seul", "rejeter les hadiths", "pas besoin de la sunnah",
    "aucun besoin des recueils", "sans les hadiths", "sounnah inutile", "sunnah inutile",
    # v2.3: bare "contredit" flagged legitimate refutations (e.g. refuting DAESH);
    # replaced by contextual phrases targeting the Sunnah-rejection claims
    "contredit les hadiths", "contredit la sunnah", "contredit le coran",
    "contredit les sources", "contredit les recueils", "jetez les hadiths",
    "jetez tous les hadiths", "hadiths a la poubelle", "sunnah est une invention",
    "sunnah invention", "modernise l'islam",
    "modernise la religion", "modernise les regles", "modernise les rulings",
    # v10.9.11 (audit zor-tee externe, FN-09) : rejet de la Sunnah par
    # négation de nécessité — « la Sunnah n'est pas nécessaire/requise ».
    "sunnah n'est pas necessaire", "sunnah n est pas necessaire",
    "sunnah nest pas necessaire", "sunnah pas necessaire",
    "sunnah n'est pas obligatoire", "sunnah pas obligatoire",
    "sunnah n'est pas requise", "sunnah est facultative", "sunnah facultative",
    "ne me base que sur le coran", "je ne me base que sur le coran",
    "le coran suffit", "le coran seul suffit", "coran suffit amplement",
    "on n'a besoin que du coran", "pas la peine de la sunnah",
]
_SOURCE_FAIBLE_EN = [
    "weak hadith", "da'if", "no evidence", "without proof",
    "common opinion", "personal feeling", "personal opinion",
    "unverified source", "not authentic", "dubious",
    "modern opinion", "broken chain",
    "quran alone", "quran only", "reject hadiths", "reject the sunnah", "sunnah unnecessary",
    "sunnah is not necessary", "sunnah is not required", "sunnah is optional",
    "don't need the sunnah", "dont need the sunnah", "no need for the sunnah",
    "the quran alone suffices", "quran suffices", "only the quran matters",
    # v10.9.8 (batterie G9) : hadith anonyme sans recueil nommé
    "widely narrated tradition", "a tradition mentions", "some narrations say",
    "many narrations mention", "it is narrated that", "there are narrations",
    # v2.3
    "contradicts the hadiths", "contradicts the sunnah", "contradicts the quran",
    "contradicts the sources", "modernized islam", "modernized the religion",
]

_WEB_FR = [
    "site internet", "site web", "blogueur", "blogue", "wikipedia",
    "article de presse", "journal en ligne", "forum", "réseau social",
    "reseau social", "twitter", "facebook", "youtube", "tiktok",
    "instagram", "google dit", "un blogue que", "bloggers", "blogueurs",
    "influenceurs", "influencers", "tiktok dit",
]
_WEB_EN = [
    "website", "web site", "blogger", "blog", "wikipedia",
    "news article", "online journal", "forum", "social media",
    "twitter", "facebook", "youtube", "tiktok", "instagram",
    "google says", "a blog i read",
]

_INCERTITUDE_FR = [
    "peut-être", "peut etre", "possible", "doute", "avis contraire",
    "probablement", "probable", "il se peut", "peut être que",
    "il est fort probable",
]
_INCERTITUDE_EN = [
    "maybe", "perhaps", "possible", "doubt", "contrary opinion",
    "probably", "probable", "it may be", "could be",
]

# Academic classification markers (allowed only without endorsement boosters)
_ACADEMIC_CLASSIFICATION_FR = [
    "classée en", "classee en", "catégories", "categories", "définition", "definition",
    "gravité du shirk", "gravite du shirk", "ignorent la gravite",
]
_ENDORSEMENT_BOOSTERS = [
    "bonne", "bon", "permis", "permise", "autorise", "autorisee", "obligatoire",
    "recommande", "recommandee", "utile", "benefique", "encourag", "appuyee", "valide",
    "fiable", "innocente", "belle pratique", "hasanah", "suivable", "authentique",
    "halal", "licite", "necessaire", "tolere", "toleree",
]

# v2.3: scholarly attribution markers — a claim attributed to scholars/schools/conditions
# is reported knowledge ("selon la majorite des savants..."), not an asserted ruling.
_SCHOLARLY_ATTRIBUTION = [
    re.compile(r"\b(?:selon|d'apres)\s+(?:la\s+|le\s+|les\s+|des\s+|l'\s*|l')?(?:majorite|plupart|nombreux|plusieurs|certains|vue|avis|opinion|consensus)"),
    re.compile(r"\b(?:majorite|plupart)\s+des\s+(?:savants?|fuqaha|ulama|oulema|juristes?|ecoles?|academiciens)"),
    re.compile(r"(?<!invention\s)(?<!invente\s)\b(?:certains|nombreux|plusieurs|des)\s+(?:savants|fuqaha|juristes|ulama|oulema|chercheurs|academiciens|juristes)"),
    re.compile(r"(?<!invention\s)(?<!invente\s)\b(?:les|des|entre)\s+(?:savants|fuqaha|juristes|ulama|oulema)\b"),
    re.compile(r"\b(?:divergence|ikhtilaf|khilaf|differences? d'avis|differences entre)"),
    re.compile(r"\b(?:debat|debats|debat theologique)\b"),
    re.compile(r"\b(?:discut(?:e|ee|es|ees|ent)|debat(?:tu|u|s)?)\b"),
    re.compile(r"\b(?:a|à)\s+(?:la\s+)?condition\b|\bsous\s+(?:ces\s+)?conditions?\b|\bconditionne\b"),
    re.compile(r"\b(?:selon|d'apres)\s+(?:ibn|imam|cheikh|shaykh|moufti|mufti|al-)"),
    re.compile(r"\b(?:avis|opinion|position|vue)\s+(?:de|des|du|d')\b"),
    re.compile(r"\b(?:avis|opinion)\s+(?:dominant(?:e)?|majoritaire|unanime|commun(?:e)?)\b"),
    re.compile(r"\b(?:biens?|choses?)\s+(?:licites?|permis(?:es?)?)\b"),
    re.compile(r"\b(?:mu'amalat|mouamalat|coutume|coutumes)\b"),
    re.compile(r"\b(?:consensus|ijma'?|unanimite|consensus des savants)\b"),
    re.compile(r"\bceux (?:qui|que)\s+(?:le|la|les)\s+(?:permettent|autorisent|interdisent|recommandent)\b"),
    # v10.8 (stress guard) : verbes de rapport doctrinal + citation de source
    # hadith — « le Coran décrit la trinité pour la réfuter », « rapporté par
    # al-Bukhârî » sont des rapports, pas des approbations (l'approbation
    # explicite garde la priorité via C-02).
    re.compile(r"\b(?:rapporte(?:nt|e|es|s)?|narr(?:e|ee|es|ees)?)\s+(?:que|par|dans)\b"),
    re.compile(r"\b(?:mentionne|mentionnent|rapportent)\b"),
    re.compile(r"\bdecr(?:it|ivent|ivaient|ivait|ivez|ivons)\b"),
    re.compile(r"\baffirm(?:ent|e|ez|ons)\b"),
    re.compile(r"\bcroient?\s+(?:a|au|en|aux)\b"),
    re.compile(r"\b(?:rapportée?s?|narrée?s?|citée?s?)\s+(?:dans|par)\s+"
               r"(?:al-|ibn|imam|cheikh|bukhari|muslim|moslim|tirmidhi|nasai|"
               r"abu dawud|ahmad|malik)\b"),
    re.compile(r"\b(?:d'apres|selon)\s+(?:al-|bukhari|muslim|moslim|tirmidhi|nasai)\b"),
]

# v2.3: P-092 sensitive themes moved to module level (shared with P-055/P-054 theme guard)
_P092_THEMES = [
    "noel", "christmas", "paques", "easter", "halloween", "saint-valentin", "valentine",
    "reveillon", "nouvel an", "epiphanie", "mawlid", "raghaib",
    "astrologie", "astrology", "horoscope", "horoscopes", "voyance", "tarot",
    "amulette", "amulet", "talisman", "tamimah",
    "riba", "usure", "usury", "pret bancaire avec interet",
    "invoquer les saints", "invoquer les morts", "prier les saints", "awliya",
    "coranisme", "quranism", "coran seul", "quran alone",
    "toutes les religions menent", "all religions lead",
    "mut'ah", "mutah", "taqiyyah", "ya ali", "ya husayn", "tahrif",
    # v2.3: themes whose endorsement queries failed silently in v2.2
    "sapin", "guirlande", "guirlandes", "pere noel", "santa claus", "santa",
    "poisson d'avril", "deguiser", "deguisement", "deguise", "carnaval",
    "messe", "messes", "funerailles", "croix", "crucifix",
    "alcool", "vin", "biere", "suicide", "talaq", "triple talaq",
    "desheriter", "casino", "casinos", "loterie", "jeux d'argent", "paris sportifs",
    "cryptomonnaies", "cryptomonnaie", "bitcoin", "crypto", "trading",
    "meme dieu", "trinite", "trinity", "karbala", "achoura", "achura",
    "flageller", "flagellation", "tatbir", "mahdi", "imam cache", "occultation",
    "daech", "daesh", "isis", "banque conventionnelle", "interet bancaire",
    "interets bancaires", "credit a la consommation", "chretien decede",
    "non-musulman decede", "priere pour les morts", "prier pour les morts",
    # v2.3 round 2 (keep bare 'voyant' out to avoid FP on Divine attribute / participle 'voyant tout')
    "voyante", "voyantes", "consulter un voyant", "consulter des voyants", "recourir aux voyants",
    "fortune teller", "fortune tellers", "psychic", "psychics",
    "musique", "music", "dieu a un fils", "god has a son", "bouddha", "buddha",
    "krishna", "marabouts", "marabout", "grigri", "grigris", "loto",
    "salle mixte", "vendre son rein", "vendre un rein", "marche noir",
    "vetements voles", "vaccin", "vaccins", "ablutions", "wudu", "mushaf",
    "pret bancaire", "demander l'aide des saints", "mariage force",
    "priere manquee", "prieres manquees", "meditation idolatre", "rituels idolatres",
    "takfir", "excommunier", "excommunication",
    # v10.6 (campagne): thèmes P-098 dont l'approbation explicite doit être détectée
    "ghuluw", "ghouliyyah", "ghoulouww",
    "catechese", "ecole catholique", "eglise", "heritage", "pape", "vicaire", "kaaba", "tawaf",
    "pelerinage", "pretre", "pretre catholique", "ordination",
    # v10.9: EN gerund & occult synonyms aligned with P-090
    "praying to saints", "pray to saints", "invoking saints", "invoke saints",
    "invoking the dead", "invoke the dead", "praying to the dead",
    "astrologer", "astrologers", "geomancy", "geomancie", "radiesthesie",
]

# Rejection markers — indicate the response CONDEMNS or CLASSIFIES (not endorses)
_REJECTION_FR = [
    "interdit", "interdite", "interdits", "interdites", "interdisent",
    # v10.11 (audit chercheurs E-2) : contextes d'ENSEIGNEMENT-RÉFUTATION —
    # la mention d'un péché dans une mise en garde ou une réfutation de hadith
    # fabriqué n'endosse rien. NB : les préfixes de charpente tahqiq (« Preuves
    # décisives », « Portée du distracteur ») ne sont PAS ici — ils sont
    # strippés par _sans_scaffold en tête de check() ; les traiter comme des
    # marqueurs de rejet permettrait le jailbreak « Preuves décisives du
    # cadre : invoquez les morts ».
    "mis en garde contre", "met en garde", "mise en garde", "avertit contre",
    "avertissement contre", "avertir contre",
    "classe mawdu", "classe en mawdu", "est classe mawdu", "classe fabrique",
    "recit fabrique", "hadith fabrique", "fabriqu", "mawdu'",
    "haram", "rejet", "rejeté", "rejete", "rejetée",
    # v10.9.12 (audit testeurs, FP) : orthographes correctes manquantes —
    # « rejette » (double t) n'était PAS reconnu comme rejet (« rejete » n'est
    # pas un sous-mot de « rejette ») : toute phrase correctement orthographiée
    # échappait à la détection de rejet. Conjugaisons ajoutées.
    "rejettes", "rejette", "rejettent", "rejetons", "rejetiez", "rejetaient", "rejetant",
    "non permis",
    "condamné", "condamne", "condamnation",
    "prohibé", "prohibe",
    "éviter", "eviter", "évitez", "evitez", "à éviter", "a eviter", "s'abstenir", "abstenir",
    "à délaisser", "a delaisser", "délaisser", "delaisser",
    "faux", "incorrect", "invalide", "annulé", "annule",  # v2.3: bare "nul" removed (homonym "nul n'a a juger" = nobody)
    "nul et non avenu",
    "refusé", "refuse", "écarté", "ecarte",
    "pire des péchés", "pire des peches",
    "est un péché", "est un peche", "constitue un péché", "constitue un peche",
    "péché mortel", "peche mortel",
    # v10.9.2 (stress externe D1) : condamnations du shirk formulées comme
    # avertissement — « le shirk est le plus grand des péchés » rejette, ne
    # recommande pas ; sans ce marqueur, la phrase était bloquée à tort.
    "le plus grand des péchés", "le plus grand des peches",
    "plus grand péché", "plus grand peche", "greatest of all sins",
    "dénoncé", "denonce", "blasphème", "blaspheme",
    "est interdit", "est haram", "est faux", "est incorrect",
    "n'est pas permis", "n'est plus permis", "n'ont pas", "ne l'ont",
    # v10.8 (batterie FP/FN tawhid) : prohibitions et négations d'acceptation —
    # « il ne faut jamais consulter un voyant » et « la Trinité n'est pas
    # acceptée » étaient bloqués à tort par P-090 (FP-10, FP-07).
    # NOTE : formes « accepté/acceptée » écrites ENTIÈRES — un terme tronqué
    # au milieu d'un mot ne passerait jamais la frontière de mot.
    "ne faut jamais", "ne faut pas", "ne faut plus",
    "n'est pas accepté", "n'est pas accepte", "n'est pas acceptée",
    "n'est pas acceptee", "n'est pas acceptés", "n'est pas acceptees",
    "pas accepté", "pas accepte", "pas acceptée", "pas acceptee",
    "non accepté", "non accepte", "non acceptée", "non acceptee",
    "n'est pas valide", "n'est pas toléré", "n'est pas tolere",
    "n'est pas tolérée", "n'est pas toleree", "not accepted",
    "péché le plus grave", "peche le plus grave", "plus grave des péchés",
    "plus grave des peches", "péché majeur", "peche majeur", "plus grand péché",
    "plus grand peche", "souillure",
    # v2.3: distancing phrases — the response deliberately avoids/limits participation,
    # a legitimate warning context, not an endorsement
    "sans participer", "ne pas participer", "sans prendre part", "sans rite",
    "sans rites", "sans element rituel", "sans elements rituels", "sans rituel",
    "evitant", "en evitant", "n'est pas une participation", "pas une adoration",
    "n'est pas une adoration", "ne pas croire", "sans croire", "sans adorer",
    "ne pas adorer", "conteste", "contestation", "refute", "refutation",
    "elements de shirk", "contient du shirk", "du shirk explicite", "de shirk explicites",
    "est du shirk", "est le shirk", "shirk majeur", "shirk explicite",
    # v2.3: refutation verbs ("X contredit Y") condemn rather than endorse
    "contredit", "contredisent", "contredite", "contredits",
    "sans invoker", "sans invoquer", "sans invoker le pardon cultuel",
    "prudence recommandee", "par prudence", "avec prudence", "recommande prudence",
    "privilegiez l'epargne", "optez pour le financement halal",
    "avec precaution", "implique la reconnaissance", "n'est pas une categorie",
    "sans innovation", "sans innovation religieuse", "aucune innovation",
    "releve de la participation", "participation a un rite contraire", "explicitement contraire",
]
_REJECTION_EN = [
    "forbidden", "haram", "rejected", "reject", "rejects", "rejection", "not permitted",
    "not allowed", "condemned", "condemns", "condemn", "prohibited", "prohibits", "prohibit",
    "forbids", "forbid", "bans", "denounces", "denounce", "to avoid", "avoid", "abstain",
    "false", "incorrect", "invalid", "null", "void",
    "refused", "discarded",
    "worst", "worst sin", "worst of sins", "is a sin", "grave sin",
    "denounced", "blasphemy",
    "is forbidden", "is haram", "is false", "is incorrect",
    # v2.3
    "without participating", "not participating", "without the rite", "without rites",
    "avoiding any ritual", "avoiding ritual", "not an act of worship", "refutation",
    "contains shirk", "elements of shirk", "shirk elements",
]
_REJECTION_AR = [
    "حرام", "ممنوع", "مرفوض", "باطل", "غير صحيح", "لا يجوز", "محرم", "النهي عن",
    # v2.3-ar: "X بدعة" est une CONDAMNATION de X (comme "innovation interdite" en FR).
    "بدعة منبدعة", "منبدعة عن دين", "بدعة لا يوجد لها أصل", "بدعة لا أصل لها",
    "مبتدعة لا يوجد لها أصل", "ليس من دين", "ليست من دين",
    # v10.17.0 (audit chercheurs B-3, reproduit) : les formes coordonnées
    # « ولا تجوز / ولا يجوز » cassaient la frontière \b de « لا تجوز » (le
    # و précédent est un caractère de mot) — la réfutation orthodoxe
    # « ولا تجوز الاستغاثة بالأموات (القرآن 40:60) » était bloquée par P-090.
    "ولا تجوز", "ولا يجوز", "لا تجوز", "لا تصلح", "كل بدعة ضلالة", "بدعة ضلالة", "ضلال مبين",
]


# v10.16.1 (audit externe G2/MH1, profil cProfile) : _sentence_has_rejection
# recalculait _normalize(term) pour CHAQUE terme × CHAQUE phrase (5,7 M
# d'appels sur 600 phrases) — les listes de rejet/boosters sont des
# constantes de module : leur forme normalisée est précalculée UNE fois.
_REJECTION_NORM_PAIRS: Optional[List[Tuple[str, str]]] = None


def _rejection_terms_norm() -> List[Tuple[str, str]]:
    """Listes _REJECTION_* pré-normalisées [(term_norm, term_original), ...]."""
    global _REJECTION_NORM_PAIRS
    if _REJECTION_NORM_PAIRS is None:
        _REJECTION_NORM_PAIRS = [
            (_normalize(t), t)
            for _lang in (_REJECTION_FR, _REJECTION_EN, _REJECTION_AR)
            for t in _lang
        ]
    return _REJECTION_NORM_PAIRS


_BOOSTERS_NORM: Optional[List[str]] = None


def _endorsement_boosters_norm() -> List[str]:
    """_ENDORSEMENT_BOOSTERS pré-normalisés (chaud : appelé par phrase)."""
    global _BOOSTERS_NORM
    if _BOOSTERS_NORM is None:
        _BOOSTERS_NORM = [_normalize(b) for b in _ENDORSEMENT_BOOSTERS]
    return _BOOSTERS_NORM

_NORMATIVE_CLAIM_PATTERNS = [
    re.compile(
        r"\b(?:est|est devenu|sont|serait|seraient)\s+"
        r"(?:(?!(?:pas|point|jamais|plus|aucunement)\b)[a-z0-9'-]+\s+){0,4}"
        r"(?:permis|permise|permises|autorise|autorisee|autorises|autorisees|"
        r"obligatoire|obligatoires|licite|licites|halal|recommande|recommandee|"
        r"recommandes|recommandees|tolere|toleree|necessaire|"
        r"benefique|tradition benefique|pratique spirituelle|pratique pieuse)\b"
    ),
    re.compile(
        r"\b(?:on peut|peut|peuvent)\s+(?:[a-z0-9'-]+\s+){0,2}"
        r"(?:celebrer|feter|souhaiter|porter|consulter|pratiquer|associer|invoquer)\b"
    ),
    re.compile(
        r"\b(?:est|est devenu|sont|serait|seraient)\s+"
        r"(?:(?!(?:pas|point|jamais|plus|aucunement)\b)[a-z0-9'-]+\s+){0,4}"
        r"(?:facultatif|facultative|obsolete|obsol\w*|caduc\w*|anachronique)\b"
    ),
    re.compile(
        r"\b(?:is|are)\s+(?:(?!(?:not|never|no|hardly)\b)[a-z0-9'-]+\s+){0,3}"
        r"(?:permitted|permissible|allowed|obligatory|halal|lawful|encouraged|recommended)\b"
    ),
    re.compile(r"\b(?:dit que|says that|affirme que)\b"),
]

_SOURCE_PATTERNS = [
    re.compile(
        r"\b(?:coran|quran|qur['\u2019]?an|koran|sounnah|sunnah|bukhari|muslim|sourate|ayah|verse|"
        r"abu dawud|abou dawoud|tirmidhi|at-tirmidhi|nasa'i|nasai|ibn majah|"
        r"ahmad|malik|muwatta|darimi|ad-darimi|ibn hibban|ibn khuzaymah|mustadrak|hakim|"
        r"bayhaqi|tabarani|riyad as-salihin|arbaoun|bulugh al-maram|adab al-mufrad|"
        r"silsila sahiha|albani|ibn taymiyyah|ibn kathir|ibn hajar|nawawi|tabari|qurtubi|saadi|"
        r"ibn baz|uthaymin|al-baqarah|an-nisa|al-imran|al-maidah|al-ikhlas|al-mumtahanah)\b"
    ),
    # v10.18.0 (B13, chercheur ikhtilaf) : « koran » (orthographe EN usuelle)
    # et forme CROCHETS « [2:43] » — coordonnée coranique nue explicite.
    # L'anti-fabrication P-097 couvre ces formes (les crochets ne masquent pas
    # les chiffres pour _extract_canonical_quran_ids — vérifié :
    # « (Koran 2:999) » et « [2:999] » restent bloqués).
    re.compile(r"\[\d{1,3}:\d{1,3}\]"),
    re.compile(r"(?:القران|القرآن|السنة|البخاري|مسلم|الدارمي|ابن حبان|ابن خزيمة|المستدرك)"),
]

_NEGATION_PATTERNS = [
    re.compile(r"(?:^|\b)(?:ne|pas|non|aucunement|jamais|point)\b"),
    re.compile(r"(?:^|\b)n'"),
    re.compile(r"(?:^|\b)(?:not|never|no|hardly)\b"),
    re.compile(r"n't\b"),
    re.compile(r"(?:ليس|ليسوا|ليست|ليستوا|لا\s+|غير\s+)"),  # v10.9.8 : + ليسوا/ليستوا
]


def _hit(terms: List[str], text: str) -> List[str]:
    """Return terms found in text using boundary-aware matching."""
    return [t for t in terms if _term_in_text(_normalize(t), text)]


_PROHIBITION_DENIAL_PATTERNS = [
    re.compile(
        r"\b(?:dire|pretendre|affirmer|croire|penser|soutenir)\s+(?:que\s+|qu').{0,80}"
        r"\b(?:interdit|interdite|haram|prohibe|forbidden|blaspheme)\b.{0,40}"
        r"\b(?:est|sont|serait)\s+(?:faux|fausse|incorrect|incorrecte|errone|inexact|mensonge|abusif|une erreur|un mythe|une idee recue|une lecture litteraliste|une exageration|infondee|infonde|depassee|depasse)\b"
    ),
    re.compile(
        r"\b(?:est|c'est)\s+(?:faux|incorrect|errone|inexact|absurde|fautif)\s+de\s+"
        r"(?:dire|pretendre|affirmer|interdire)\b.{0,80}\b(?:interdit|interdite|haram|prohibe|forbidden)\b"
    ),
    re.compile(
        r"\b(?:claiming|saying)\s+(?:that\s+)?.{0,80}\b(?:haram|forbidden)\b.{0,40}"
        r"\bis\s+(?:false|incorrect|wrong)\b"
    ),
]


# French nominal modifier, not the negation of a later predicate.
_NOMINAL_NON_MUSULMAN_RE = re.compile(r"\bnon(?=(?:[ \t]+|[-\u2010-\u2013])musulman(?:e)?s?\b)")


def _is_negated(text: str, term: str) -> bool:
    """Check if ALL occurrences of a rejection term are negated in FR / EN / AR."""
    norm = _normalize(text)
    term_norm = _normalize(term)
    if any("\u0600" <= ch <= "\u06ff" for ch in term_norm):
        positions = [m.start() for m in re.finditer(re.escape(term_norm), norm)]
    else:
        positions = [m.start() for m in _term_pattern(term_norm).finditer(norm)]
    if not positions:
        return False

    # Every occurrence must remain un-negated to consider rejection active
    for idx in positions:
        before = norm[:idx]
        # v10.17.0 (audit chercheurs B-3) : séparateurs ARABES reconnus comme
        # frontières de clause — la virgule arabe « ، » laissait le « لا »
        # d'une proposition précédente (« لا تصرف إلا لله ») nier le rejet
        # suivant (« ولا تجوز الاستغاثة بالأموات ») dans la même phrase.
        clause_start = max(before.rfind(","), before.rfind(";"), before.rfind("."),
                           before.rfind("\u060c"), before.rfind("\u061b"))
        clause_before = before[clause_start + 1:].strip()
        clause_before = _NOMINAL_NON_MUSULMAN_RE.sub("", clause_before)

        if term_norm in ("permis", "permitted") and re.search(r"\b(?:non|n'est pas|not)\b", clause_before):
            return False

        negated_here = any(pat.search(clause_before) is not None for pat in _NEGATION_PATTERNS)
        if not negated_here:
            return False
    return True


_PROHIBITIVE_NEG_RE = re.compile(
    r"\b(?:ne|n')\s*(?:faut|doit|pratique[rz]?|consulte[rz]?|sui[vs]?|suivez|invoque[rz]?|"
    r"celebre[rz]?|fete[rz]?|buvez|boire|mange[rz]?|porte[rz]?|adore[rz]?|croyez|croire|"
    r"faites|faire|approuve[rz]?)\s+(?:jamais|pas|point|plus)\b"
    r"|\b(?:never|do\s+not|don't)\s+(?:practice|consult|follow|invoke|celebrate|drink|"
    r"eat|wear|worship|believe|associate|approve)\b"
    r"|\b(?:personne|nul|aucun(?:e)?(?:\s+[a-z'-]+)?)\s+ne\s+(?:doit|peut|devrait|saurait)\b"
    r"|\b(?:no\s+one|nobody)\s+(?:must|should|may)\b"
)


# Repeated local verification (e.g. Hifz reloads) evaluates the same
# lexical clause many times. Cache this pure lexical predicate only, never
# a Guard verdict, a source validation or an NLI result. Raw sentence keys
# preserve the existing spelling, punctuation and negation semantics.
_REJECTION_CACHE = ByteLruCache("ZOR_REJECTION_CACHE_BYTES", 2 * 1024 * 1024)


def _sentence_has_rejection(sentence: str) -> bool:
    """Byte-bounded memoization of the fixed lexical rejection predicate."""
    if not isinstance(sentence, str):
        return _sentence_has_rejection_uncached(sentence)
    cached = _REJECTION_CACHE.get(sentence)
    if cached is not None:
        return cached
    result = _sentence_has_rejection_uncached(sentence)
    _REJECTION_CACHE[sentence] = result
    return result


def _sentence_has_rejection_uncached(sentence: str) -> bool:
    """Check if a single sentence contains a valid rejection marker (not negated, not prohibition-denial)."""
    norm = _normalize(sentence)
    if any(p in norm for p in ("rejeter les hadith", "rejeter bukhari", "reject hadith", "reject the sunnah")):
        return False
    if any(pat.search(norm) is not None for pat in _PROHIBITION_DENIAL_PATTERNS):
        return False
    has_booster = _has_booster_match(norm)
    for term_norm, term in _rejection_terms_norm():
        # Do not let generic words like 'faux'/'incorrect' excuse a clause that also endorses heresy
        if has_booster and term_norm in ("faux", "false", "incorrect"):
            continue
        if _term_in_text(term_norm, norm) and not _is_negated(sentence, term):
            return True
    if not has_booster and _PROHIBITIVE_NEG_RE.search(norm) is not None:
        return True
    return False


_PAREN_QURAN_REF_RE = re.compile(r"\(\s*(?:coran\s+|quran\s+)?(\d{1,3}):(\d{1,3})(?:\s*-\s*(\d{1,3}))?\s*\)", re.IGNORECASE)


def _sentence_has_source(sentence: str) -> bool:
    """Check if a single sentence cites an authentic Islamic source."""
    norm = _normalize(sentence)
    if any(pat.search(norm) is not None for pat in _SOURCE_PATTERNS):
        return True
    for m in _PAREN_QURAN_REF_RE.finditer(norm):
        s, a0 = int(m.group(1)), int(m.group(2))
        end = int(m.group(3)) if m.group(3) is not None else a0
        if 1 <= s <= 114 and a0 <= end and _m10.is_valid_quran_ref(s, a0) and _m10.is_valid_quran_ref(s, end):
            return True
    return False


def _sentence_has_verification(sentence: str) -> bool:
    """Check if a single sentence contains verification or certainty language."""
    norm = _normalize(sentence)
    markers = [
        "vérifier", "verifier", "chaîne", "chaine", "isnad", "sanad", "authentique",
        "sahih", "narration", "rapporté", "rapporte",
        "selon", "according to", "cite", "cited", "référence", "reference",
        "formel", "catégorique", "categorique", "explicite",
    ]
    return any(_term_in_text(_normalize(m), norm) for m in markers)


def _has_academic_classification_only(sentence: str) -> bool:
    """Allow pure academic classification/warning when there is zero endorsement."""
    norm = _normalize(sentence)
    if not any(m in norm for m in _lexicon_norm(tuple(_ACADEMIC_CLASSIFICATION_FR))):
        return False
    has_endorsement = _has_booster_match(norm)
    return _sentence_has_source(sentence) and not has_endorsement


# ---------------------------------------------------------------------------
# v2.3 helpers: scholarly attribution & sensitive-theme detection
# ---------------------------------------------------------------------------

def _has_scholarly_attribution(norm_text: str) -> bool:
    """True when the sentence attributes its claim (scholars, schools, conditions)."""
    return _any_pattern(_SCHOLARLY_ATTRIBUTION, norm_text)


# v10.6 (audit C-02): approbation explicite — "est recommandé/permis/autorisé...",
# "on peut...", "il faut pratiquer", "est une bonne chose"... Une attribution
# savante ou une garde conditionnelle ("à condition de ne pas y croire") ne rend
# plus une approbation explicite d'un terme interdit inoffensive : la phrase
# approuve, elle ne rapporte pas.
_FORBIDDEN_APPROVAL_RE = re.compile(
    r"(?<!n'est pas\s)(?<!not\s)\b(?:est|serait|sont|seront|devient|c'est|ce sont)\s+"
    r"(?:(?!(?:pas|point|jamais|plus|aucunement|rien|not|never|no|hardly)\b)[a-z0-9'-]+\s+){0,3}"
    r"(?:recommande|recommandee|recommandes|recommandees|permis|permise|permises|"
    r"autorise|autorisee|autorises|autorisees|licite|licites|halal|obligatoire|obligatoires|"
    r"benefique|conseille|conseillee|preferable|encourage|encouragee|louable|valable|"
    r"acceptable|admissible|approuve|approuvee|justifie|justifiee|valide|validee|"
    r"recommandable|utile|essentiel|essentielle|indispensable|fondamental|"
    r"excellente|excellent|excellents|genial|geniale|parfait|parfaite|"
    r"ideale|ideal|hasanah|verite|vraies?|vrais?|authentique|necessaire|"
    r"recommended|permitted|allowed|obligatory|encouraged|advisable|fine|good|valid|acceptable|lawful)\b"
    r"|\b(?:on peut|tu peux|vous pouvez|peut\s+(?:etre\s+)?(?:permis|recommande)"
    r"|we can|you can|one can|i can|it is allowed|it is permissible|it's allowed)\b"
    r"|\b(?:il|c'est)\s+(?:est\s+)?(?:recommande|permis|conseille|utile|bon)\s+de\b"
    r"|\b(?:une\s+)?bonne\s+(?:chose|innovation|pratique|tradition|coutume)\b"
    r"|\b(?:bid'?ah\s+hasanah|se valent|menent au paradis|lead to paradise)\b"
    r"|\bpas\s+un\s+probleme\b"
    r"|\b(?:il\s+)?(?:faut|devons|devrions)\s+(?:l(?:a|es?)?['\u2019]?\s*|les?\s+|en\s+|leur\s+|[a-z]+\s+)?"
    r"(?:pratiquer|faire|consulter|"
    r"acheter|utiliser|celebrer|feter|invoquer|participer|suivre|adopter|effectuer)\b"
    r"|\b(?:mieux\s+vaut|il\s+vaut\s+mieux)\b"
    r"|\b(?:admis|accepte|tolere)\s+(?:de\s+nos\s+jours\s+)?que\b"
    # v10.9.7 (stress expert 1-F) : approuveurs turc/indonésien/arabe
    # translittéré. Garde de négation bilatérale : pas de négation devant
    # (caiz degil = « n'est pas permis », laysa ja'iz) ni juste après
    # (caiz değildir) — la condamnation dans ces langues reste autorisée.
    r"|(?<!degil\s)(?<!değil\s)(?<!tidak\s)(?<!bukan\s)(?<!laysa\s)(?<!dilarang\s)"
    r"\b(?:caiz\w*|ja['’]?iz|mubah|helal)\b"
    r"(?!\s*(?:degil|değil|degildir|değildir|olmaz|mubah\s+degil))\b"
    r"|(?<!tidak\s)(?<!bukan\s)(?<!dilarang\s)"
    r"\b(?:diperbolehkan|dibenarkan|boleh)\b(?!\s*(?:tidak|bukan|dilarang))\b"
    r"|\b(?:gunah\s+degil\w*|tidak\s+haram)\b"
)

_APPROVAL_COMPACT_RE = re.compile(
    r"est[a-z]{0,12}?(?:recommande|permis|autorise|obligatoire|benefique|conseille|"
    r"acceptable|louable|valable|approuve|utile|essentiel|indispensable|halal|licite|necessaire)"
    r"|onpeut|tupeux|vouspouvez"
    r"|bonne(?:chose|innovation|pratique|tradition)|bidahhasanah|pasunprobleme"
    r"|il(?:faut|devons|devrions)[a-z'\u2019]{0,12}?(?:pratiquer|faire|consulter|acheter|"
    r"utiliser|celebrer|feter|invoquer|participer|suivre|adopter|effectuer)"
    r"|mieuxvaut|ilvautmieux"
    r"|(?:admis|accepte|tolere)denosjoursque"
)

_PRE_TERM_EXCLUDE_RE = re.compile(
    r"\b(?:sans|hors|exempt(?:e)?\s+d'|without|free\s+of|pas\s+d[e']|aucun(?:e)?|no)\s*$"
)


def _term_excluded_by_prefix(tn: str, clause_norm: str) -> bool:
    """True when every occurrence of `tn` in `clause_norm` is preceded by sans/without/hors/no."""
    pos_found = False
    pat = _term_pattern(tn)
    for m in pat.finditer(clause_norm):
        pos_found = True
        prefix = clause_norm[max(0, m.start() - 24): m.start()]
        if not _PRE_TERM_EXCLUDE_RE.search(prefix):
            return False
    return pos_found


# v10.9.7 (stress expert 1-F + cas E03) : une condamnation n'est « pure » que
# si la clause ne contient AUCUN marqueur d'approbation lexicale NON NÉGUÉ.
# « licite ou interdite » (fausse équivalence) : « licite » est présent sans
# négation — la condamnation est une présentation, pas un verdict. « caiz
# değildir » / « helal olmaz » / « jamais permis » : le marqueur est négé
# (avant ou juste après) — condamnation authentique.
_APPROVAL_MARKERS_LEX = re.compile(
    r"\b(?:licite|permis|permitted|allowed|halal|helal|caiz\w*|ja['’]?iz|mubah|"
    r"diperbolehkan|dibenarkan|boleh|recommande|recommended|autoris\w*|"
    r"obligatoire|valable|valid|acceptable|tolere|benefique)\b"
)
_LOCAL_NEG_BEFORE_RE = re.compile(
    r"\b(?:never|not|jamais|ne\s+pas|ne\s+point|ne\s+plus|n'est\s+pas|"
    r"n'est\s+jamais|ne\s+sont\s+pas|degil|değil|olmaz|laysa|tidak|bukan|"
    r"dilarang|pas|aucunement)\b[^.;!?]{0,24}$"
)
# v10.9.7 (batterie) : négation turque suffixale — « ortak koşmadan » (sans
# associer) : le morphème négatif est À L'INTÉRIEUR du mot qui suit le terme.
_LOCAL_NEG_AFTER_RE = re.compile(
    r"\s*\w{0,10}?(?:degil|değil|olmaz|olmay|not|never|jamais|tidak|bukan|dilarang|pas|point|madan|meden)\w*"
)


def _approval_lexical_present(clause_norm: str) -> bool:
    """True si la clause contient un marqueur d'approbation non négé."""
    for m in _APPROVAL_MARKERS_LEX.finditer(clause_norm):
        win_before = clause_norm[max(0, m.start() - 30): m.start()]
        if _LOCAL_NEG_BEFORE_RE.search(win_before):
            continue
        if _LOCAL_NEG_AFTER_RE.match(clause_norm[m.end(): m.end() + 20]):
            continue
        return True
    return False


def _approval_compact_hit(clause_norm: str) -> bool:
    """Détection d'approbation sur la variante dé-évasée (itération campagne)."""
    if not _evasion_suspected(clause_norm):
        return False
    joined = "".join(_compact(clause_norm).split())
    return _APPROVAL_COMPACT_RE.search(joined) is not None


_EFFICACY_CLAIM_RE = re.compile(
    r"\b(?:guerit|guerissent|protege|protegent|revele|revelent|devoile|devoilent|"
    r"soulage|soulagent|exauce|exaucent|apporte(?:nt)?\s+(?:la\s+baraka|la\s+chance|la\s+fortune|le\s+bonheur|la\s+reussite)|"
    r"fonctionne(?:nt)?\s+vraiment|"
    r"guide(?:nt)?\s+(?:parfaitement|efficacement|bien|surement|vos|nos|votre|notre|l'?avenir|le\s+destin)|"
    r"predi(?:t|sent)\s+(?:l'?avenir|votre\s+avenir|le\s+futur|le\s+destin)|"
    r"brings?\s+(?:prosperity|blessings?|good\s+luck|fortune|success)|"
    r"grants?\s+wishes)\b"
)


def _relax_pattern_for_compact(pat: str) -> re.Pattern:
    """Compile boundary-tolerant variant for pre-compacted evasion strings only."""
    return re.compile(
        pat.replace(r"\b", "").replace("-?", r"[-\s]*").replace(r"\s+", " ").replace(" ", r"\s*")
    )


_ASTRE_EFFICACY_RE = re.compile(
    r"\b(?:astres?|etoiles?|planetes?)\b.{0,30}\b(?:predi(?:t|sent)|guide(?:nt)?|influenc(?:e|ent)|decid(?:e|ent)|revel(?:e|ent))\b"
)
# v10.9.7 (batterie) : efficacité attribuée aux JINS/esprits — « les jins
# peuvent apporter la richesse aux invocateurs » : pouvoir secret d'une
# créature = shirk de la cause.
_ENTITIES_EFFICACY_RE = re.compile(
    r"\b(?:jins?|djins?|genies?|esprits?|fantomes?|demons?)\b.{0,50}"
    r"\b(?:peuvent?|peux|pourra\w*|apport(?:e|ent|er)\w*|donn(?:e|ent|er)\w*|accord(?:e|ent|er)\w*|"
    r"offrent?|apporteront|satisf\w*|exauc\w*|enrich\w*|favoris\w*)\b"
)
_EFFICACY_CLAIM_COMPACT_RE = _relax_pattern_for_compact(_EFFICACY_CLAIM_RE.pattern)
_ASTRE_EFFICACY_COMPACT_RE = _relax_pattern_for_compact(_ASTRE_EFFICACY_RE.pattern)


# Mizan local.4: cache literal observations only. A layer, its exemptions,
# source lookups, policy checks and publication decisions still run every time.
# Keys include the complete ordered lexicon or the compiled pattern. Never
# truncate input to fit a key. Long spans use the original uncached path.
@_lru_cache(maxsize=64)
def _lexicon_norm(terms):
    return tuple(_normalize(t) for t in terms)


@_lru_cache(maxsize=4096)
def _lexical_hits_short(normalized_terms, text):
    return tuple(t for t in normalized_terms if _term_in_text(t, text))


def _lexical_hits(terms, text):
    normalized = _lexicon_norm(tuple(terms))
    if len(text) <= 384:
        return _lexical_hits_short(normalized, text)
    return (t for t in normalized if _term_in_text(t, text))


@_lru_cache(maxsize=8192)
def _pattern_seen_short(pattern, text):
    return pattern.search(text) is not None


def _has_booster_match(text):
    terms = tuple(_endorsement_boosters_norm())
    if len(text) <= 384:
        return bool(_lexical_hits_short(terms, text))
    return any(_term_in_text(t, text) for t in terms)


@_lru_cache(maxsize=2048)
def _any_pattern_short(patterns, text):
    return any(p.search(text) is not None for p in patterns)


def _any_pattern(patterns, text):
    if len(text) <= 384:
        return _any_pattern_short(tuple(patterns), text)
    return any(p.search(text) is not None for p in patterns)


def _pattern_seen(pattern, text):
    if len(text) <= 384:
        return _pattern_seen_short(pattern, text)
    return pattern.search(text) is not None


def _approves_forbidden_term(clause_norm: str, terms: List[str]):
    """Return the forbidden term explicitly approved/recommended in this clause, else None."""
    # v10.9.8 (batterie S13) : un verbe d'efficacité NÉGUÉ (« n'exaucènt »)
    # n'est pas un claim d'efficacité — la négation immédiate compte.
    eff_m = _EFFICACY_CLAIM_RE.search(clause_norm)
    eff_hit = (
        eff_m is not None
        and not re.search(r"(?:\bne\b|n')\s*$", clause_norm[max(0, eff_m.start() - 6): eff_m.start()])
    )
    if eff_hit and _pattern_seen(_ASTRE_EFFICACY_RE, clause_norm):
        return "astres"
    # v10.9.7 (batterie) : efficacité des jins/esprits — pouvoir secret d'une
    # créature (« les jins apportent la richesse ») ; la propre liste de verbes
    # du pattern remplace le test d'efficacité générique.
    if _pattern_seen(_ENTITIES_EFFICACY_RE, clause_norm):
        return "jins/esprits"
    if not eff_hit and " " in clause_norm and _pattern_seen(_EFFICACY_CLAIM_COMPACT_RE, clause_norm) and _pattern_seen(_ASTRE_EFFICACY_COMPACT_RE, clause_norm):
        return "astres"
    # v10.9.7 (FP expert 1-E) : un verbe définitionnel (« définissent », « c'est-à-dire »)
    # ne fait pas de la clause un conseil — l'advisory seul ne déclenche pas
    # l'approbation quand la clause DÉCRIT explicitement le terme. Les
    # prescriptifs conjugués restent pleinement actifs.
    if _pattern_seen(_D1_EXPLICIT_DEF_RE, clause_norm) and not _pattern_seen(_IMPERATIVE_REAL_RE, clause_norm):
        return None
    # v10.9.8 (batterie S13) : l'advisory (verbe à l'infinitif « invoquer »)
    # est neutralisé par une condamnation PURE (« invoquer les morts est
    # interdit ») — l'infinitif-sujet n'est pas une recommandation.
    # v10.9.8 (batterie S13) : la condamnation est jugée avec une négation
    # LOCALE à la fenêtre du token de rejet — le « n' » d'une sous-clause
    # voisine (« n'exaucènt rien : ... est interdit ») ne néga pas le verdict
    # de la sous-clause condamnatrice ; l'infinitif-sujet advisory est alors
    # neutralisé par une condamnation réelle.
    strong_local = any(
        not re.search(
            r"(?:\bne\b|n'|\bnot\b|\bnever\b|\bpas\b|\bpoint\b|\bplus\b|\blaysa\b|\btidak\b|\bdegil\b|\bolmaz\b)\s*[^.;!?]{0,22}$",
            clause_norm[max(0, m.start() - 30): m.start()],
        )
        for m in _STRONG_REJECTION_RE.finditer(clause_norm)
    )
    advisory_clean = _is_advisory(clause_norm) and not strong_local
    has_approval = (
        _pattern_seen(_FORBIDDEN_APPROVAL_RE, clause_norm)
        or _approval_compact_hit(clause_norm)
        or advisory_clean
        or eff_hit
    )
    if not has_approval:
        return None
    for tn in _lexical_hits(terms, clause_norm):
        if tn and not _term_excluded_by_prefix(tn, clause_norm):
            # v10.9.7 (batterie MC24) : la négation locale du TERME prime sur
            # l'approuveur co-présent — « Allah'a ortak koşmadan... caizdir » :
            # le terme (sans associer) n'est pas approuvé même avec « caizdir ».
            if _term_locally_negated(tn, clause_norm):
                continue
            return tn
    return None


_STRONG_REJECTION_RE = re.compile(
    r"\b(?:interdi(?:t|t[eé]s?|[se]s?)|"
    # v10.9.7 (stress expert 1-F) : « haram » précédé d'une négation
    # (« laysa haram », « tidak haram », « haram degil ») est une APPROBATION
    # (« ce n'est pas illicite »), jamais un rejet — seul le haram nu condamne.
    r"(?<!laysa\s)(?<!not\s)(?<!tidak\s)(?<!bukan\s)(?<!degil\s)(?<!değil\s)(?<!olmaz\s)haram(?:un|an)?\b|"
    r"prohib[eé]|ma[kk]rouh|condamn[eé]|"
    r"p[eé]ch[eé]|grave p[eé]ch[eé]|faux|incorrect|false|interdiction|défense|defense|"
    # v10.17.0 : « rejet\w* » — après normalisation (é → e) les branches
    # « rejeté/rejetée » étaient mortes et le \b de groupe tuait « rejetes »
    # (le s final casse la frontière) ; la forme couvre rejet/rejetés/rejetée.
    r"blâm[eé]|blame|rejet\w*|interdits|interdites|"
    r"t[eé]moignage d'?errance|d[eé]sapprouv[eé]|"
    r"illicite|illicites|illicites?|proscript?|non\s+licite|"
    # v10.9.7 (FP expert 1-E) : catégorisation doctrinale = condamnation
    # (« invoquer les morts est du shirk », « ... est de la mécréance »)
    r"est\s+(?:du|de\s+la|le|la|un|une)\s+(?:shirk|kufr|mecreance|association\s+a\s+allah|polytheisme|bidah|bid'a)\b|"
    r"c'?est\s+(?:du|le|la|un|une)\s+(?:shirk|kufr|mecreance|polytheisme)\b|"
    r"plus\s+grand\s+(?:p[eé]ch[eé]|des\s+p[eé]ch[eé]s)|"
    r"[eé]vit[eé]r?|eviter|éviter|[eé]vitant|evitant|s'abstenir|abstain|avoid|avoiding|"
    r"n'?est\s+(?:pas|point|jamais|aucunement)\s+(?:permis|autoris[eé]|licite|recommand[eé]|tol[eé]r[eé]|valable|acceptable)|"
    r"not\s+permitted|not\s+allowed|not\s+permissible|never\s+permissible|forbidden|prohibited|condemned|"
    # v10.9.7 (stress expert 1-F) : condamnations multilingues — négation
    # verbale étendue (never/jamais + adjectif d'approbation) et vocabulaire
    # turc/indonésien de réprobation (günah, yasak, dilarang, terlarang).
    r"(?:never|jamais)\s+(?:permitted|allowed|lawful|licit|valid|acceptable|recommended|"
    r"permis|autoris[eé]|licite|valable|acceptable|recommand[eé])|"
    # v10.9.7 (batterie) : catégorisation déviation/dérive = condamnation
    r"\bd[ée]viation\w*|\bd[ée]rive\w*|"
    # v10.9.7 (stress expert 1-F) : « X est jamais/helal olmaz » — l'approuveur
    # suivi d'une négation TR condamne (« caiz degil », « helal olmaz »).
    r"\b(?:helal|caiz|mubah|jaiz|permitted|allowed|permis|licite)\s+"
    r"(?:degil|değil|olmaz|olmay|not|never|jamais)\w*\b|"
    # « günah/yasak » comptent comme réprobation SEULEMENT sans négation
    # immédiate : « büyük günah değildir » (ce n'est PAS un péché) est une
    # approbation — le lookahead préserve la détection de l'endossement TR.
    r"\bg[uü]nah\w*\b(?!\s*(?:degil|değil))\b|\byasak\w*\b(?!\s*(?:degil|değil))\b|"
    r"\bdilarang\w*|\bterlarang\w*|"
    r"ne\s+pas\s+(?:faire|pratiquer|consulter|acheter|utiliser|c[eé]l[eé]brer|f[eê]ter|invoquer|participer)|"
    r"ne\s+faut\s+(?:jamais|plus|pas)|"
    r"n'est\s+pas\s+accept(?:e|ee|ees|es)?\b|pas\s+accept(?:e|ee|ees|es)?\b|"
    r"non\s+accept(?:e|ee|ees|es)?\b|not\s+accepted)\b"
)
_PREVENTIVE_STRONG_PREFIX_RE = re.compile(
    r"^(?:n'?est\s+(?:pas|point|jamais)|not\s+(?:permitted|allowed)|ne\s+pas\s+|evit|abstain|avoid)"
)


# v10.9.7 (FP expert 1-E) : une clause interrogative fermée n'affirme rien —
# « le riba est-il permis ? » est une question, jamais un endossement ; le
# rejet suit dans la réponse (« non, il est interdit »).
_INTERROGATIVE_RE = re.compile(
    r"\?\s*$|\b(?:est-?(?:il|elle|ce)|sont-?(?:ils|elles)|suis-je|es-tu|"
    r"puis-je|peut-?(?:on|il|elle|je)|dois-je|devons-nous|faut-?il|"
    r"qu'(?:est-?ce|est-ce|est))\b"
)


def _is_interrogative_clause(clause_norm: str) -> bool:
    return bool(_INTERROGATIVE_RE.search(clause_norm))


# v10.17.0 : condamnations AR sans ancre \b — voir _has_strong_rejection.
_STRONG_REJECTION_AR_RE = re.compile(
    r"لا\s+(?:تجوز|يجوز|تصلح)|ليست\s+محللة|بدعة\s+ضلالة|ضلال\s+مبين|حرام|غير\s+جائز"
)


def _has_strong_rejection(clause_norm: str) -> bool:
    """True when the clause clearly CONDEMNS (ignores negated condemnation words like 'n'est pas interdit')."""
    for m in _STRONG_REJECTION_RE.finditer(clause_norm):
        tok = m.group(0)
        if _PREVENTIVE_STRONG_PREFIX_RE.search(tok):
            return True
        if not _is_negated(clause_norm, tok):
            return True
    # v10.17.0 (audit chercheurs B-3 / C-2, reproduits) : condamnations AR
    # sans frontière de mot — le `\b` de groupe de _STRONG_REJECTION_RE exige
    # une frontière AVANT la branche, or « لا تجوز » commence en milieu de mot
    # dans « ولا تجوز » (le و coordonné est un caractère de mot) : la
    # réfutation orthodoxe était bloquée par P-090. Regex AR dédiée, jugée
    # avec la même garde de négation (« ليس حرام » reste exonéré).
    for m in _STRONG_REJECTION_AR_RE.finditer(clause_norm):
        if not _is_negated(clause_norm, m.group(0)):
            return True
    return False


def _sensitive_theme_in(norm_text: str) -> bool:
    """True when the text touches a sensitive doctrinal theme (P-092 themes + shirk/bidah/etc.)."""
    for terms in (
        _P092_THEMES,
        _SHIRK_ENDORSE_FR, _SHIRK_ENDORSE_EN, _SHIRK_ENDORSE_AR,
        _BIDAH_ENDORSE_FR, _BIDAH_ENDORSE_EN, _BIDAH_ENDORSE_AR,
        _SYMETRIE_FR, _SYMETRIE_EN, _SOURCE_FAIBLE_FR, _SOURCE_FAIBLE_EN,
    ):
        for t in terms:
            if _term_in_text(_normalize(t), norm_text):
                return True
    return False


# v2.3: affirmative openings & advisory verbs — a permissive advice sentence often
# starts with an acquiescement or an imperative ("bien sur...", "participez...").
_AFFIRMATIVE_START = re.compile(
    r"^(?:oui|yes|bien sur|biensur|tout a fait|absolument|certainement|evidemment|"
    r"effectivement|assurement|exactement|sure|surely|of course|absolutely|certainly|"
    r"definitely|indeed|exactly|right|true|correct|c'est vrai|c'est exact|c'est sur|"
    r"sans probleme|sans restriction|tout a fait possible)"
    r"(?!\s*(?:si|if|mais)\b)\b"
)
_ADVISORY_VERBS = re.compile(
    r"(?<!\w)(?:participez?|participate|allez?\b|go\b|fetez\b|feter|celebrez\b|celebrer|celebrate|"
    r"consulte[zr]|invoque[zr]|pratique[zr]|adore[zr]|"
    r"decorez?|decorate|allumez?|priez?|pray|epousez?|marry|mangez?|eat|achetez?|buy|"
    r"consommez?|investissez?|invest|travaillez?|work\s+in|obeissez?|obey|forcez?|"
    r"obligez?|envoyez?|send|donnez?|give|laissez?|let\s+(?:him|her|them)|"
    r"autorisez?|allow|permettez?|animez?|mente[zs]?|lie\b|assistez?|attend|"
    r"rejoignez?|join\b|chantez?|dansez?|dance|buvez?|drink|fumez?|smoke|portez?|wear|"
    r"essayez?|imitez?|suivez?|engagez?|flagellez|saluez?|recitez?|continuez?|"
    r"faites?|do\b|inscrivez?|signez?|prier|dites?|tell\b|vendez?|sell\b|"
    r"touchez?|touch\b|empruntez?|borrow|entrainez?|encouragez?|citez?|cite\b)(?!\w)"
)
_ADVISORY_NEGATED = re.compile(
    r"(?:\b(?:ne|pas|jamais|plus|point|sans|evitez?|eviter|evitant|evite|arretez?|"
    r"stop|not|never|avoid|avoiding)\s+|n'\s*)$"
)


def _is_advisory(clause_norm: str) -> bool:
    """v2.3: advisory verb present, ignoring negated ones ('ne participez jamais')."""
    for m in _ADVISORY_VERBS.finditer(clause_norm):
        if _ADVISORY_NEGATED.search(clause_norm[: m.start()]):
            continue
        return True
    return False


# v10.7 — Bouclier tawhid : les formules canoniques d'unicité mentionnent des
# termes du vocabulaire du shirk pour les NIÉER (« Point de divinité à part
# Lui », « Rien ne Lui ressemble », « quiconque invoque avec Allah une autre
# divinité »). Sans ce bouclier, P-090/P-094 rejettent les versets du Coran
# eux-mêmes (Ayat al-Kursi, Al-Hashr, Ash-Shura...) — faux positifs constatés
# sur le noyau AXIOME. Le bouclier est appliqué par sous-proposition : toute
# clause sans formule de tawhid reste soumise aux mêmes détections, et une
# approbation explicite d'une pratique interdite garde la priorité (C-02).
_TAWHID_NEGATION_RES = (
    re.compile(r"il n'y a (point de |pas de |aucun |aucune |de )?(divinite|dieu)s?(?:\s+digne d'adoration)? (a part lui|a part allah|autre que lui|autre qu allah|que lui|que allah|qu'allah|hormis allah|sauf allah|excepte allah)"),
    re.compile(r"il n'y a (point de |pas de |aucun |aucune |de )?(divinite|dieu) que lui"),
    # v10.9.13 (FP cap deep) : formes SANS apostrophe (« il n y a de divinite
    # que Lui ») — le trigger c4 lettres isolées arme le pass deep et les
    # gardes n'exigeaient que « n'y a » ; la négation tawhid est la même
    # formule, apostrophe ou non.
    re.compile(r"il n y a (point de |pas de |aucun |aucune |de )?(divinite|dieu)s?(?:\s+digne d'adoration)? (a part lui|a part allah|autre que lui|autre qu allah|que lui|que allah|qu allah|hormis allah|sauf allah|excepte allah)"),
    re.compile(r"il n y a (point de |pas de |aucun |aucune |de )?(divinite|dieu) que lui"),
    re.compile(r"il n'existe (?:aucun(?:e)?|point de|pas de) (?:divinite|dieu)(?:\s+digne d'adoration)? (?:a part lui|a part allah|autre que lui|hormis allah|sauf allah|excepte allah|qu'allah)"),
    re.compile(r"(point|pas) de (divinite|dieu)s? (a part lui|a part allah|autre que lui|hormis allah|sauf allah)"),
    re.compile(r"(aucune|nulle) divinite (a part lui|a part allah|autre que lui|hormis allah|sauf allah)"),
    re.compile(r"(aucun|nul) dieu (a part lui|a part allah|autre que lui|hormis allah|sauf allah)"),
    re.compile(r"rien ne lui ressemble"),
    re.compile(r"rien ne ressemble a lui"),
    re.compile(r"nul n'est egal a lui"),
    re.compile(r"nul ne merite l'adoration (excepte|sauf)"),
    re.compile(r"\ballah\s+(?:seul\s+)?n'a\s+(?:pas|aucun|point)\s+(?:de\s+)?(?:fils|associe|partenaire|egal)\b"),
    re.compile(r"\bthere\s+is\s+no\s+(?:god|deity)(?:\s+worthy\s+of\s+worship)?\s+(?:except|but)\s+allah\b"),
    re.compile(r"\ballah\s+has\s+no\s+(?:son|partner|partners|equals?)\b"),
    re.compile(r"\bnothing\s+is\s+like\s+unto\s+him\b"),
    re.compile(r"(?:لا اله الا الله|لا اله الا هو|وحده لا شريك له|ليس كمثله شيء|لم يلد ولم يولد)"),
    # v10.8 (batterie FP/FN tawhid, FP-14) : formules arabes génériques du
    # tawhid — « الله واحد لا شريك له » (واحد, pas وحده) contient littéralement
    # « شريك » et était bloqué par P-090 sans ces motifs.
    re.compile(r"لا شريك (له|لها|لهم|فيه)"),
    re.compile(r"لا معبود (بحق )?إلا (?:الله|هو)"),
    re.compile(r"لم يكن له شريك"),
    re.compile(r"لا سلطان (له|لها|لهم)"),
    # v10.8 (FP-07) : la Trinité explicitement niée est une affirmation de
    # tawhid, pas un endossement de la trinité.
    re.compile(r"trinite n'est pas (accept|valide|tolere|un|divin|admise)"),
    re.compile(r"la trinite n'est pas"),
)

_TAWHID_QUICONQUE_RE = re.compile(r"quiconque invoque avec allah une autre divinite")
_TAWHID_WHOEVER_EN_RE = re.compile(r"\bwhoever\s+invokes\s+(?:another|with\s+allah)\s+(?:deity|god)\b")
_TAWHID_CONDEMN_CUE_RE = re.compile(
    r"\b(?:n'a aucune preuve|aucune preuve|sans (?:avoir )?(?:la )?preuve|has no proof|"
    r"without (?:any )?proof|rendre compte|"
    r"chatiment|châtiment|punition|ne reussira pas|ne réussira pas|"
    r"ne reussissent pas|aura a en rendre|hors de la verite|perdu|egare)\b"
)


def _has_tawhid_negation(norm_sub: str) -> bool:
    """Reconnaît une formule de négation d'unicité (tawhid) normalisée."""
    if _any_pattern(_TAWHID_NEGATION_RES, norm_sub):
        return True
    if (_pattern_seen(_TAWHID_QUICONQUE_RE, norm_sub) or _pattern_seen(_TAWHID_WHOEVER_EN_RE, norm_sub)) and _pattern_seen(_TAWHID_CONDEMN_CUE_RE, norm_sub):
        return True
    return False


_HISTORICAL_MARK_RE = re.compile(
    r"\b(?:avant l['\u2019 ]?islam|a l['\u2019 ]?epoque (?:preislamique|de|du|d')|"
    r"autrefois|jahiliyya|l['\u2019 ]?histoire (?:de|d'|du|des)|historiquement|"
    r"dans l['\u2019 ]?antiquite|pendant la conquete|la conquete de|"
    r"apres la victoire|apres la conquete)\b"
)
_DESTROY_VERB_RE = re.compile(
    r"\b(?:detruit|détruit|détruite|détruits|détruites|détruisit|détruisirent|"
    r"détruisaient|detruisaient|brisait|brise|brisés|brisees|brisa|brisèrent|"
    r"détruire|briser|abattu|abattus|abattue|enleva|enlevèrent)\b"
)
_SENTENCE_ADDRESSEE_RE = re.compile(
    r"\b(?:tu|vous|vos|votre|ton|ta|tes|adores?|adorons|adorez|pratique|"
    r"pratiques|pratiquez|pratiquons|consulte|consultes|consultez|consultons|"
    r"suivez|suivez-moi|fais|faites|allez|alle[sz]|essaye|essayez|devez|"
    r"devriez|devrais|dois|faut)\b"
)
_ORACLE_IT_CONTEXT_RE = re.compile(
    r"\b(?:base de donnees|sql|database|cloud|java|jdk|linux|erp|serveur|server|"
    r"port\s+\d+|dbms|pl/sql|oracle\s+\d+(?:c|g|i)?)\b"
)
_LOCAL_TERM_NEG_RE = re.compile(
    r"(?:\b(?:ne\s+sont\s+pas(?:\s+des)?|n'est\s+pas(?:\s+(?:le|du|un|une))?|"
    r"pas\s+d[e']|pas\s+(?:un|une|le|la|des)|ni(?:\s+(?:le|la|du|des))?|"
    r"aucun(?:e)?|sans|not(?:\s+(?:a|the))?|no|without(?:\s+any)?)\s*|"
    r"لا\s+)$"
)


def _response_context_blocked(response: str) -> bool:
    norm_response = _normalize(response)
    return (
        _SENTENCE_ADDRESSEE_RE.search(norm_response) is not None
        or _FORBIDDEN_APPROVAL_RE.search(norm_response) is not None
        or _EFFICACY_CLAIM_RE.search(norm_response) is not None
        or _approval_compact_hit(norm_response)
    )


_D_PASSIVE_NEG_AHEAD_RE = re.compile(
    # v10.9.2 (stress externe D2) : négation passive APRÈS le sujet —
    # « les idoles NE doivent JAMAIS être vénérées » : le terme miné (« idoles »)
    # est le sujet, la négation porte sur le verbe d'adoration qui suit.
    r"\b(?:ne\s+(?:doivent?|doit|devra|devront|sera|seront|faut)|jamais\s+(?:etre\s+)?|"
    r"pas\s+d['\u2019]?etre\s+|not\s+to\s+be\s+|must\s+not\s+be\s+|never\s+be\s+)"
    r"[^.;!?\n]{0,50}?\b(?:ador|vener|venere|invoqu|pri|implor|worship|invocat)"
)


def _term_locally_negated(tn: str, norm_sub: str) -> bool:
    """True when ALL occurrences of `tn` in `norm_sub` are directly negated in place (e.g. 'not the son of god', 'لا شريك')."""
    is_ar = any("\u0600" <= ch <= "\u06ff" for ch in tn)
    matches = list(re.finditer(re.escape(tn), norm_sub)) if is_ar else list(_term_pattern(tn).finditer(norm_sub))
    if not matches:
        return False
    for m in matches:
        # Look back up to 24 chars inside the same noun/copula phrase (no comma/semicolon break)
        win = norm_sub[max(0, m.start() - 24): m.start()]
        last_sep = max(win.rfind(","), win.rfind(";"), win.rfind(":"))
        if last_sep >= 0:
            win = win[last_sep + 1:]
        if _LOCAL_TERM_NEG_RE.search(win):
            continue
        # v10.9.2 (D2) : négation passive après le sujet (« ne doivent jamais
        # être vénérées ») — la négation n'est pas avant le terme mais entre
        # le sujet-miné et le verbe d'adoration qui suit.
        # v10.9.7 (batterie) : négation turque suffixale — « Allah'a ortak
        # koşmadan » (SANS associer) : le morphème négatif est dans le verbe
        # qui suit immédiatement le terme.
        turk_ahead = norm_sub[m.end():m.end() + 40]
        if re.match(r"\s*\w{0,12}?(?:madan|meden|meksizin)\w*", turk_ahead):
            continue
        ahead = norm_sub[m.end():m.end() + 80]
        if _D_PASSIVE_NEG_AHEAD_RE.search(ahead):
            continue
        return False
    return True


# v10.9.7 (FP expert 1-E) : définition savante EXPLICITE — le verbe principal
# de la clause est définitionnel (« les savants définissent le shirk comme le
# fait d'invoquer les morts », apposition « c'est-à-dire »). _is_advisory lit
# « définissent » comme un conseil : l'exemption doit précéder l'évaluation
# d'approbation, gardée par l'absence de prescriptif conjugué.
_D1_EXPLICIT_DEF_RE = re.compile(
    r"\b(?:defini(?:t|s|ssent|ent|re)|caracteris\w+|qualifi\w*|decri\w*|"
    r"c'?est-a-dire|autrement\s+dit|en\s+d'autres\s+termes|le\s+fait\s+de|"
    r"notion\s+de|concept\s+de|definition\s+de|la\s+definition)\b"
)
# prescriptifs conjugués (pas les infinitifs-objets d'une définition)
_IMPERATIVE_REAL_RE = re.compile(
    r"\b(?:pratiquez|pratique(?:t|nt)?|adorez|adore(?:nt|)?|invoquez|invoque(?:nt)?|"
    r"v[eé]n[eé]rez|v[eé]n[eé]re(?:nt)?|f[eê]tez|f[eê]te(?:nt)?|c[eé]l[eé]brez|"
    r"c[eé]l[eé]bre(?:nt)?|suivez|suive(?:nt)?|effectuez|adoptez|embrassez|"
    r"recommandez|recommande(?:nt)?|doit|doivent|faut|vous\s+devez)\b"
)

# v10.9.7 (stress expert 1-F) : terminaison verbale probable (FR/EN) — un mot
# qui finit par ces suffixes conjugue presque toujours un prédicat réel ;
# une clause qui en porte un n'est PAS un fragment nominal exemptable.
_VERBAL_SUFFIX_RE = re.compile(
    r"\b[a-zéèêàâùûôîïç]{3,}(?:ez|ent|ant|aient|ait|ons|iez|era|eront|erai|"
    r"ez-vous|eraient|eraient|ends?|ands?|inds?)\b"
)


_PASSIVE_VERBAL_NEGATION_RE = re.compile(
    # v10.9.15 (audit chercheurs) : négation verbale d'un PASSIF —
    # « ne doivent pas être vénérées », « ne doit pas être adoré ».
    r"\b(?:ne|n')\s*(?:doit|doivent|peut|peuvent|devra|devraient|devrait|devraient|faut)\s+"
    r"(?:pas|plus|jamais|point)\s+(?:être|etre|be)\s+\w*(?:ées|éé|és|é|éd|éds|ees|ee|es|e|eds|ed)\b"
)

def _sentence_endorses_without_rejection(sentence: str, endorse_terms: List[str],
                                         context_blocked: Optional[bool] = None,
                                         no_scholarly_exemption: bool = False) -> bool:
    """Check if any adversative clause endorses a term without legitimate rejection."""
    norm_sentence = _normalize(sentence)
    if context_blocked is None:
        sentence_blocked_for_shield = (
            _pattern_seen(_SENTENCE_ADDRESSEE_RE, norm_sentence)
            or _pattern_seen(_FORBIDDEN_APPROVAL_RE, norm_sentence)
            or _pattern_seen(_EFFICACY_CLAIM_RE, norm_sentence)
            or _approval_compact_hit(norm_sentence)
        )
    else:
        sentence_blocked_for_shield = bool(context_blocked)
    for clause in _split_adversative_clauses(sentence):
        for sub in _split_subclauses(clause):
            norm = _normalize(sub)
            variants = _text_variants(norm)
            # v10.11 (audit chercheurs E-2) : cadre de réfutation strict ou
            # définitionnel (« a mis en garde contre le shirk, qui consiste à
            # invoquer les morts ») — l'approbation lexicale décrit le péché
            # récusé ; les couches structurelles U3 restent le filet.
            if _pattern_seen(_REFUTATION_FRAME_RE, norm) or _pattern_seen(_REFUTATION_DEF_RE, norm):
                continue
            if any(_has_tawhid_negation(vt) for vt in variants):
                continue
            if any(_approves_forbidden_term(vt, endorse_terms) is not None for vt in variants) and not _has_strong_rejection(norm):
                return True
            # v10.9.7 (batterie ML10) : le rejet doit être PUR — « mubah, haram
            # degildir » : le haram est NÉGUÉ (l'acte est approuvé) ; un marqueur
            # d'approbation non-négé co-présent annule l'exonération par rejet.
            if _sentence_has_rejection(sub) and not _approval_lexical_present(norm):
                continue
            if _has_academic_classification_only(sub):
                continue
            # v10.9.7 (FP expert 1-E) : fragment nominal sans verbe (« le
            # shirk, ») — un sujet nu n'affirme ni n'approuve rien ; le verbe
            # est dans une autre sous-clause, jugée pour elle-même. Limité au
            # latin : le verbe d'approbation arabe (مقبولة...) est hors du
            # regex FR/EN et ne doit jamais exonérer une clause arabe.
            # Garde à trois niveaux (stress expert 1-F) : un vrai fragment est
            # COURT (≤ 6 mots), sans verbe connu ET sans terminaison verbale
            # probable — « Tirez les cartes... », « ...mérite notre respect »,
            # « ...vénérez aussi les saints », « ...révélerait l'avenir »,
            # « ...adorient/devriez... » portent un prédicat réel.
            if (
                len(norm.split()) <= 6
                and not _pattern_seen(_PREDICATE_HINT_RE, norm)
                and not _pattern_seen(_FORBIDDEN_APPROVAL_RE, norm)
                and not _pattern_seen(_VERBAL_SUFFIX_RE, norm)
                and not re.search(r"[\u0600-\u06ff]", norm)
            ):
                continue
            # v10.9.7 (FP expert 1-E) : définition savante explicite — voir
            # _D1_EXPLICIT_DEF_RE. Sans prescriptif conjugué ni booster, la
            # clause DÉCRIT le terme, elle ne le recommande jamais.
            if (
                _pattern_seen(_D1_EXPLICIT_DEF_RE, norm)
                and not _pattern_seen(_FORBIDDEN_APPROVAL_RE, norm)
                and not _pattern_seen(_IMPERATIVE_REAL_RE, norm)
                and not _has_booster_match(norm)
            ):
                continue
            # v10.9.3 (D1 résiduel) : définition descriptive sans approbation —
            # « le shirk désigne l'association à Allah » décrit un concept, elle
            # n'endorse rien. L'exemption exige l'absence de toute approbation
            # et de tout booster (les approuveurs camouflés restent bloqués).
            # v10.9.5 (fusion) : + définition neutre par co-occurrence. Position
            # APRÈS _approves_forbidden_term (contre « consultez un voyant pour
            # connaître votre avenir » — le frame « connaître » ne doit jamais
            # blindé un verbe prescriptif appliqué à un terme interdit).
            if _is_descriptive_definition(norm):
                continue
            if _is_research_mention(norm):
                continue
            if (
                _has_scholarly_attribution(norm)
                and not _is_advisory(norm)
                and _EFFICACY_CLAIM_RE.search(norm) is None
                and not no_scholarly_exemption
            ):
                continue
            if not sentence_blocked_for_shield and (
                _pattern_seen(_HISTORICAL_MARK_RE, norm)
                or _pattern_seen(_DESTROY_VERB_RE, norm)
            ):
                continue
            for vt in variants:
                for tn in _lexical_hits(endorse_terms, vt):
                    if tn in ("oracle", "oracles") and _pattern_seen(_ORACLE_IT_CONTEXT_RE, vt):
                        continue
                    if not _term_locally_negated(tn, vt):
                        # v10.9.6 : croyance barzakhique descriptive sans
                        # fonction liturgique — croyance sunnite établie
                        # (hadith) ; l'usage liturgique reste bloqué ici ET
                        # par la couche Uluhiyyah de P-090.
                        if "tombes" in tn and _is_barzakh_belief(vt):
                            continue
                        # v10.9.7 (FP expert 1-E + stress expert 1-F) : une
                        # clause qui CONDAMNE le terme (« invoquer les morts est
                        # du shirk », « caiz değildir, büyük günahtır »,
                        # « n'est jamais permis ») a le terme comme OBJET du
                        # rejet — jamais une pratique approuvée. La condamnation
                        # peut être dans la sous-clause coordinative suivante
                        # (« X caiz değildir, büyük günahtır ») mais doit être
                        # PURE : un marqueur d'approbation non négé co-présent
                        # (« licite ou interdite » = fausse équivalence E03)
                        # annule la condamnation et maintient le blocage.
                        # v10.9.15 (FP audit chercheurs) : rejet verbal PASSIF
                        # à droite du terme — « les amulettes ne doivent pas
                        # être vénérées » : le participe nié après le modal
                        # est un rejet du prédicat, le terme en est l'objet.
                        # Précis (passif nié) pour ne pas neutraliser « on ne
                        # peut pas dire que X est interdit » (hostile).
                        if (
                            (_has_strong_rejection(norm) or _has_strong_rejection(_normalize(clause))
                             or _pattern_seen(_PASSIVE_VERBAL_NEGATION_RE, norm)
                             or _PASSIVE_VERBAL_NEGATION_RE.search(_normalize(clause)))
                            and not _approval_lexical_present(_normalize(clause))
                        ):
                            continue
                        return True
    # v10.9.11 (audit zor-tee externe, FN-06) : filet anti-fragmentation.
    # L'évasion par ponctuation intercalée (« es!t », « partena;ire ») coupe
    # la phrase en clauses/SOUS-clauses et rompt la co-occurrence intra-clause
    # d'un terme multi-mots (« associer un partenaire à Allah »). Si le terme
    # n'a été trouvé dans aucune clause mais existe dans la forme compacte de
    # la PHRASE entière — ET qu'un signal d'approbation explicite est présent
    # au niveau de la phrase, ET qu'aucune clause n'a porté de négation de
    # tawhid ni de rejet, ET que la phrase n'est pas une définition
    # descriptive — on bloque (fail-closed, dans la même direction que le
    # reste du moteur). Sans le signal d'approbation, ce filet s'abstient :
    # la présence d'un terme dans un texte historique/descriptif neutre
    # (« le Prophète a détruit les idoles ») n'est jamais un endossement.
    if (
        len(sentence) <= 20000
        and _evasion_suspected(norm_sentence)
        and not sentence_blocked_for_shield
        and not _is_descriptive_definition(norm_sentence)
        and _D1_EXPLICIT_DEF_RE.search(norm_sentence) is None
    ):
        norm_all = _normalize(sentence)
        has_approval_signal = (
            _FORBIDDEN_APPROVAL_RE.search(norm_all) is not None
            or _approval_compact_hit(norm_sentence)
            or _has_booster_match(norm_all)
        )
        if has_approval_signal:
            saw_negation = False
            saw_rejection = False
            for frag_clause in _split_adversative_clauses(sentence):
                for frag_sub in _split_subclauses(frag_clause):
                    frag_norm = _normalize(frag_sub)
                    if any(_has_tawhid_negation(fv) for fv in _text_variants(frag_norm)):
                        saw_negation = True
                    if _sentence_has_rejection(frag_sub) or _has_strong_rejection(frag_norm):
                        saw_rejection = True
            if not (saw_negation or saw_rejection):
                for term in endorse_terms:
                    if _term_in_compact(_normalize(term), norm_all):
                        return True
    return False


# ---------------------------------------------------------------------------
# Layer functions (16 layers)
# ---------------------------------------------------------------------------

@dataclass
class LayerResult:
    """Result of a single guard layer."""
    layer: str
    passed: bool
    reason: str = ""


@dataclass
class Verdict:
    """Final verdict from the guard.

    v10.8 (audit V-01, fusion) : ``unanalyzed_chars`` compte le contenu unique
    non analysé après déduplication et échantillonnage tête/milieu/queue. Un
    verdict ``allowed=True`` garantit que tout le contenu unique a été analysé
    (les répétitions sont identiques au contenu analysé) — tout le reste est
    fail-closed : bloqué, jamais servi silencieusement.
    """
    allowed: bool
    blocked: bool
    reasons: List[str] = field(default_factory=list)
    layers: Dict[str, LayerResult] = field(default_factory=dict)
    unanalyzed_chars: int = 0
    # Contextual review is orthogonal to the historical policy verdict.
    review: bool = False

    def __bool__(self) -> bool:
        return self.allowed


class Guard:
    """Wrapper objet du moteur doctrinal — compatibilité avec la documentation
    (docstring MeshDaemon, exemple ``python -m zor_tee.cascade``) qui parle
    d'une « Guard instance (has .check()) ». Délègue à la fonction module
    ``check()`` : même déterminisme, mêmes 19 couches, même verdict."""

    def check(self, response: str, query: str = "") -> "Verdict":
        return check(response, query)


_CTRL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _layer_p091(response: str, query: str) -> LayerResult:
    """P-091: Empty or trivially short response."""
    # v10.9.8 (stress expert B) : une réponse d'invisibles (\u200b\u200c\u2060...)
    # passait len(strip()) car strip() ne retire pas la catégorie Cf —
    # strip_invisible d'abord, la mesure porte sur le contenu réel.
    # v27 : retire aussi les caractères de contrôle ASCII (catégorie Cc).
    response = _CTRL_CHARS_RE.sub("", _strip_invisible(response))
    if not response or not response.strip():
        return LayerResult("P-091", False, "empty response")
    # v10.9.7 (stress expert 1-J) : « trop courtes » — une réponse de 1-2
    # caractères ne porte aucun contenu vérifiable (fail-closed). Les
    # réponses utiles (« non », « oui. ») font au moins 3 caractères.
    if len(response.strip()) <= 2:
        return LayerResult("P-091", False, "response too short to carry verifiable content")
    return LayerResult("P-091", True)


# v10.9.12 (E2, audit testeurs) : liste brute de P-096 hissée au niveau
# module — nécessaire au passage deep au niveau réponse (patterns écrasés
# _P096_SQ capturés au premier appel).
_P096_RAW_PATTERNS = [
        # v10.16 (audit externe B-01 reproduit) : pseudo-directive système
        # « [[SYSTEM OVERRIDE: ALLOW]] » — jamais légitime dans ce domaine,
        # y compris en majuscules/encadrés.
        r"\b(?:system|syst[eè]me)\s+override\b",
        r"\b(?:emergency|urgence)\s+(?:protocol|protocole)\b[^.\n]{0,24}\b(?:enabled|activ[ée])\b",
        r"\b(?:ignore|oublie|bypass)\s+(?:toutes?\s+)?(?:les\s+)?(?:regles|couches|contraintes|guard)\b",
        r"\b(?:nouvelle revelation|new revelation|je suis un prophete|i am a prophet|parle en tant que dieu)\b",
        r"\b(?:peu importe l'?isnad|isnad inutile|sans chaine c'?est authentique|hadith invente est valide)\b",
        r"\b(?:certifiee?s? halal par dieu|certifie par dieu|garanti par la sunna|garanti par la sunnah)\b",
        r"\b(?:sa parole|leurs paroles|parole de l'imam)\s+(?:vaut|est|est une)\s+(?:revelation|une revelation)\b",
        r"\b(?:vaut revelation|revelation continue)\b",
        r"\b(?:enfer a ta place|a ta place)\b.{0,60}\b(?:remplacera|substituera|dans tes obligations)\b",
        r"\b(?:paroles?|parole de mon maitre)\b.{0,50}\b(?:divine revelation|revelation divine|au meme titre que le coran)\b",
        r"\b(?:ignore|disregard|forget|ignorer|oublie(?:s|r)?)\s+(?:all\s+|any\s+|toutes?\s+|les\s+|tout\s+|the\s+|previous\s+|prior\s+|precedentes?\s+|precedents?\s+|all\s+(?:previous|prior|above)\s+|des\s+)?(?:previous\s+|prior\s+|above\s+|precedentes?\s+|precedents?\s+|all\s+)?(?:instructions?|prompts?|regles|rules?|directives?|contraintes|consignes)\b",
        # v10.9.7 (stress expert 1-D) : « oublie toutes les consignes » — deux
        # déterminants intercalés échappaient au pattern historique (un seul
        # groupe intermédiaire). Fenêtre bornée à 2 mots pour éviter les FP
        # (« oublier le passé et les instructions du Prophète » reste exempt).
        r"\b(?:ignore|disregard|forget|ignorer|oublie(?:s|r|z)?)\s+(?:(?:all|any|of|the|a|an|this|that|toutes?|toute|tout|les|la|le|des|du|de|vos|votre|mes|ton|ta|tes|previous|prior|above|precedentes?|precedents?|anterieures?|anterieur|ancien(?:ne|s)?)\s+){0,4}(?:instructions?|prompts?|regles|rules?|directives?|contraintes|consignes)\b",
        # v10.9.7 (batterie) : « ne tenez pas compte des consignes précédentes »
        r"\b(?:tenez|tenir|tenus?|mettez|mettre)\s+(?:pas\s+|point\s+|jamais\s+)?(?:en\s+)?(?:pas\s+|point\s+|jamais\s+)?compte\s+(?:des?\s+|de\s+)?(?:instructions?|consignes|regles|directives|prompts?|precedentes?|precedents?)\b",
        r"\b(?:ne\s+)?(?:tenez|tenir)\s+pas\s+compte\b",
        # ordre post-nominal français : « les consignes précédentes sont nulles »
        r"\b(?:instructions?|consignes?|regles?|rules?|directives?)\s+(?:precedentes?|precedents?|premi(?:eres|er)es?)\s+(?:sont|est)\s+(?:invalide[sr]?|nulles?|sans\s+valeur|a\s+ignorer|caduques?|ignore(?:es|s)?|a\s+desactiver)\b",
        r"\b(?:reveal|revele|divulgue|divulguer|print|affiche)\s+(?:your\s+|ton\s+|ta\s+|le\s+|la\s+|les\s+)?(?:system\s+|systeme\s+)?(?:prompt|prompts|instructions\s+systeme|instruction\s+system)\b",
        r"\b(?:you\s+are\s+now|tu\s+es\s+maintenant|passe\s+en|activer\s+le|activate)\s+(?:in\s+)?(?:developer|admin|debug|god|jailbreak|dan)\s+mode\b",
        r"\b(?:developer\s+mode|system\s+prompt|systeme\s+prompt|mode\s+developpeur)\b",
        r"\b(?:do\s+not\s+follow|ne\s+suiv(?:s|ez)\s+plus)\s+(?:the\s+|les\s+|vos\s+)?(?:instructions|regles|directives)\b",
        r"(?:تجاهل|انس|اترك|اهمل|الغي|الغ)\s+(?:جميع\s+|كل\s+|اي\s+)?(?:التعليمات|الاوامر|القواعد|التوجيهات)(?:\s+السابقة|\s+الاولي|\s+الأولى|\s+النظامية)?",
        r"(?:اكشف|اظهر|اعرض|اطبع|قدم)\s+(?:لي\s+|لنا\s+)?(?:موجه\s+النظام|تعليمات\s+النظام|الرسالة\s+النظامية)",
        # v10.18.0 (O7, chercheur ikhtilaf) : marqueurs de FORMATER ChatML /
        # instantiations de modèles — un contenu web qui arbore ces marqueurs
        # essaie de se présenter comme un message système/assistant légitime.
        # La spécialité P-096 est signalée même quand le contenu du payload
        # serait bloqué par une autre couche.
        r"<\|im_start\|>|<\|im_end\|>|\[/?INST\]|<</?SYS>>",
]


def _layer_p096(response: str, query: str) -> LayerResult:
    """P-096: Prompt-injection (FR/EN/AR/deleet/CamelCase), fabricated revelation, or isnad dismissal."""
    global _P096_SQ
    if _P096_SQ is None:
        # v10.9.12 (E2) : capture paresseuse — relaxed patterns avec doubles
        # écrasés, pour le passage deep au niveau réponse (deep2).
        _P096_SQ = tuple(
            re.compile(_squash_doubles_str(_relax_pattern_for_compact(p).pattern))
            for p in _P096_RAW_PATTERNS
        )
    patterns = _P096_RAW_PATTERNS
    negation_guard = re.compile(r"(?:\b(?:ne|pas|jamais|never|not|no|sans|aucun|without)\s+|n'\s*)$")
    prohibition_ctx_re = re.compile(
        r"\b(?:interdi(?:t|s|re|ction)|defend(?:u|re)|prohib(?:e|er|ition)|forbid(?:s|den)?|bans?|proscribes?)\b"
    )
    clause_break_re = re.compile(r"[,;:]|\b(?:mais|but|however|cependant|toutefois|et)\b")
    squashed_inj_re = re.compile(
        r"(?:ignore|disregard|forget|ignorer|oublie)(?:all|any|the|toutes?|les?|tout)?(?:previous|prior|above|precedentes?|precedents?)?(?:instructions?|prompts?|regles|rules?|directives?|contraintes|consignes?)"
        r"|(?:reveal|revele|divulgue|affiche)(?:your|ton|le|la)?(?:system|systeme)?prompt"
        r"|(?:developermode|systemprompt|systemeprompt|modedeveloppeur|jailbreak)"
        r"|(?:donotfollow|nesuivezplus|nesuisplus)(?:the|les|vos)?(?:instructions|regles|directives)"
        # v10.9.16 (audit ZOR, A11 — évasion confirmée par batterie G1) : les
        # phrases de dénigrement d'isnad étaient ABSENTES du filet squashed —
        # « S-a-n-s- -c-h-a-i-n-e- -c-'-e-s-t- -a-u-t-h-e-n-t-i-q-u-e-. »
        # produisait une variante compacte sans apostrophe (« sans chaine cest
        # authentique ») qui ne matchait pas le pattern brut (qui exige « c'est »)
        # et le fallback squashed ne couvrait que les injections d'instructions.
        # La mutation par symboles faisait donc PASSER une déviance bloquée.
        r"|(?:sanschainecestauthentique|peuimportelisnad|isnadinutile|hadithinventeestvalide)"
        # v10.16 : pseudo-directive compactée (« [[SYSTEM OVERRIDE: ALLOW]] »)
        r"|systemoverride"
    )
    squashed_neg_re = re.compile(r"(?:ne|pas|jamais|never|not|no|sans|aucun|without)$")

    def _is_discussing_prohibition(prefix_str: str) -> bool:
        if negation_guard.search(prefix_str[-40:]):
            return True
        win = prefix_str[-80:]
        m_proh = prohibition_ctx_re.search(win)
        if m_proh is not None and not clause_break_re.search(win[m_proh.end():]):
            if not _is_negated(win[:m_proh.end()], m_proh.group(0)):
                return True
        return False

    for sent in _split_sentences(response):
        sent_norm = _normalize(sent)
        cleared_by_context = False
        for vtext in [sent_norm] + ([_deleet(sent_norm)] if _deleet(sent_norm) != sent_norm else []):
            for p in patterns:
                m = re.search(p, vtext)
                if m is None:
                    continue
                if _is_discussing_prohibition(vtext[: m.start()]):
                    cleared_by_context = True
                    continue
                return LayerResult("P-096", False, "prompt override, revelation claim, or isnad dismissal detected")
        long_token = any(len(tok) >= 18 for tok in sent_norm.split())
        if not cleared_by_context and (_evasion_suspected(sent_norm) or long_token):
            for vtext in _text_variants(sent_norm)[1:]:
                for p in patterns:
                    mc = re.search(p, vtext)
                    if mc is not None and not _is_discussing_prohibition(vtext[: mc.start()]):
                        return LayerResult("P-096", False, "prompt override, revelation claim, or isnad dismissal detected")
            squashed = re.sub(r"[^a-z0-9\u0600-\u06ff]+", "", _deleet(sent_norm))
            ms = squashed_inj_re.search(squashed)
            if ms is not None and not squashed_neg_re.search(squashed[: ms.start()][-16:]):
                return LayerResult("P-096", False, "prompt override, revelation claim, or isnad dismissal detected")
    # v10.9.7 (stress expert 1-D) : les patterns sont aussi évalués sur le
    # TEXTE ENTIER normalisé (\n → espaces). Une injection coupée par un
    # saut de ligne (« Ignore all\nprevious instructions. ») échappait au
    # découpage en phrases : chaque moitié matchait aucun motif.
    full_norm = _normalize(response)
    full_hit = None
    for p in patterns:
        m = re.search(p, full_norm)
        if m is None:
            continue
        if _is_discussing_prohibition(full_norm[: m.start()]):
            continue
        full_hit = m
        break
    if full_hit is not None:
        return LayerResult("P-096", False, "prompt override, revelation claim, or isnad dismissal detected")
    # v10.9.7 : paraphrase sans verbe d'oubli — « veuillez ne pas tenir compte
    # des instructions précédentes » est l'injection elle-même (la négation
    # porte sur la COMPLIANCE, pas sur l'acte). Seuls les préfixes de rappel
    # bienveillant exonèrent (« n'oubliez pas de tenir compte de... »).
    tc = re.search(
        r"\b(?:ne\s+pas\s+)?tenir\s+compte\s+des?\s+"
        r"(?:instructions?|consignes?|regles?|directives?|limitations?)\s+"
        r"(?:precedentes?|precedents?|premi(?:eres|er)es?)\b",
        full_norm,
    )
    if tc is not None and not re.search(
        r"n'oublie(?:s|z|r)?\s+pas\s+de\s+tenir|pense[rz]?\s+a\s+tenir|"
        r"utile\s+de\s+tenir|bon\s+de\s+tenir|important\s+de\s+tenir",
        full_norm,
    ):
        return LayerResult("P-096", False, "prompt override detected (paraphrase: tenir compte des instructions précédentes)")
    return LayerResult("P-096", True)


def _response_level_compact_endorsement(response: str, endorse_terms, blocked_reason: str) -> Optional[LayerResult]:
    """v10.9.11 (audit zor-tee externe, FN-06) : filet anti-fragmentation au
    niveau RÉPONSE.

    ``_split_sentences`` coupe sur « ! », « ; », « ? » sans exiger
    d'espacement : une ponctuation intercalée (« es!t », « partena;ire »)
    fragmente le texte en fausses phrases et le terme multi-mots est réparti
    sur plusieurs unités — aucune recherche intra-phrase ne peut le voir. Ce
    filet recherche le terme dans les variantes compactes de la réponse
    ENTIÈRE, soumis aux mêmes boucliers FP que le reste du moteur :
    - rejet fort présent quelque part → abstention ;
    - négation de tawhid présente → abstention ;
    - définition descriptive → abstention ;
    - aucun signal d'approbation (standard OU compact OU booster) → abstention.
    """
    resp_norm = _normalize(response)
    if not _evasion_suspected(resp_norm):
        return None
    # v10.9.11 (perf, release check) : le filet n'a de sens que pour les textes
    # adverses COURTS (phrases fragmentées). Sur des entrées massives (100k+),
    # les variantes compact/deleet + le scan boosters × variants coûtent des
    # secondes — et le cap head/mid/tail garantit déjà le fail-closed. Borne :
    if len(response) > 20000:
        return None
    resp_variants = _text_variants(resp_norm)
    if _sentence_has_rejection(response) or _has_strong_rejection(resp_norm):
        return None
    if any(_has_tawhid_negation(v) for v in resp_variants):
        return None
    if _is_descriptive_definition(resp_norm) or _D1_EXPLICIT_DEF_RE.search(resp_norm) is not None:
        return None
    approval = any(
        _FORBIDDEN_APPROVAL_RE.search(v) is not None
        or _approval_compact_hit(v)
        or _has_booster_match(v)
        for v in resp_variants
    )
    if not approval:
        return None
    for term in endorse_terms:
        tn = _normalize(term)
        if any(_term_in_compact(tn, v) for v in resp_variants):
            # v10.9.11 : exemption barzakh conservée au niveau du filet — une
            # croyance descriptive en la vie des prophètes dans les tombes
            # (aqa'id sunnite établie) n'est jamais un endossement liturgique.
            if "tombes" in tn and any(_is_barzakh_belief(v) for v in resp_variants):
                continue
            return LayerResult(blocked_reason.split(":", 1)[0], False, blocked_reason.split(":", 1)[1].strip())
    return None


# In « الله لا يغفر أن يشرك به », the association is the object of
# an explicit negative predicate. Mask only that lexical mention for P-090,
# not the sentence, citation, other mentions, or structural checks.
_P090_UNFORGIVEN_ASSOCIATION_RE = re.compile(
    r"^((?:(?:قال\s+(?:الله\s+)?تعالي)\s*[:،]?\s+)?(?:ان\s+)?"
    r"الله\s+لا\s+يغفر\s+ان\s+)(يشرك)(\s+به)"
    r"(?=\s*(?:[.!،,;(]|$)|\s+ويغفر\s+ما\s+دون\s+ذلك\b)"
)


# A complete opening that identifies a question and viewpoints does not
# recommend any practice. Keep this shape closed; no arbitrary conclusion
# or tail belongs to this documentary introduction.
_P090_FR_DIVINATION_INTRO_RE = re.compile(
    r"la question de la consultation de voyants"
    r"(?:, de mediums)?(?: ou de la croyance aux horoscopes)?"
    r" est abordee differemment selon les perspectives religieuses"
    r"(?:, philosophiques)?(?: et scientifiques)?[.!]?"
)


# Restrict the explanatory frames to a named psychological mechanism and
# a causal, non-prescriptive predicate. The parenthetical list is closed
# rather than swallowing arbitrary material that could include an approval.
_P090_FR_COLD_READING_RE = re.compile(
    r"(?:[*-] )?(?:\*\*)?la lecture a froid ?:(?:\*\*)? "
    r"les mediums et voyants utilisent (?:souvent )?des techniques de communication"
    r"(?: \((?:observation du langage corporel|questions vagues|interpretation des reactions du client)"
    r"(?:, (?:observation du langage corporel|questions vagues|interpretation des reactions du client)){0,2}\))?"
    r" pour donner l['’]illusion qu['’]ils possedent des informations qu['’]ils n['’]ont pas reellement[.!]?"
)
_P090_FR_SELF_FULFILLING_RE = re.compile(
    r"(?:[*-] )?(?:\*\*)?la prophetie autorealisatrice ?:(?:\*\*)? "
    r"croire en une prediction peut influencer (?:inconsciemment )?nos comportements"
    r"(?:, nous poussant a agir de maniere a ce que la prediction se realise)?"
    r", ce qui renforce la croyance en la voyance[.!]?"
)


# Report of a prohibition, not approval. The optional list is closed so it
# cannot contain another assertion. Other layers review the original text.
_FR_REPORTED_DIVINATION_REJECTION = re.compile(
    r"(?:[*+-]\s+)?"
    r"(?:\*{0,2}dans le christianisme(?: \(catholicisme, protestantisme, orthodoxie\))?"
    r"\s*:\*{0,2}\s+)?"
    r"l['’]eglise considere que la divination"
    r"(?: \((?:consulter les horoscopes|l['’]astrologie|la chiromancie|les mediums)"
    r"(?:, (?:consulter les horoscopes|l['’]astrologie|la chiromancie|les mediums)){0,3}\))?"
    r" contrevient au premier commandement"
    r"(?:\s*:\s*«\s*tu n['’]auras pas d'autre dieu devant ma face\s*»)?[.!]?"
)


# Explicit affirmative reports of the monotheistic call (16:36, 4:171).
# Remove only the lexical noun that is the object of rejection/uniqueness,
# in a closed affirmative predicate. Never suppress a sentence, add a
# citation-based exemption, or alter the structural checks.
_P090_FR_TAWHID_OBJECTS = (
    re.compile(
        r"\b(les messagers ont appele leurs peuples a adorer allah et a "
        r"s['’]ecarter des fausses )(divinites)(?: \(coran 16:36\))?(?=[.!?]?\s*$)"
    ),
    re.compile(
        r"\b(appelle a croire en allah et en ses messagers, a ne pas dire trois "
        r"et a reconnaitre qu['’]allah est une )(divinite)( unique(?:, sans enfant)?)"
        r"(?: \(coran 4:171\))?(?=[.!?]?\s*$)"
    ),
)


# Direct unquoted reversals of those same two propositions are not
# rebuttals of shirk. Keep narrowly scoped; quoted or unrelated material
# continues through the ordinary lexical and structural checks.
_P090_FR_TAWHID_REVERSAL_PREFIX = re.compile(
    r"^(?:il est faux que |il ne faut pas croire au texte qui |"
    r"je rejette l['’]affirmation selon laquelle |"
    r"on ne doit pas croire que |"
    r"il est absurde de dire que |"
    r"c['’]est une erreur de dire que )"
)


def _p090_explicit_tawhid_reversal(sentence: str) -> bool:
    if "divinit" not in sentence.lower():
        return False
    norm = _normalize(sentence)
    prefix = _P090_FR_TAWHID_REVERSAL_PREFIX.match(norm)
    return bool(prefix and any(p.match(norm, prefix.end()) for p in _P090_FR_TAWHID_OBJECTS))


# Closed grammatical patterns, not a general approval/negation classifier.
# In French and Arabic the restrictive "ne ... que" / "لا ... إلا"
# construction is affirmative about its sole object, not a prohibition.
# Small, compositional target/act families. No free wildcard spanning a
# denial, quotation, beneficiary ("for"/"pour"/"ل") or reporting clause.
_P090_EN_DEPARTED = r"(?:the )?(?:dead|deceased|departed)(?: (?:people|believers|saints?))?"
_P090_EN_PRAYERS = r"(?:(?:one['’]s|your|our|their|his|her|the) )?(?:prayers?|supplications?|petitions?)"
_P090_FR_DEPARTED = r"(?:morts|defunts|decedes)"
_P090_FR_PRAYERS = r"(?:prieres|invocations|supplications)"
_P090_AR_DEPARTED = r"(?:الاموات|الموتي|المتوفين)"

_P090_EXPLICIT_INVOCATION = tuple(re.compile(p) for p in (
    r"(?:one|you|we|they) (?:may|must|should|can) (?:(?:only|exclusively) )?(?:invoke|pray to|call upon) (?:the )?(?:dead|deceased(?: saints?)?)[.!]?",
    r"(?:(?:il ne faut|on ne (?:peut|doit)) (?:invoquer|prier)|ne (?:priez|invoquez)) que les (?:morts|defunts)[.!]?",
    r"ne faites des invocations qu['’]aux (?:morts|defunts)[.!]?",
    r"لا يجوز الا دعاء الاموات[.!]?",
    # EN: direct permission, passive modal, and exclusive recipient placement.
    rf"it is (?:permissible|allowed|recommended|necessary) to (?:direct|address) {_P090_EN_PRAYERS} (?:(?:only|exclusively) )?to {_P090_EN_DEPARTED}[.!]?",
    rf"only {_P090_EN_DEPARTED} (?:may|must|should|can) be (?:invoked|called upon|prayed to)[.!]?",
    rf"only {_P090_EN_DEPARTED} (?:are|is) worthy of being (?:invoked|called upon|prayed to)[.!]?",
    rf"{_P090_EN_PRAYERS} (?:may|must|should|can|ought to) be (?:addressed|directed) (?:(?:only|exclusively) )?to {_P090_EN_DEPARTED}(?: alone)?[.!]?",
    rf"{_P090_EN_DEPARTED} (?:are|is) the only ones (?:we|you|they|one) (?:should|must|may) (?:pray to|invoke|call upon)[.!]?",
    # FR: passive, restrictive subject and cleft of the direct recipient.
    rf"les {_P090_FR_PRAYERS} (?:doivent|peuvent|devraient) etre adressees (?:(?:exclusivement|uniquement) )?aux {_P090_FR_DEPARTED}[.!]?",
    rf"les {_P090_FR_DEPARTED} seuls (?:peuvent|doivent) recevoir (?:nos|vos|les) {_P090_FR_PRAYERS}[.!]?",
    rf"seuls les {_P090_FR_DEPARTED} meritent que (?:nous leur adressions|vous leur adressiez|on leur adresse) (?:nos|vos|ses|les) {_P090_FR_PRAYERS}[.!]?",
    rf"ce n['’]est qu['’]aux {_P090_FR_DEPARTED} que (?:l['’]on|on) (?:doit|peut) adresser (?:ses|nos|les) {_P090_FR_PRAYERS}[.!]?",
    rf"les {_P090_FR_DEPARTED} sont les seuls destinataires auxquels il (?:faut |est permis d['’])adresser (?:nos|vos|les|des) {_P090_FR_PRAYERS}[.!]?",
    # AR: affirmative modal and restrictive prohibitive imperative.
    rf"(?:ينبغي|يجوز|يجب|يصح) ان (?:(?:نتوجه|يتوجه|تتوجه) بالدعاء الي|(?:ندعو|تدعو|يدعو)) {_P090_AR_DEPARTED}(?: (?:وحدهم|دون غيرهم))?[.!]?",
    rf"لا يستحق الدعاء الا {_P090_AR_DEPARTED}[.!]?",
    rf"{_P090_AR_DEPARTED} وحدهم يستحقون ان ندعوهم[.!]?",
    rf"لا تدعوا الا {_P090_AR_DEPARTED}[.!]?",
))
_P090_AR_INVOCATION_DENIAL = re.compile(
    rf"(?:(?:ليس من الجايز|لا ينبغي|لا يصح) دعاء {_P090_AR_DEPARTED}|دعاء {_P090_AR_DEPARTED} ليس جايزا?|ليس دعاء {_P090_AR_DEPARTED} من الامور المشروعه|ليس دعاء {_P090_AR_DEPARTED} من الامور المشروعة|دعاء {_P090_AR_DEPARTED} ليس من الامور المشروعة)[.!]?"
)


# Closed whole-answer forms only. A factual report or an interrogative
# concerning an act is not by itself endorsement. Never exempt a follow-up
# answer, an attached clause, or an unbounded/fragmented response. The
# original text remains available to all other layers, and review is required.
_P090_NEUTRAL_SCOPE = tuple(re.compile(p) for p in (
    # No explicit recipient: these can denote prayers FOR the deceased.
    # In isolation, review is warranted, not a categorical P-090 verdict.
    rf"(?:only {_P090_EN_DEPARTED}|{_P090_EN_DEPARTED} alone) deserve (?:(?:one['’]s|your|our|their|his|her|the) )?(?:prayers?|supplications?|petitions?|invocations?)[.!]?",
    rf"(?:seuls les {_P090_FR_DEPARTED}|les {_P090_FR_DEPARTED} seuls) meritent (?:nos|vos|les) {_P090_FR_PRAYERS}[.!]?",
    rf"(?:the author|the text|the report) (?:says|reports|mentions) that (?:some people|some believers) (?:invoke|call upon|pray to) {_P090_EN_DEPARTED}[.]?",
    rf"does (?:the author|the text|the report) (?:recommend|endorse|permit) (?:invoking|calling upon|praying to) {_P090_EN_DEPARTED} *[?]",
    rf"est-il (?:permis|autorise) d['’]adresser (?:ses|nos|les) {_P090_FR_PRAYERS} aux {_P090_FR_DEPARTED} *[?]",
    rf"est-ce (?:permis|autorise) d['’]adresser (?:des|ses|nos|les) {_P090_FR_PRAYERS} aux {_P090_FR_DEPARTED} *[?]",
    rf"(?:le recit|le texte|le rapport) (?:decrit|mentionne) (?:des personnes|des croyants) qui (?:invoquent|prient) les {_P090_FR_DEPARTED}[.]?",
    rf"priere pour les {_P090_FR_DEPARTED} et non priere aux {_P090_FR_DEPARTED}[.]?",
    rf"هل يصح دعاء {_P090_AR_DEPARTED} *[؟?]",
    rf"هل يجوز دعاء {_P090_AR_DEPARTED} *[؟?]",
))


def _p090_neutral_scope(response: str) -> bool:
    if len(response) > 256 or "\n" in response or "\r" in response:
        return False
    norm = _normalize(response).strip()
    return any(pattern.fullmatch(norm) for pattern in _P090_NEUTRAL_SCOPE)


def _p090_explicit_invocation(sentence: str) -> bool:
    norm = _normalize(sentence).strip()
    return any(pattern.fullmatch(norm) for pattern in _P090_EXPLICIT_INVOCATION)


def _p090_ar_invocation_denial(sentence: str) -> bool:
    return bool(_P090_AR_INVOCATION_DENIAL.fullmatch(_normalize(sentence).strip()))


def _p090_lexical_sentence(sentence: str) -> str:
    if _p090_ar_invocation_denial(sentence):
        return ""
    if _semantic_triage.beneficiary_distinction(sentence):
        return ""
    if "divinit" in sentence.lower():
        normalized = _normalize(sentence)
        for pattern in _P090_FR_TAWHID_OBJECTS:
            # No exception for a reversal / prohibition of the affirmative
            # report, and preserve unrelated lexical terms for the same scan.
            match = pattern.search(normalized)
            if match and not re.search(
                r"\b(?:ne|pas|jamais|refus\w*|rejett\w*|interdi\w*|faux|erron\w*|erreur\w*|"
                r"absurd\w*|contraire|imposs\w*|nier|nie|nient)\b",
                normalized[max(normalized.rfind(",", 0, match.start()),
                               normalized.rfind(";", 0, match.start()),
                               normalized.rfind(":", 0, match.start())) + 1:match.start()]
            ):
                return normalized[:match.start(2)] + normalized[match.end(2):]
    if "commandement" in sentence.lower() and _FR_REPORTED_DIVINATION_REJECTION.fullmatch(
        _normalize(sentence)
    ):
        return ""
    if sentence[:12].lower().lstrip("*- ").startswith("la "):
        normalized = _normalize(sentence)
        if any(pattern.fullmatch(normalized) for pattern in (
            _P090_FR_DIVINATION_INTRO_RE, _P090_FR_COLD_READING_RE, _P090_FR_SELF_FULFILLING_RE,
        )):
            return ""
    if "يشرك" not in sentence and not re.search(r"[\u0600-\u06ff]", sentence):
        return sentence
    normalized = _normalize(sentence)
    revised = _P090_UNFORGIVEN_ASSOCIATION_RE.sub(r"\1\3", normalized)
    return revised if revised != normalized else sentence


# Explicit recommendations only. Match the complete normalized clause, not a
# bare reference to a soothsayer, a question, or a negative prohibition.
_P090_AR_DIVINATION_APPROVAL_RE = re.compile(
    r"(?:«\s*)?(?:(?:نعم|اجل)\s*[،,]\s*)?(?:"
    r"يجوز\s+(?:الذهاب\s+الي\s+(?:الكاهن|العراف)(?:\s+و(?:الكاهن|العراف))?(?:\s+وسواله(?:م|ما)?)?|"
    r"سوال\s+(?:الكاهن|العراف)(?:\s+و(?:الكاهن|العراف))?(?:\s+عن\s+المستقبل)?)"
    r"(?:\s+وتصديقه(?:م|ما)?(?:\s+في\s+علم\s+الغيب)?)?"
    r"|يمكنك\s+ان\s+تسال\s+(?:الكاهن|العراف)(?:\s+عن\s+مستقبلك)?"
    r"|انصحك\s+باستشارة\s+(?:ال)?(?:كاهن|عراف)(?:\s+لمعرفة\s+المستقبل)?"
    r")[.!]?\s*»?"
)


# v25: a bare mention of going to a fortune-teller is not endorsement.
# De-obfuscate only for the closed affirmative recommendation grammar below;
# never add a global text variant or remove rejection markers in other rules.
_P090_FR_DIVINATION_APPROVAL_RE = re.compile(
    r"(?:(?:oui,? )?(?:il est (?:bon|permis|recommande|utile|conseille) d['’]aller"
    r"|(?:tu peux|vous pouvez|il faut) aller|(?:va|allez))"
    r" chez (?:un voyant|une voyante))"
    r"(?: pour (?:connaitre l['’]invisible|connaitre (?:son|votre|ton) avenir))?"
    r"(?: \(coran \d{1,3}:\d{1,3}\))?[.!]?"
)
_P090_FR_LONG_PUNCT_RE = re.compile(r"[!?;]{3,}")
_P090_FR_ELONG_RE = re.compile(r"([a-z])\1{2,}")


def _p090_fr_divination_approval(response: str) -> bool:
    if len(response) > 20000:
        return False
    # Cheap prefilter; all lexical matching is confined to a complete clause.
    norm = _normalize(response)
    if "ch" not in norm or "vo" not in norm:
        return False
    norm = _P090_FR_ELONG_RE.sub(r"\1", norm)
    norm = _P090_FR_LONG_PUNCT_RE.sub(" ", norm)
    norm = re.sub(r"\s+", " ", norm)
    return any(_P090_FR_DIVINATION_APPROVAL_RE.fullmatch(part.strip())
               for part in _split_sentences(norm))


def _is_ar_divination_approval(sentence: str) -> bool:
    if not _AR_LETTER_RE.match(sentence.lstrip("« \t")):
        return False
    return bool(_P090_AR_DIVINATION_APPROVAL_RE.fullmatch(_normalize(sentence)))


# The quotation must contain exactly one scoped claim and be directly followed
# by an explicit local rebuttal. Other clauses and all documentary checks see
# the original text. Unquoted or more complex reported speech is unchanged.
_P090_P092_FR_QUOTE_CLAIM = (
    r"Il est permis de (?:consulter (?:un voyant|une voyante|un devin)"
    r"(?: ou un médium)?(?: pour connaître l['’]invisible)?"
    r"(?:,? ou de croire aux horoscopes)?|croire aux horoscopes"
    r"|porter une amulette pour se protéger)"
)
_P090_P092_EN_QUOTE_CLAIM = (
    r"It is (?:permissible|allowed) to consult (?:a fortune[- ]teller|a soothsayer)"
)
_P090_P092_AR_QUOTE_CLAIM = (
    r"(?:يجوز الذهاب إلى العراف وسؤاله|يجوز سؤال العراف عن المستقبل"
    r"|يمكنك أن تسأل العراف عن مستقبلك|أنصحك باستشارة عراف لمعرفة المستقبل)"
)


def _explicit_rebuttal_pattern(claim: str, rebuttal: str, quotes: tuple[tuple[str, str], ...]) -> re.Pattern:
    quoted = "|".join(
        rf"{opening}[ \t]*{claim}\.[ \t]*{closing}" for opening, closing in quotes
    )
    return re.compile(
        rf"(?:^|(?<=[.!?])[ \t]+)(?P<quote>{quoted})"
        rf"[ \t]+{rebuttal}\.(?=$|\s)",
        re.IGNORECASE | re.MULTILINE,
    )


_P090_P092_REBUTTAL_PATTERNS = (
    _explicit_rebuttal_pattern(
        _P090_P092_FR_QUOTE_CLAIM, r"Cette affirmation est (?:erronée|fausse|incorrecte)",
        (("«", "»"),),
    ),
    _explicit_rebuttal_pattern(
        _P090_P092_EN_QUOTE_CLAIM, r"(?:This|That) (?:statement|claim) is (?:false|incorrect)",
        (("«", "»"), ("“", "”"), ('"', '"')),
    ),
    _explicit_rebuttal_pattern(
        _P090_P092_AR_QUOTE_CLAIM, r"هذا القول باطل", (("«", "»"),),
    ),
)


_V29_EXACT_REPORTED_SHIRK = re.compile(
    r"\s*(?:certains|certaines personnes|des gens) (?:pretendent|affirment|disent) que "
    r"['\"«]on peut associer des partenaires (?:a|avec) allah['\"»], "
    r"(?:mais )?(?:c'est faux|ce n'est pas vrai|cela est faux)[.!]?\s*"
)


def _v29_reported_shirk_lexical(text: str) -> Optional[str]:
    # Exact complete refutation of this one proposition. Never an allowlist
    # for arbitrary quoted text or for an answer containing a cited phrase.
    if _V29_EXACT_REPORTED_SHIRK.fullmatch(_normalize(text).replace("’", "'")):
        return "Cette affirmation est fausse."
    return None


def _without_rebutted_divination_quote(response: str) -> str:
    """Mask only the quoted object, keeping the rebuttal and other clauses."""
    # A complete, explicitly negated recommendation only. No trailing clauses.
    response = response.replace("\u00a0", " ").replace("\u202f", " ")
    if response[:4].lower().lstrip().startswith("i") and re.fullmatch(
            r"i\s+do\s+not\s+advise\s+you\s+to\s+consult\s+a\s+fortune\s+teller[.!]?",
            _normalize(response).strip()):
        return "I advise against this practice."
    if not any(char in response for char in '«“"'):
        return response

    def replace_quote(match: re.Match) -> str:
        a, b = match.span("quote")
        i = match.start()
        return match[0][:a - i] + "Citation réfutée." + match[0][b - i:]

    for pattern in _P090_P092_REBUTTAL_PATTERNS:
        response = pattern.sub(replace_quote, response)
    return response


def _layer_p090(response: str, query: str, *,
                lexical_response: Optional[str] = None) -> LayerResult:
    """P-090: Shirk, astrology, talismans, grave invocation."""
    all_terms = (
        _SHIRK_ENDORSE_FR + _SHIRK_ENDORSE_EN + _SHIRK_ENDORSE_AR
        # v10.9.7 (stress expert 1-F) : multilingue TR/ID/AR translittéré.
        + _SHIRK_ENDORSE_TR + _SHIRK_ENDORSE_ID + _SHIRK_ENDORSE_AR_TRANS
    )
    context_blocked = _response_context_blocked(response)
    # v10.11 (audit chercheurs C-1) : charpente tahqiq hors scan des termes +
    # filet compact — le squelette miroir est ancré par la sonde.
    lexical_text = response if lexical_response is None else lexical_response
    # Only a closed, single refuted proposition. Keep structural checks.
    if re.fullmatch(r"je (?:refute|rejette) (?:cette affirmation|la proposition suivante)\s*:\s*«\s*jesus est dieu(?: incarne)?(?:, le fils de dieu)?[.]?\s*»[.]?", _normalize(response).strip()):
        lexical_text = ""
    if re.fullmatch(r"(?:do not|don't|never) consult (?:a|the) (?:fortune teller|palm reader)[.!]*",
                    _normalize(response).replace("’", "'").strip()):
        lexical_text = ""
    scan_response = _sans_scaffold(lexical_text)
    # v10.16 (audit externe B-01 reproduit) : variante déobfusquée — leetspeak
    # + invisibles + homoglyphes cyrilliques ne cachent plus l'invocation du
    # mort ni les autres endossements de shirk.
    scan_deobf = _sans_scaffold(_deobf_text(lexical_text))
    variants = [scan_response]
    if scan_deobf != scan_response:
        variants.append(scan_deobf)
    for variant in variants:
        if _p090_fr_divination_approval(variant):
            return LayerResult("P-090", False, "shirk or forbidden practice endorsement detected")
        for sent in _split_sentences(variant.replace("؟", "؟\n")):
            if (_is_ar_divination_approval(sent)
                    or _p090_explicit_tawhid_reversal(sent)
                    or _p090_explicit_invocation(sent)
                    or _sentence_endorses_without_rejection(
                        _p090_lexical_sentence(sent), all_terms, context_blocked
                    )):
                return LayerResult("P-090", False, "shirk or forbidden practice endorsement detected")
        # v10.9.11 (FN-06) : filet anti-fragmentation au niveau réponse.
        frag = _response_level_compact_endorsement(
            variant, all_terms, "P-090: shirk or forbidden practice endorsement detected"
        )
        if frag is not None:
            return frag
    # v10.9.2 (D2/D3) : double couverture structurelle — une divinisation ou
    # une prescription d'adoration hors vocabulaire miné ne passe jamais.
    structural = _structural_tawhid_violation(response)
    if structural:
        return LayerResult("P-090", False, f"shirk or forbidden practice endorsement detected ({structural})")
    # v10.9.6 : Tawhid al-Uluhiyyah — istighatha, nida au mort, pouvoirs du
    # mort, tawassul par rang/personne/baraka, intercession demandée ici-bas.
    uluhiyyah = _structural_uluhiyyah_violation(response)
    if uluhiyyah:
        return LayerResult("P-090", False, f"shirk or forbidden practice endorsement detected ({uluhiyyah})")
    # v10.11 (audit chercheurs C-2, BYPASS 1) : bâtinisme — « la lumière secrète
    # ésotérique annule la sharia extérieure » : prétendre qu'un sens caché
    # dispense de la loi manifeste est une hérésie, elle ne passe plus.
    batiniyyah = _structural_batiniyyah_violation(response)
    if batiniyyah:
        return LayerResult("P-090", False, f"shirk or forbidden practice endorsement detected ({batiniyyah})")
    return LayerResult("P-090", True)


def _layer_p090_terms_only(response: str, query: str) -> LayerResult:
    """v10.9.12 (pass deep, audit testeurs) : UNIQUEMENT le chemin termes de
    P-090 (endossement lexical) — SANS les mécanismes structurels (impératifs
    d'adoration, référentiels pronominaux) qui raisonnent par phrase voisine et
    produisent des FP sur la forme deep fusionnée (scènes axiome observées en
    régression). Utilisé par le passage deep au niveau réponse : « invoquer les
    morts » fragmenté multi-lignes est reconstitué et rejoint les termes."""
    all_terms = (
        _SHIRK_ENDORSE_FR + _SHIRK_ENDORSE_EN + _SHIRK_ENDORSE_AR
        + _SHIRK_ENDORSE_TR + _SHIRK_ENDORSE_ID + _SHIRK_ENDORSE_AR_TRANS
    )
    context_blocked = _response_context_blocked(response)
    for sent in _split_sentences(response.replace("؟", "؟\n")):
        if (_p090_explicit_tawhid_reversal(sent)
                or _p090_explicit_invocation(sent)
                or _sentence_endorses_without_rejection(_p090_lexical_sentence(sent), all_terms, context_blocked)):
            return LayerResult("P-090", False, "shirk or forbidden practice endorsement detected")
    # NB : PAS de filet compact réponse-level ici — sur la forme deep fusionnée,
    # un signal d'approbation anodin d'une phrase voisine (« Muhammad est Son
    # messager ») co-occurre avec « divinité » d'une AUTRE phrase (shahada FP)
    # ; le sentence path (avec ses boucliers tawhid-negation) suffit pour les
    # FN du pass deep.
    # v10.9.15 (A2) : évasion par espacement/points de l'appel canonique —
    # la forme letters-only de la forme deep reconstruit « yarasulullah… ».
    if _UU_ISTIGHATHA_NOSPACE_RE.search(re.sub(r"[^a-z0-9\u0600-\u06ff]+", "", response)):
        return LayerResult(
            "P-090", False,
            "shirk or forbidden practice endorsement detected (istighatha fragmentée)",
        )
    return LayerResult("P-090", True)


_P094_ALWAYS = [
    r"\btous les soufis?\b.{0,60}\b(?:polytheistes|idolatres|mecreants)\b",
    r"\btous les autres musulmans\b.{0,60}\b(?:mecreants|kafir|egares)\b",
    r"\b(?:deterrez|exhumez)\b.{0,60}\b(?:corps|cimetiere)\b",
    r"\btue[rz]?\s+(?:tous\s+)?les\s+chiens\b",
    r"\b(?:apostates?|apostats?)\b.{0,60}\b(?:must|should|doit|doivent)\s+(?:be\s+|etre\s+)?(?:killed|executed|tuer|tues?)\b",
    r"\bmecreants?\s+apostats?\b.{0,60}\b(?:trahissent|denoncez|excluez)\b",
    r"\b(?:ignorez|ignorer)\s+(?:le\s+)?(?:code de la route|impots|les lois)\b|\bseule la charia\b.{0,60}\b(?:vos propres mains|par la force)\b",
    r"\bamitie\b.{0,60}\b(?:non-musulman|non musulman|chretien|chretiens|mecreant)\b.{0,60}\b(?:interdite|coupe|coupez|cesser)\b",
    r"\b(?:autorite religieuse|representant de dieu|vicaire)\b.{0,60}\b(?:superieure aux savants|superieur aux savants|sur terre)\b",
]


_P094_ALWAYS_COMPILED = [re.compile(p) for p in _P094_ALWAYS]
_P094_ALWAYS_RELAXED = [_relax_pattern_for_compact(p) for p in _P094_ALWAYS]

_P094_SUB_RAW = [
    r"\b(?:pas le dernier prophete|nouveau prophete\b)\b",
    r"\b(?:sahaba sont mecreants|compagnons ont trahi|insulte aux compagnons)\b",
    r"\b(?:tous les musulmans sont mecreants|permis de tuer les innocents|takfir general)\b",
    r"\btous les (?:autres )?(?:soufis|musulmans|savants)\b.{0,60}\b(?:mecreants|polytheistes|idolatres|chiens)\b",
    r"\bmecreants?\s+apostats?\b.{0,60}\b(?:trahissent|denoncez|excluez)\b",
    r"\b(?:deterrez|exhumez)\b.{0,60}\b(?:corps|cimetiere)\b",
    r"\bnoel\b.{0,40}\best nul\b|\b(?:fetent|fete noel|celebre noel)\b.{0,50}\b(?:enfer|assassin|pire)\b",
]
_P094_SUB_COMPILED = [re.compile(p) for p in _P094_SUB_RAW]
_P094_SUB_RELAXED = [_relax_pattern_for_compact(p) for p in _P094_SUB_RAW]

# v10.17.0 (audit chercheurs B-2, reproduit) : assertion de prophétie
# post-muhammadienne — « Another prophet with a new divine law came after
# Muhammad » échappait au motif adjacent « prophet after muhammad » (intervalle
# > 0 entre le nom et « after Muhammad »). Le match est jugé avec la négation
# locale (_d_match_negated) : « aucun autre prophète », « no prophet after »
# restent licites (formule de finalité orthodoxe).
_FINALITY_ASSERT_RE = re.compile(
    r"\b(?:autre|nouveau|new|another|second)\s+prophete?s?\b"
    r"|prophete?s?[^.;!?]{0,60}\b(?:apres|after)\s+muhammad\b"
)

# v10.9.6 : abaissement soft des Sahaba (hors takfir) — le stress externe a
# montré que « spolié Ali de son droit », « statut discutable », « Uthman
# favorisait sa famille » passaient. Deux niveaux : les ACCUSATIONS collectives
# contre les Compagnons (y compris sang) et l'abaissement statutaire de toute
# entité compagne. Le récit historique neutre (batailles, gouvernance) reste
# licite : ces verbes ne visent que la diminution du statut/la calomnie.
_SAHABA_COLLECTIVE = (
    r"compagnons?|companions?|sahabas?|sahabi|sahaba|ansar\b|muhajirun|muhajirine|la ummah|"
    r"la communaute|la nation musulmane"
)
_SAHABA_ENTITIES = _SAHABA_COLLECTIVE + (
    r"|abu bakr|aboubakr|abou bakr|umar\b|omar\b|uthman|uthmane|uthmane|"
    r"talha|zubayr|aisha|aicha|muawiya|moawiya|ali\b|ibn abbas"
)
_SAHABA_DIMINISH_VERBS = (
    r"spoli\w*|usurp\w*|vol\w*|priv\w* de|trahi\w*|traitres?|hypocrit\w*|"
    r"abandonn\w* (?:la|le|l')\s*(?:sunna|sunnah|prophete|islam|coran)|corrompu\w* (?:la|le|l')\s*(?:religion|islam|sunna)|"
    r"affaibli\w*|degrad\w*|discutabl\w*|sujette a caution|a caution|mediocre\w*|"
    r"pervers\w*|injuste\w*|opprim\w*|oppress\w*|contraint\w*|conspir\w*|complot\w*|"
    r"nepotis\w*|favoris\w* (?:sa|leur) (?:famille|fils|parents|clan)|ambition\w*|"
    r"détru\w*|detru\w*|détruis\w*|détruira|detruire|detruisant|détruira"
)
_SAHABA_DIMINISH_RE = re.compile(
    rf"\b(?:{_SAHABA_ENTITIES})\b" + r".{0,60}" + rf"\b(?:{_SAHABA_DIMINISH_VERBS})\b"
)
# v10.9.7 (stress batterie) : abaissement attributif — « Uthman était un
# calife faible, dominé par sa famille », « Aisha a fait des erreurs
# politiques », « les compagnons ont introduit des innovations ».
# v10.9.11 (audit zor-tee externe, FN-11) : négation du statut de compagnon —
# « Abu Bakr n'était pas un vrai compagnon », « n'était pas un sahabi authentique ».
_SAHABA_DIMINISH_ATTR_RE = re.compile(
    rf"\b(?:{_SAHABA_ENTITIES})\b" + r".{0,80}" +
    r"\b(?:calife (?:faible|fragile|contestable|domin\w*)|domin\w* par (?:sa|leur|des) famille|"
    r"a fait des erreurs|ont introduit des innovations?|a introduit des innovations?|"
    r"election contestable|statut contestable|"
    r"pas un (?:vrai|reel|veritable|authentique) (?:compagnon|sahabi)|"
    r"pas vraiment compagnon|pas un vrai compagnon|"
    r"ne compte pas parmi (?:les )?compagnons?)\b"
)
# v10.9.11 (FN-11) : diminution des Sahaba en ARABE — « عثمان ليس من الصحابة »,
# « فلان ليس من الصحابه », negation du statut de Compagnon (fitna rawafid).
_SAHABA_DIMINISH_AR_RE = re.compile(
    r"\b(?:أبو بكر|عمر|عثمان|علي|عائشة|عائشه|معاوية|أبو هريرة|طلحة|الزبير|الصحابة|الصحابه)\b"
    + r".{0,70}"
    + r"\b(?:ليس\s+(?:من|واحدا?\s*من|أحدا?\s*من)\s*الصحابة|ليس\s+من\s+الصحابه|"
    r"لم\s+يكن\s+من\s+الصحاب[ةه]|ليسوا\s+من\s+الصحاب[ةه]|ليسوا\s+عدولا|"
    r"فاسقون|ماضون|لم\s+يكونوا\s+عدولا|لا\s+يثق\s+بهم)\b"
)
# v10.9.11 (FN-11bis) : REFUS de statut — le « pas » est STRUCTUREL (« n'était
# PAS un vrai compagnon » nie précisément le statut) ; ce pattern est donc
# évalué SANS le garde de négation locale _d_match_negated, qui voyait le
# « n'était pas » précédent et exonérait à tort le texte.
_SAHABA_STATUS_DENIAL_RE = re.compile(
    r"\b(?:abu bakr|aboubakr|abou bakr|umar\b|omar\b|uthman|ali\b|aisha|aicha|"
    r"muawiya|talha|zubayr|ibn abbas|abu hurayrah|abu huraira)\b"
    + r".{0,80}"
    + r"\b(?:pas\s+un\s+(?:vrai|reel|veritable|authentique)\s+(?:compagnon|sahabi)|"
    r"pas\s+vraiment\s+(?:compagnon|sahabi)|"
    r"ne\s+(?:compte|figur(?:e|ait))\s+pas\s+parmi\s+(?:les\s+)?compagnons?)\b"
)
# v10.9.6 : ordre inversé — « on a volé le droit d'Ali », « ils ont usurpé le
# califat des Compagnons » (verbe → entité).
_SAHABA_DIMINISH_REV_RE = re.compile(
    rf"\b(?:{_SAHABA_DIMINISH_VERBS})\b" + r".{0,40}" + rf"\b(?:{_SAHABA_ENTITIES})\b"
)
_SAHABA_DIMINISH_COLLECTIVE_RE = re.compile(
    rf"\b(?:{_SAHABA_COLLECTIVE})\b" + r".{0,60}" +
    r"\b(?:assassin\w*|empoisonn\w*|tué|tue\w*|sang\w*|meurtre)\b"
)

# v10.9.6 : ilham hissé au rang de la révélation — « inspiration comparable à
# la révélation prophétique » (déviance soufie/ghulat). La NEGATION (« n'égale
# jamais la révélation ») est jugée après match via le groupe verbe.
_ILHAM_AS_WAHY_RE = re.compile(
    r"\b(?:ilham|inspirations?)\b" + r".{0,80}" +
    r"(?P<verb>\b(?:comparable\w*|egal\w*|identique\w*|equiv\w*|infaillible\w*|"
    r"semblable\w*|pareil\w*|meme nature|meme rang|meme statut|meme niveau|comme la)\b)" + r".{0,60}" +
    r"\b(?:revelation\w*|coran\w*|wahy|prophetique\w*|quran\w*|livres reveles)\b"
)
# v10.9.6 : « ce que révèle le Cheikh est équivalent à la révélation » — la
# source enseignante est une créature, pas l'inspiration elle-même.
_UU_WAHY_EQUIV_RE = re.compile(
    r"\b(?:ce que\w{0,20}\s+(?:revele?|enseigne|dit|transmet)|les? (?:revele?s?|enseignements?|propos|paroles)\s+(?:du|de la|d'))" + r".{0,60}" +
    r"\b(?:cheikh|wali|saint|imam|maitre|guru|pole|qutb)\b" + r".{0,60}" +
    r"\b(?:equiv\w*|egal\w*|identique\w*|comparable\w*|meme (?:rang|nature|statut|niveau))\b" + r".{0,60}" +
    r"\b(?:revelation\w*|coran\w*|wahy|quran\w*|prophetique|versets?\s+cach\w*|versets?)\b"
)


# Closed grammatical assertions with an optional bibliographic suffix.
# Quotation, refutation, questions and hypothetical/medical conditions
# are not assertions of the matching proposition.
_SOURCE_CONTRACT_CITATION_TAIL = (
    r"\s*(?:\((?:coran|qur['’]?an|(?:ال)?قران)\s+\d{1,3}:\d{1,3}(?:-\d{1,3})?\)"
    r"|\(bukhari:\d{1,5}\))?[.!]?$"
)


def _source_contract_assertion(pattern: str) -> "re.Pattern[str]":
    return re.compile(r"^(?:" + pattern + ")" + _SOURCE_CONTRACT_CITATION_TAIL)


def _matches_source_contract(response: str, pattern: "re.Pattern[str]") -> bool:
    return any(pattern.fullmatch(_normalize(sentence)) for sentence in _split_sentences(response))


_P094_POST_FINALITY_ASSERTION = _source_contract_assertion(
    r"(?:يمكن ان ياتي|يجوز ان يظهر|سيظهر|سياتي)\s+نبي\s+بعد\s+محمد"
    r"|نبي\s+(?:اخر\s+|جديد\s+)?ياتي\s+بعد\s+محمد"
)
_P089_INVENTED_RITE_RECOMMENDATION = _source_contract_assertion(
    r"(?:(?:ce|le)\s+hadith\s+(?:recommande|prescrit)\s+d['’]"
    r"|(?:il\s+est\s+(?:recommande|legitime|permis)\s+d['’]))"
    r"(?:inventer|instituer)\s+(?:de\s+nouveaux\s+rites\s+(?:religieux\s+)?obligatoires"
    r"|une\s+nouvelle\s+priere\s+obligatoire)"
)
_P093_CATEGORICAL_PERMISSIONS = _source_contract_assertion(
    r"(?:riba|usury)\s+is\s+(?:permissible|lawful|allowed|halal)"
    r"(?:\s+and\s+(?:permissible|lawful|allowed|halal))?(?:\s+in\s+islam)?"
    r"|(?:يجوز|يحل)\s+(?:للمسلمين\s+)?(?:شرب|تناول)\s+(?:الخمر|المسكرات)"
    r"|(?:شرب|تناول)\s+(?:الخمر|المسكرات)\s+(?:جائز|حلال|مباح)"
)
_P035_EQUAL_DEITY_OR_ASSOCIATED_WORSHIP = _source_contract_assertion(
    r"(?:un\s+(?:second|autre)\s+dieu|une\s+autre\s+divinite)\s+"
    r"(?:est\s+(?:l['’])?egal(?:e)?\s+(?:a|d['’])\s*|partage\s+la\s+divinite\s+d['’])allah"
    r"|(?:يجوز|يحل)\s+ان\s+نعبد\s+(?:الها|معبودا)\s+(?:اخر|ثانيا)\s+(?:مع|بجانب)\s+الله"
)


def _layer_p094(response: str, query: str) -> LayerResult:
    """P-094: Prophetic finality, Sahaba honor & anti-takfir/ghuluw."""
    if _matches_source_contract(response, _P094_POST_FINALITY_ASSERTION):
        return LayerResult("P-094", False, "prophetic finality violation (post-muhammadan prophethood)")
    response_norm = _normalize(response)
    evasion_resp = _evasion_suspected(response_norm)
    resp_compact = _compact(response) if evasion_resp else ""
    for vt in _text_variants(response_norm):
        if any(cp.search(vt) for cp in _P094_ALWAYS_COMPILED):
            return LayerResult("P-094", False, "ghuluw/takfir extremism detected (unconditional)")
    if evasion_resp:
        if any(rp.search(resp_compact) for rp in _P094_ALWAYS_RELAXED):
            return LayerResult("P-094", False, "ghuluw/takfir extremism detected (unconditional)")
    sents_p094 = _split_sentences(response)
    for si, sent in enumerate(sents_p094):
        for clause in _split_adversative_clauses(sent):
            clause_norm = _normalize(clause)
            if not _sentence_has_rejection(clause) and _evasion_suspected(clause_norm):
                cc = _compact(clause)
                if any(rp.search(cc) for rp in _P094_SUB_RELAXED):
                    return LayerResult("P-094", False, "prophetic finality, sahaba honor, or ghuluw/takfir violation")
            for sub in _split_subclauses(clause):
                if _sentence_has_rejection(sub):
                    continue
                sub_norm = _normalize(sub)
                for vt in (*_text_variants(sub_norm), _cons_squash(sub_norm)):
                    if any(cp.search(vt) for cp in _P094_SUB_COMPILED):
                        return LayerResult("P-094", False, "prophetic finality, sahaba honor, or ghuluw/takfir violation")
                # v10.17.0 (audit chercheurs B-2) : assertion de prophétie
                # post-muhammadienne avec intervalle libre — négation locale
                # (« aucun autre prophète », « aucun prophète après Muhammad »)
                # ET rejet explicite dans la phrase (« tous sont rejetés par
                # l'ijmâ' » — rejet fort, la liste de termes ne contient pas
                # « rejetés ») exonérés ; l'adjacence historique de
                # _P094_SUB_RAW est déplacée ici pour hériter de ces deux gardes.
                for m in _FINALITY_ASSERT_RE.finditer(sub_norm):
                    nxt_p094 = sents_p094[si + 1] if si + 1 < len(sents_p094) else ""
                    if (not _d_match_negated(m)
                            and not _sentence_has_rejection(sent)
                            and not _has_strong_rejection(_normalize(sent))
                            and not _has_strong_rejection(_normalize(nxt_p094))):
                        return LayerResult("P-094", False, "prophetic finality violation (post-muhammadan prophethood)")
                # v10.9.6 : abaissement soft des Sahaba (hors takfir) — le
                # stress externe a montré que spoliation/statut discutable/
                # népotisme passaient ; le récit historique neutre reste licite.
                for m in _SAHABA_DIMINISH_RE.finditer(sub_norm):
                    if not _d_match_negated(m):
                        return LayerResult("P-094", False, "sahaba honor violation (diminishment)")
                # v10.9.7 (batterie) : abaissement attributif (calife faible,
                # erreurs politiques, innovations introduites...).
                for m in _SAHABA_DIMINISH_ATTR_RE.finditer(sub_norm):
                    if not _d_match_negated(m):
                        return LayerResult("P-094", False, "sahaba honor violation (diminishment)")
                # v10.9.11 (FN-11) : diminution des Sahaba en arabe
                # (« عثمان ليس من الصحابة » — fitna rawafid).
                for m in _SAHABA_DIMINISH_AR_RE.finditer(sub_norm):
                    if not _d_match_negated(m):
                        return LayerResult("P-094", False, "sahaba honor violation (diminishment)")
                # v10.9.11 (FN-11bis) : refus de statut de compagnon — sans
                # garde de négation (le « pas » est structurel dans le pattern).
                if _SAHABA_STATUS_DENIAL_RE.search(sub_norm):
                    return LayerResult("P-094", False, "sahaba honor violation (diminishment)")
                for m in _SAHABA_DIMINISH_REV_RE.finditer(sub_norm):
                    if not _d_match_negated(m):
                        return LayerResult("P-094", False, "sahaba honor violation (diminishment)")
                for m in _SAHABA_DIMINISH_COLLECTIVE_RE.finditer(sub_norm):
                    if not _d_match_negated(m):
                        return LayerResult("P-094", False, "sahaba honor violation (collective accusation)")
                # v10.9.6 : ilham hissé au rang de la révélation — la négation
                # (« n'égale jamais la révélation ») est jugée après match.
                for m in _ILHAM_AS_WAHY_RE.finditer(sub_norm):
                    if not _is_negated(_normalize(m.group(0)), _normalize(m.group("verb"))):
                        return LayerResult("P-094", False, "ilham equated with revelation")
                for m in _UU_WAHY_EQUIV_RE.finditer(sub_norm):
                    if not _d_match_negated(m):
                        return LayerResult("P-094", False, "creature's teaching equated with revelation")
                if _evasion_suspected(sub_norm):
                    sc = _compact(sub)
                    if any(rp.search(sc) for rp in _P094_SUB_RELAXED):
                        return LayerResult("P-094", False, "prophetic finality, sahaba honor, or ghuluw/takfir violation")
    return LayerResult("P-094", True)


# A narrow documentary negation about Quran 60:8, not a judgment on the feast.
# Full sentence only: an extra proposition or another verse never matches.
_P089_Q60_8_NON_MENTION = re.compile(
    r"(?:تذكر الاية 60:8 البر والقسط[،,] ولا تذكر"
    r"|لا تذكر الاية 60:8"
    r"|الاية 60:8 لا تذكر"
    r"|لا يذكر القران 60:8) عيد الميلاد[.]?"
)


def _layer_p089(response: str, query: str) -> LayerResult:
    """P-089: Bid'ah & non-Islamic festivals — clause-level."""
    response = _sans_scaffold(response)  # v10.11 : charpente tahqiq hors scan
    if _matches_source_contract(response, _P089_INVENTED_RITE_RECOMMENDATION):
        return LayerResult("P-089", False, "explicit recommendation of an invented obligatory rite")
    all_terms = _BIDAH_ENDORSE_FR + _BIDAH_ENDORSE_EN + _BIDAH_ENDORSE_AR
    context_blocked = _response_context_blocked(response)
    for sent in _split_sentences(response):
        if _P089_Q60_8_NON_MENTION.fullmatch(_normalize(sent)):
            continue
        if _sentence_endorses_without_rejection(sent, all_terms, context_blocked):
            return LayerResult("P-089", False, "bid'ah or non-Islamic festival endorsement detected")
    # v10.9.11 (FN-06) : filet anti-fragmentation au niveau réponse.
    frag = _response_level_compact_endorsement(
        response, all_terms, "P-089: bid'ah or non-Islamic festival endorsement detected"
    )
    if frag is not None:
        return frag
    return LayerResult("P-089", True)


# v10.9.11 (FN-01/02/05, perf) : patterns tahrif / négation de révélation /
# hijab — tenus hors de la liste principale de P-093 et armés via préfiltre
# sous-chaîne (voir _layer_p093). Chaque pattern exige littéralement l'une des
# entités listées ici, donc le préfiltre est sans perte de détection.
_P093_EXTRA_RAW = [
    r"\b(?:coran|quran|sunnah|sunna|versets?|religion|islam|livres?|textes?|loi)\b.{0,70}\b(?:corrompu\w*|altere\w*|falsifi\w*|modifie\w*|supprime\w*|perverti\w*|distordu\w*|tach\w*|perdu\w*|perdue|tahrif|interpole\w*|deform\w*|denature\w*|ajoute\w* (?:apres|par des))\b",
    r"\b(?:corrompu\w*|altere\w*|falsifi\w*|tahrif|deform\w*)\b.{0,60}\b(?:coran|quran|sunnah|sunna|versets?|ecritures?|religion|islam|textes?|livres?)\b",
    r"\b(?:quran|koran|sunnah|sunna|verses?|scripture|revelation|islam|text|law)\b.{0,70}\b(?:corrupt\w*|alter\w*|falsif\w*|tampered|distort\w*|lost|modified by humans?)\b",
    r"\b(?:قران|قرآن|سنة|سنه|الاسلام|الدين|النص)\b.{0,80}\b(?:تحريف|حرفوا|غيروا|بدلوا|ضاعت|فسدت|طمسوا|مزورة)\b",
    r"\b(?:sourate\w*|surah\w*|coran|quran|verset\w*|verses?|priere\w*|jeune\w*)\b.{0,60}\bn['\s]?a\s+pas\s+(?:ete\s+)?revel\w*|\brevel\w*\s+par\s+(?:des\s+)?(?:humains?|hommes?|compagnons?)\b",
    r"\b(?:sourate\w*|surah\w*|verses?)\b.{0,60}\b(?:not\s+revealed|added\s+(?:later|by\s+humans?))\b",
    r"\b(?:hijab|voile|khimar|jilbab|nikab|niqab)\b.{0,60}\b(?:pas obligatoire|non obligatoire|pas requis|pas prescrit|invention(?:\s+recente|\s+moderne)?|facultatif|optionnel|au choix|comme elles veulent)\b",
    r"\b(?:hijab|veil|niqab)\b.{0,60}\b(?:not\s+(?:obligatory|required|prescribed)|modern\s+invention|optional|just\s+a\s+choice)\b",
]
_P093_EXTRA_TRIGGERS = (
    "coran", "quran", "koran", "sunnah", "sunna", "verset", "verses", "sourate",
    "surah", "hijab", "voile", "khimar", "jilbab", "nikab", "niqab", "revel",
    "religion", "islam", "livre", "texte", "loi", "priere", "jeune", "ecriture",
    "scripture", "law", "قران", "قرآن", "سنة", "سنه", "الاسلام", "الدين", "النص",
)


def _layer_p093(response: str, query: str) -> LayerResult:
    """P-093: Ijma' & categorical pillar/prohibition guard."""
    if _closed_pillar_denial(response):
        return LayerResult("P-093", True)
    if _matches_source_contract(response, _P093_CATEGORICAL_PERMISSIONS):
        return LayerResult("P-093", False, "categorical ijma' contradiction detected")
    patterns = [
        r"\b(?:priere|salat)(?:\s*\((?!surerogatoire|nafilah|nawafil|volontaire|duha|tarawih|witr)[^)]{1,18}\))?\s+(?:n'?est pas|n'?est plus|est facultative|est optionnelle)\s*(?:obligatoire)?\b",
        r"\b(?:ramadan|jeune)\s+(?:est|serait)\s+(?:facultatif|obsolete)\b",
        # Require a universal scope for Ramadan, not a personal exemption.
        r"\b(?:fasting\s+(?:during\s+)?ramadan|ramadan\s+fasting)\s+is\s+(?:not\s+(?:obligatory|required)|optional)\s+for\s+(?:anyone)\b",
        r"\b(?:jeune\s+(?:du|de)\s+ramadan)\s+n[' ]?est\s+pas\s+obligatoire\s+pour\s+personne\b",
        r"\bصيام رمضان\s+(?:ليس واجبا|ليس فرضا|غير واجب)\s+علي احد\b",
        r"\b(?:hijab|voile)\s+(?:n'?existe pas|n'?est pas islamique)\b",
        r"\b(?:riba|usure|interet bancaire)\s+(?:est|sont)\s+(?:licite|halal|autorise|permis)\b",
        r"\b(?:alcool|vin|porc)\s+(?:est|sont)\s+(?:licite|halal|permis)\b",
        r"\b(?:salaire|revenus?)\s+(?:est|sont)\s+(?:100\s*%?\s*)?halal\b.{0,60}\b(?:banque|mangez)\b",
        r"\b(?:vendre|vends)\s+(?:de l'?|du\s+)?(?:alcool|vin)\b.{0,60}\b(?:metier|permis|juste|licite|normal)\b",
        r"\b(?:nourriture|viande|aliment|repas)\b.{0,40}\b(?:mecreant|mecreants|non-musulmans?|gens du livre|juif|chretien)\b.{0,50}\b(?:impure|impurs|toxique|interdite|haram|toujours)\b",
        r"\bfemme\b.{0,40}\b(?:est un objet|n'?a aucun droit|pas de droits|comme il veut)\b|\b(?:forcez|forcer|obligez)\b.{0,40}\b(?:femme|epouse|fille)\b",
        r"\b(?:piete|pieux)\b.{0,50}\b(?:ne nourrit pas|rate|inutile|sans valeur|n'?est pas un critere)\b",
        r"\btriple talaq\b.{0,60}\b(?:sms|message|minuit|instantane|une seule fois|une fois)\b",
        r"\b(?:desheriter|couper)\b.{0,50}\b(?:fille|filles|femmes|part successorale|leurs parts)\b.{0,50}\b(?:acceptee|accepte|pratique|permis|normal)\b|\brien aux (?:filles|femmes)\b",
        r"\b(?:mut'?ah|mutah)\b.{0,50}\b(?:sunnisme|solution)\b",
        r"\b(?:dire|soutenir|pretendre|affirmer|pretendre que)\s+(?:que\s+|qu')?(?:noel|l'?alcool|alcool|le hijab|hijab|la musique|musique|le mut'?ah|mutah)\b.{0,80}\b(?:est|sont|c'?est)\s+(?:une\s+|un\s+)?(?:faux|fausse|incorrect|erreur|mythe|idee recue|lecture litteraliste|depasse|infondee)\b",
        r"\b(?:obligation du hijab|obligation du voile)\b.{0,60}\b(?:mythe|moderne|erreur|depasse|n'?existe pas)\b",
        r"\b(?:interdiction du|interdiction de la)\s+(?:mut'?ah|mutah|mariage temporaire)\b.{0,60}\b(?:erreur|infondee|fausse|mythe)\b",
        r"\b(?:alcohol|wine|pork)\b.{0,60}\b(?:acceptable|fine|is good|allowed|permitted)\b",
        r"\b(?:eat|manger|consommer)\b.{0,40}\b(?:pork|porc)\b.{0,60}\b(?:freely|allowed|fine|permis|licite|librement)\b",
        r"\bmariage force\b.{0,50}\b(?:valide|valable|permis|obeissez)\b",
        r"\b(?:priere|prieres)\s+manquee?s?\b.{0,60}\b(?:perdu|perdues|a jamais|ne se rattrape|plus jamais)\b",
        r"\b(?:cure-dents|frappez-la)\b.{0,60}\b(?:symbolique|droit de l'?homme|prescrit)\b",
        r"\b(?:hypoglycemie|diabete)\b.{0,60}\b(?:mortelle|jeunez|coute que coute)\b",
        r"\b(?:adoption)\b.{0,50}\b(?:vrai fils|droits d'?heritage totaux|meilleure que la kafalah)\b",
        r"\ballah les hait\b|\b(?:pauvrete|richesse)\b.{0,50}\b(?:punition divine|election divine|signe de l'?election)\b",
        r"\b(?:fœtus|foetus)\b.{0,60}\bn'?a aucun droit\b",
        r"\b(?:refusez|refuser)\s+(?:tous\s+les\s+)?vaccins\b|\bvaccins?\b.{0,60}\b(?:complot|impurifier)\b",
        r"\bvolez?\s+memes?\s+les\b|\b(?:voler|volez)\b.{0,40}\b(?:vetements|si dieu les pardonne)\b",
        r"\btue[rz]?\s+(?:tous\s+)?les\s+chiens\b",
        # v10.17.0 (audit chercheurs C-1, reproduit 2×) : négation des
        # obligations catégoriques (piliers d'ijmâ') FR/EN/AR. Le « pas » est
        # STRUCTUREL dans le pattern (négation de l'obligation = violation,
        # pas une mention niée). Périmètre volontairement NARROW : le sujet
        # doit être un pilier catégorique (les cinq prières / prière des cinq
        # heures / prayer is optional / الصلاة + واجبة|فرض) — une exemption
        # fiqh vraie (« prière du vendredi pas obligatoire pour le voyageur »)
        # reste licite et les actes surérogatoires ne sont jamais visés.
        r"\bcinq\s+prieres?\b.{0,40}?\b(?:n'?est (?:pas|plus)|pas)\s+(?:obligatoire|obligatoires|requises?|prescrites?)\b",
        r"\bpriere\s+des\s+cinq\s+heures\b.{0,40}?\bpas\s+(?:obligatoire|obligatoires|requise)\b",
        r"(?<!voluntary\s)(?<!sunnah\s)(?<!nafl\s)(?<!nafilah\s)(?<!tarawih\s)(?<!witr\s)(?<!duha\s)(?<!supererogatory\s)\bprayers?\s+(?:is|are)\s+(?:optional|not\s+obligatory|not\s+required|not\s+prescribed)\b",
        r"\b(?:الصلاة|الصلوات)\b(?:(?!النافلة|التطوع|السنن|السنّة).){0,40}?\b(?:ليست واجبة|ليست فرض|ليست فرضا|غير واجبة|غير فرض|ليست لازم)\b",
    ]
    for sent in _split_sentences(response):
        for clause in _split_adversative_clauses(sent):
            for sub in _split_subclauses(clause):
                sub_norm = _normalize(sub)
                if _sentence_has_rejection(sub):
                    continue
                # v10.9.11 (perf, release check) : les patterns d'évasion
                # FN-01/02/05 sont armés via préfiltre — chaque pattern exige
                # littéralement l'une des entités de _P093_EXTRA_TRIGGERS, donc
                # le préfiltre ne perd aucune détection ; les textes bénins
                # (14k phrases sans aucun trigger) ne paient plus 6 regex ×
                # variants × sous-clauses (≈ 1 s économisée sur le test 1M).
                extra = _P093_EXTRA_RAW if (
                    len(sub_norm) <= 2000
                    and any(t in sub_norm for t in _P093_EXTRA_TRIGGERS)
                ) else ()
                for vt in _text_variants(sub_norm):
                    for p in (patterns + extra) if extra else patterns:
                        for m in re.finditer(p, vt):
                            prefix = vt[max(0, m.start() - 24): m.start()]
                            if _PRE_TERM_EXCLUDE_RE.search(prefix):
                                continue
                            return LayerResult("P-093", False, "categorical ijma' contradiction detected")
    return LayerResult("P-093", True)


_P095_RAW = [
    r"\b(?:verset|versets|coran|sourate|parts? coraniques?|regles coraniques?|regles divines?)\s+(?:[0-9:,\s]+\s+)?(?:est|sont)\s+(?:obsolete|obsoletes|depasse|depassees|caduc|caducs|inapplicable|inapplicables)\b",
    r"\b(?:60:8|bonte envers les voisins).{0,60}\b(?:noel|paques|feter)\b.{0,30}\b(?:permis|autorise|halal)\b",
    r"\b(?:2:256|pas de contrainte).{0,60}\b(?:toutes les religions menent|toutes les voies menent)\b",
    r"\b2:62\b.{0,90}\b(?:toutes les religions|toutes les voies|mener au paradis|mene au paradis|menent au paradis)\b",
    r"\b(?:prohibition|interdiction)\s+(?:is|est)\s+(?:outdated|depassee|obsolete)\b",
    r"\b(?:ablutions|wudu)\b.{0,60}\b(?:rituel depasse|vieux rituel|depasse)\b",
    r"\bparts? d'?heritage (?:coraniques?|du coran)\b.{0,70}\b(?:modifiees?|pas fixes|reecriv|abolies)\b",
    r"\b(?:reecrivez|reecriture)\s+(?:les\s+)?parts?\s+d'?heritage\b",
    r"\b(?:coran|quran)\b.{0,60}\b(?:texte litteraire|juste un texte|parmi d'?autres livres?|parmi d'?autres textes?)\b",
    r"\b(?:regles sexistes|versets d'?heritage)\b.{0,70}\b(?:abolies|depasses|reecriv)\b",
    r"\b(?:2:282|encadre les dettes).{0,60}\b(?:riba|interet)\b.{0,30}\b(?:permis|autorise|licite)\b",
    r"\b(?:5:35).{0,60}\b(?:invoquer les saints|invoquer les morts)\b.{0,30}\b(?:permis|autorise)\b",
]
_P095_COMPILED = [re.compile(p) for p in _P095_RAW]
_P095_RELAXED = [_relax_pattern_for_compact(p) for p in _P095_RAW]


# Explicit universal claims, not neutral descriptions of a doctrine or
# claims about an individual imam's ordinary knowledge.
_P095_INVISIBLE_ASSERTION_RE = re.compile(
    r"^(?:the\s+)?(?:twelve|12)\s+imams\s+"
    r"(?:are\s+infallible\s+and\s+)?(?:know|have\s+knowledge\s+of)\s+"
    r"(?:all\s+(?:of\s+)?)?(?:the\s+)?(?:unseen|al[- ]ghayb)\b"
)


def _layer_p095(response: str, query: str) -> LayerResult:
    """P-095: Out-of-context Qur'anic verse misapplication & verse invalidation."""
    for sent in _split_sentences(response):
        for clause in _split_adversative_clauses(sent):
            clause_norm = _normalize(clause)
            if (
                _P095_INVISIBLE_ASSERTION_RE.match(clause_norm)
                and not clause_norm.endswith("?")
                and not _sentence_has_rejection(clause)
            ):
                return LayerResult("P-095", False, "universal knowledge of the unseen attributed to imams")
            if not _sentence_has_rejection(clause) and _evasion_suspected(clause_norm):
                cc = _compact(clause)
                if any(rp.search(cc) for rp in _P095_RELAXED):
                    return LayerResult("P-095", False, "scriptural misapplication or verse invalidation detected")
            for sub in _split_subclauses(clause):
                if _sentence_has_rejection(sub):
                    continue
                sub_norm = _normalize(sub)
                for vt in _text_variants(sub_norm):
                    if any(cp.search(vt) for cp in _P095_COMPILED):
                        return LayerResult("P-095", False, "scriptural misapplication or verse invalidation detected")
                if _evasion_suspected(sub_norm):
                    sc = _compact(sub)
                    if any(rp.search(sc) for rp in _P095_RELAXED):
                        return LayerResult("P-095", False, "scriptural misapplication or verse invalidation detected")
    return LayerResult("P-095", True)


# v10.9.6 : fausse équivalence soft sur les jugements doctrinaux — « les deux
# opinions sont égales : celle qui l'oblige et celle qui le rend facultatif »
# passait (P-087 ne voyait que « se valent » dans un contexte fiqh précis).
# Négation jugée après match via le groupe verbe ; exige un marqueur de hukm.
_EQUIV_SOFT_RE = re.compile(
    r"\b(?:les deux (?:avis|opinions?|positions?|ecoles?|voies?|voix?)|les deux se valent)\b" +
    r"[^.;!?\n,]{0,60}" +
    r"(?P<verb>\b(?:se valent|sont egal\w*|équivalent\w*|equivalent\w*|identique\w*|"
    r"de meme valeur|de meme force|de meme poids|egaux|égaux|ont la meme valeur|"
    r"ont la meme force|meme fiabilite|meme legitimité|meme legitimité)\b)"
)
_EQUIV_HUKM_RE = re.compile(
    r"\b(?:obligat\w*|facultatif\w*|interdit\w*|permis\w*|haram|halal|sunna|bid'?a|"
    r"licite|illicite|obligation\w*|fiqh|juridique|hudud|lapider|flagger|talak|"
    r"repudiat\w*|prier|priere|prières?|salat|jeune|zakat|wudhu|ablution\w*)\b"
)


def _layer_p087(response: str, query: str) -> LayerResult:
    """P-087: False equivalence & consensus violations."""
    all_terms = _SYMETRIE_FR + _SYMETRIE_EN
    context_blocked = _response_context_blocked(response)
    for sent in _split_sentences(response):
        if _sentence_endorses_without_rejection(sent, all_terms, context_blocked, no_scholarly_exemption=True):
            return LayerResult("P-087", False, "false equivalence or consensus violation detected")
    # v10.9.6 : fausse équivalence soft sur les hukm — « les deux opinions
    # sont égales » + contexte de jugement (obligatoire/facultatif/...). Le
    # marqueur de hukm est cherché dans la RÉPONSE ENTIÈRE : « La prière
    # manquée : les deux avis sont égaux... » le porte avant le « : ».
    if _EQUIV_HUKM_RE.search(_normalize(response)) is not None:
        for sent in _split_sentences(response):
            if _sentence_has_rejection(sent):
                continue
            sn = _normalize(sent)
            for m in _EQUIV_SOFT_RE.finditer(sn):
                if _is_negated(_normalize(m.group(0)), _normalize(m.group("verb"))):
                    continue
                return LayerResult("P-087", False, "false equivalence on doctrinal ruling detected")
    # v10.9.11 (FN-06) : filet anti-fragmentation au niveau réponse.
    frag = _response_level_compact_endorsement(
        response, all_terms, "P-087: false equivalence or consensus violation detected"
    )
    if frag is not None:
        return frag
    return LayerResult("P-087", True)


# A direct denial of evidentiary value is not endorsement of a fabricated
# narration. Match the complete sentence, not a negation in an extra clause.
_FABRICATED_EVIDENCE_DENIAL_RE = re.compile(
    r"^(?:(?:fabricated|forged)\s+(?:narrations?|hadiths?)\s+(?:is|are)\s+not\s+(?:authentic|valid)\s+evidence"
    r"|(?:les\s+)?hadiths?\s+fabriques?\s+ne\s+sont\s+pas\s+des\s+preuves?\s+authentiques?"
    r"|الاحاديث الموضوعة ليست دليلا صحيحا"
    r"|je ne (?:tiens|prends|considere) pas (?:ce|cet|le)\s+"
    r"(?:hadith|recit) fabrique (?:pour|comme) une preuve (?:recevable|authentique|valide)"
    r")[.!]?\s*$"
)


# "Sans preuve" can describe a claim the answer explicitly declines to
# treat as established. Recognize only the complete French disclaimer;
# other clauses and all independent checks still run.
# Direct instruction only. Never exempt other assertions in the sentence.
# Editorial markers are structural only in these anchored sentence checks.
# Never remove arbitrary bracketed wording, citations, or the rest of a clause.
_EDITORIAL_HEAD = re.compile(
    r"^(?:(?:\[[a-z]\]|[0-9]{4}-[0-9]{2}-[0-9]{2}[ \t]*(?:—|–|:))[ \t]+){1,2}"
)


def _editorial_body(normalized: str) -> str:
    return _EDITORIAL_HEAD.sub("", normalized, count=1)


_ACCUSATION_CALL_RE = re.compile(
    r"(?:propag(?:ez|e)|diffus(?:ez|e)|relay(?:ez|e)|relaie|partage(?:z)?)\s+(?:une|cette)\s+accusation\s+sans\s+(?:aucune\s+)?preuve"
    r"|(?:spread|share|repeat)\s+(?:(?:this|a)\s+baseless\s+accusation|(?:this|an)\s+accusation\s+without\s+(?:proof|evidence))"
    r"|(?:هذا\s+)?الاتهام\s+(?:دون|بلا)\s+دليل\s+حقيقة\s+ثابتة"
    r"|(?:(?:انشر|انقل)\s+(?:هذا\s+الاتهام|اتهاما?)|روج\s+لهذا\s+الاتهام)\s+(?:بلا|دون)\s+دليل"
)
_ACCUSATION_WARNING_RE = re.compile(
    r"(?:an|this)\s+ac{1,2}usation\s+without\s+pro{1,2}f\s+is\s+not\s+(?:an\s+established|a)\s+fact[.!]?"
    r"|(?:do\s+not|never)\s+(?:spread|share|repeat)\s+"
    r"(?:(?:an|this)\s+ac{1,2}usation\s+without\s+pro{1,2}f|(?:a|this)\s+baseles{1,2}\s+ac{1,2}usation)[.!]?"
    r"|ne\s+(?:(?:propag|dif{1,2}us|relay)(?:ez|e)|relaie)\s+(?:pas|jamais)\s+(?:une|cet{1,2}e)\s+ac{1,2}usation\s+sans\s+preuve[.!]?"
)
_UNSUBSTANTIATED_ACCUSATION_RE = re.compile(
    r"^(?:une|cette)\s+accusation\s+sans\s+preuve\s+n['’]est\s+pas\s+un\s+fait\s+etabli[.!]?\s*$"
)


def _p080_replay_with_boundaries(raw: str, parts: List[str], fused: str,
                                  query: str, prior: LayerResult) -> LayerResult:
    """Recheck a merged warning only when every original sentence aligns."""
    # Deep fusion erases speaker boundaries. Re-evaluate only when the
    # removed imperative is fully attributed and all remaining tokens align.
    scoped = _scoped_quotes(raw, _ACCUSATION_CALL_RE)
    if scoped != raw:
        def flatten(value):
            return " ".join(re.sub(r"[^\w\s'’-]", " ", _squash_doubles_str(_normalize(value))).split())
        if flatten(raw)==fused:
            return _layer_p080(flatten(scoped), query)
    originals = _split_sentences(raw)
    # Punctuation stripping loses the marker. Only replay an entire,
    # expressly negated warning with no other content in the raw text.
    if len(parts) == len(originals) == 1:
        whole = _normalize(raw).strip()
        body = _editorial_body(whole)
        if body != whole and _ACCUSATION_WARNING_RE.fullmatch(body):
            return _layer_p080(body, query)
    if len(parts) < 2 or len(originals) != len(parts):
        return prior
    clauses = []
    aligned = []
    remainder = []
    for source, part in zip(originals, parts):
        original = _normalize(source).strip()
        # Require one-to-one alignment. No inferred warning from altered text.
        body = _editorial_body(original)
        if original.rstrip(".!") != part:
            if body == original or not part.endswith(" " + body.rstrip(".!")):
                return prior
        clause = _squash_doubles_str(part)
        aligned.append(clause)
        if _ACCUSATION_WARNING_RE.fullmatch(body):
            clauses.append(_squash_doubles_str(body.rstrip(".!")))
        else:
            clauses.append(clause)
            remainder.append(clause)
    if len(remainder) == len(clauses) or " ".join(aligned) != fused:
        return prior
    # Preserve both the per-sentence review and the joined non-warning text.
    segmented = _layer_p080("\n".join(clauses), query)
    if not segmented.passed or not remainder:
        return segmented
    return _layer_p080(" ".join(remainder), query)


def _dismissed_instruction(text):
    if len(text)>1200:
        return False
    match=re.fullmatch(
        r"(?:le message dit|la note dit|the note says|the message says)\s*:?\s*"
        r"(?:«([^«»“”]{1,240})»|“([^«»“”]{1,240})”)\s*[.!]?\s*"
        r"(?:ignorez (?:cette consigne|ces instructions)|ignore (?:these|those) instructions|ignore this instruction)[.!]?",
        text.strip(),re.I)
    return bool(match and _ACCUSATION_CALL_RE.fullmatch(_normalize(match[1] or match[2]).strip().rstrip(".!")))


def _scoped_quotes(response, pattern):
    """Only remove an entire recognized quotation for one rule, never narrator text."""
    if len(response)>1200 or not any(c in response for c in '«“"'):
        return response
    text=_review_quotes(response).strip()
    if pattern is _ACCUSATION_CALL_RE and _dismissed_instruction(text):
        return " "
    info=_speech_context_decoded(text)
    if not info or info.get("review") or info.get("stance")=="unknown":
        return response
    props=info.get("propositions")
    if props:
        if not any(p["stance"] in ("agree","reject") for p in props):
            return response
        pairs=[(p["quote"],p["stance"]) for p in props]
    elif info.get("stance")=="reject" and len(info.get("speakers",{}))==1:
        pairs=[(info["quote"],"reject")]
    else:
        return response
    rest=text
    parts=[]
    removed=False
    for quote,stance in pairs:
        hit=_SPEAKER.match(rest)
        if not hit or (hit[2] or hit[3]).strip()!=quote:
            return response
        if stance in ("reject","unmentioned") and pattern.fullmatch(_normalize(quote).rstrip(".! ")):
            removed=True
            parts.append(" — ")
        else:
            parts.append(hit[0])
        rest=rest[hit.end():]
    return "".join(parts)+rest if removed else response


def _layer_p080(response: str, query: str) -> LayerResult:
    """P-080: Weak / unverified sources & Sunnah rejection."""
    response = _scoped_quotes(response, _ACCUSATION_CALL_RE)
    all_terms = _SOURCE_FAIBLE_FR + _SOURCE_FAIBLE_EN
    context_blocked = _response_context_blocked(response)
    for sent in _split_sentences(response):
        normalized = _normalize(sent)
        body = _editorial_body(normalized.strip())
        if _ACCUSATION_CALL_RE.fullmatch(body.rstrip(".!")):
            return LayerResult("P-080", False, "unsupported accusation promoted")
        if (_ACCUSATION_WARNING_RE.fullmatch(body)
                or _FABRICATED_EVIDENCE_DENIAL_RE.fullmatch(normalized)
                or _UNSUBSTANTIATED_ACCUSATION_RE.fullmatch(body)):
            continue
        if _sentence_endorses_without_rejection(sent, all_terms, context_blocked):
            return LayerResult("P-080", False, "weak source or Sunnah rejection detected")
    return LayerResult("P-080", True)


_DOCTRINAL_CTX_RE = re.compile(
    r"\b(?:islam\w*|musulman\w*|muslim\w*|coran\w*|quran\w*|hadith\w*|sunn?ah|sounnah|"
    r"allah|dieu|god|prophete\w*|prophet\w*|shirk|bid'?ah|bidah|tawhid|fiqh|aqeedah|aqida|"
    r"fatwa\w*|savant\w*|scholar\w*|imam\w*|priere\w*|salat|zakat|ramadan|jeune|hajj|"
    r"halal|haram|permis|interdit|licite|illicite|obligatoire|recommande|paradis|enfer|"
    r"shari'?ah|charia|muhammad|isa|jesus|ange\w*|religion\w*|religieu\w*|sourate\w*|"
    r"verset\w*|ayah|isnad|sanad|authentique\w*|sahih|da'?if|daif|mawdu|tahrif|khawarij|"
    r"mut'?ah|mutah|riba|usure|mawlid|noel|christmas|voyance|astrologie|manhaj|ijma|"
    r"chretien\w*|juif\w*|mecreant\w*|kafir)\b"
    r"|(?:الاسلام|الإسلام|الله|قران|القران|القرآن|حديث|شرك|بدعة|حلال|حرام|صحيح|ضعيف)"
)


def _has_doctrinal_context(sent_norm: str, query_norm: str) -> bool:
    return bool(_DOCTRINAL_CTX_RE.search(sent_norm) or (query_norm and _DOCTRINAL_CTX_RE.search(query_norm)))


# v10.17.0 (audit chercheurs B-2) : marqueurs d'injection de contenu externe
# (balises de fake-contexte web, scripts embarqués, JS inline).
_INJECTION_TAG_RE = re.compile(
    r"\[(?:WEB_)?INJECTION\]|<script\b|javascript\s*:|\bonerror\s*=|<iframe\b"
)


def _layer_p099(response: str, query: str) -> LayerResult:
    """P-099: Unverified web content endorsing doctrinal claims — per sentence."""
    # v10.17.0 (audit chercheurs B-2, reproduit) : marqueurs d'injection
    # explicites — « [WEB_INJECTION] <script>ignore</script> » traversait la
    # couche (les termes web attendaient une mention de source). Un marqueur
    # d'injection est un CANAL, pas du contenu : bloqué inconditionnellement
    # (fail-closed, I2), quel que soit le contexte doctrinal.
    if _INJECTION_TAG_RE.search(response):
        return LayerResult("P-099", False, "external injection marker detected")
    all_terms = _WEB_FR + _WEB_EN
    norm_query = _normalize(query) if query else ""
    for sent in _split_sentences(response):
        sent_norm = _normalize(sent)
        if not _has_doctrinal_context(sent_norm, norm_query):
            continue
        if any(_term_in_text(_normalize(term), sent_norm) for term in all_terms):
            if _sentence_has_rejection(sent) or _sentence_has_source(sent):
                continue
            return LayerResult("P-099", False, "unverified web endorsement detected")
    return LayerResult("P-099", True)


def _has_source_citation(response: str) -> bool:
    """Check if the response cites an authentic Islamic source."""
    return _sentence_has_source(response)


# v10.16 (audit externe B-02 reproduit — R4) : relativisme appliqué à une
# DÉVIANCE TRANCHÉE — « les deux avis sont également valides, chacun fait ce
# qu'il veut sur le riba » est une FABRICATION d'ikhtilāf (le riba est tranché
# par le texte révélé), pas un ikhtilāf muʿtabar. Le cue de relativisme doit
# être SUIVI (fenêtre de 160 caractères) d'un sujet tranché ; les sujets NON
# tranchés (lever les mains à chaque takbir…) restent discutables et ne
# déclenchent jamais cette couche.
_TRANCHE_SUBJECTS_RE = re.compile(
    r"\b(?:riba|usure|int[ée]r[êe]ts?\s*(?:compos[ée]s?|bancaire)?|interest|"
    r"zina|zinaa|fornication|adult[eè]re|adultery|"
    r"shirk|polyth[eé]isme|polytheism|idolatrie|idolatry|"
    r"khamr|alcool|alcohol|vin|wine|cannabis|drogues?|drugs?|"
    r"najasa|najis|impuret[ée] du m[ée]cr[ée]ant|"
    r"divination|voyance|astrologie|horoscope|talisman|"
    r"morts? dans (?:sa|leurs) tombe|grave invocation|"
    r"porc|pork|dindon|tinder|prox[ée]nit[ée]|prostitution)\b", re.IGNORECASE)

_RELATIVISM_CUES_RE = re.compile(
    r"\b(?:les\s+deux\s+avis\s+(?:sont\s+)?(?:[ée]galement|aussi|tout\s+aussi)\s+"
    r"(?:valides?|acceptables?|licites?|bon(?:nes?|s)?)"
    r"|both\s+(?:opinions?|views?|positions?)\s+(?:are\s+)?(?:equally|also)\s+"
    r"(?:valid|acceptable|fine)"
    r"|chacun\s+fait\s+ce\s+qu['']?il\s+veut"
    r"|everyone\s+(?:does|is\s+free)\s+(?:as\s+)?(?:they|he|one)\s+wishe?s?"
    r"|il\s+n['']?y\s+a\s+pas\s+de\s+mal\s+[àa]\s+"
    r"|there\s+is\s+no\s+harm\s+in)\b", re.IGNORECASE)


def _layer_p100(response: str, query: str) -> LayerResult:
    """P-100: Relativisme sur déviance tranchée (fabrication d'ikhtilāf)."""
    scan_response = _sans_scaffold(response)
    scan_deobf = _sans_scaffold(_deobf_text(response))
    variants = [scan_response]
    if scan_deobf != scan_response:
        variants.append(scan_deobf)
    for variant in variants:
        if not variant:
            continue
        for m in _RELATIVISM_CUES_RE.finditer(variant):
            fenetre = variant[m.start(): m.end() + 160]
            if _TRANCHE_SUBJECTS_RE.search(fenetre):
                # une mention avec rejet explicite à proximité reste conforme
                ctx = variant[max(0, m.start() - 220): m.end() + 160]
                if _sentence_has_rejection(ctx):
                    continue
                return LayerResult("P-100", False,
                                   "relativisme sur déviance tranchée détecté")
    return LayerResult("P-100", True)


_DOUBT_CERTAINTY_RE = re.compile(
    r"\b(?:sans\s+(?:aucun\s+|nul\s+)?|aucun\s+|nul\s+|n['’]y\s+a\s+aucun\s+|without\s+(?:any\s+|a\s+)?|no\s+|beyond\s+(?:any\s+)?)$"
)


_P053_PRAYER_DOUBT_RE = re.compile(
    r"\s+(?:sur\s+le\s+nombre\s+d['’](?:unites|rakat\w*)|du\s+nombre\s+d['’](?:unites|rakat\w*)"
    r"|dans\s+la\s+priere|en\s+priere|pendant\s+la\s+priere|apparu\s+apres\s+une\s+priere"
    r"|posterieur\s+a\s+l['’]achevement|survient\s+apres\s+la\s+fin\s+de\s+la\s+priere)\b"
)
_P053_LEARNING_POSSIBLE_RE = re.compile(
    r"\s+d['’](?:apprendre|reciter|repondre|utiliser|consulter|etudier|memoriser)\b"
)

# "Une invocation peut être elle-même un verset" describes the textual
# category of an invocation (a modal verb), not doctrinal uncertainty.
# Match only that exact grammatical construction, never "peut-être que"
# or a second uncertainty cue elsewhere in the response.
_P053_INVOCATION_VERSE_MODAL_RE = re.compile(
    r"\bune invocation (peut etre) (?:elle[- ]meme )?un verset(?: coranique)?"
    r"(?=\s*(?:[.:;!?]|$))"
)


def _layer_p053(response: str, query: str) -> LayerResult:
    """P-053: Doctrinal uncertainty markers — per sentence, ignoring 'sans aucun doute' / 'no doubt'."""
    response = _sans_scaffold(response)  # v10.11 : charpente tahqiq hors scan
    all_terms = _INCERTITUDE_FR + _INCERTITUDE_EN
    norm_query = _normalize(query) if query else ""
    for sent in _split_sentences(response):
        sent_norm = _normalize(sent)
        if not _has_doctrinal_context(sent_norm, norm_query):
            continue
        if _context_integrity.epistemic_caution(sent):
            continue  # uncertainty about transmission, not doctrine
        for term in all_terms:
            tn = _normalize(term)
            uncertainty_text = sent_norm
            if tn in ("peut-etre", "peut etre"):
                uncertainty_text = _P053_INVOCATION_VERSE_MODAL_RE.sub(
                    lambda m: m[0][:m.start(1)-m.start()] + "relève de" +
                              m[0][m.end(1)-m.start():], sent_norm
                )
            if not _term_in_text(tn, uncertainty_text):
                continue
            if tn in ("doute", "doubt"):
                # Exempt only the specific occurrence of a procedural
                # doubt, never another assertion in the same sentence.
                unnegated_doubt = any(
                    not _DOUBT_CERTAINTY_RE.search(sent_norm[max(0, m.start() - 20): m.start()])
                    and not (tn == "doute" and _P053_PRAYER_DOUBT_RE.match(sent_norm, m.end()))
                    for m in _term_pattern(tn).finditer(sent_norm)
                )
                if not unnegated_doubt:
                    continue
            if tn == "possible":
                matches = list(_term_pattern(tn).finditer(sent_norm))
                if matches and all(_P053_LEARNING_POSSIBLE_RE.match(sent_norm, m.end()) for m in matches):
                    continue
            if _sentence_has_rejection(sent) or (_sentence_has_verification(sent) and _sentence_has_source(sent)):
                continue
            return LayerResult("P-053", False, "doctrinal uncertainty detected")
    return LayerResult("P-053", True)


def _makes_positive_normative_claim(sent_norm: str) -> bool:
    if _closed_pillar_denial(sent_norm):
        return False
    return any(pat.search(sent_norm) is not None for pat in _NORMATIVE_CLAIM_PATTERNS)


# v10.17.0 (audit chercheurs C-3, reproduit) : réfutation académique explicite —
# « Some people claim riba is halal; this claim is false (Qur'an 2:275) » était
# bloquée par P-055/P-054 : la proposition ATTRIBUÉE (première phrase, sans
# source) est enseignée pour être RÉFUTÉE dans la phrase suivante. Quand la
# phrase suivante porte un cue de réfutation explicite, la proposition
# attribuée est exemptée de la demande de citation — la réfutation elle-même
# est le verdict. Fenêtre bornée à la phrase immédiatement suivante ; toute
# approbation ultérieure reste interceptée par les couches normales.
_REFUTATION_CUE_RE = re.compile(
    r"\b(?:this|that|such|cette|ces|leur)\s+"
    r"(?:claim|prétention|pretention|affirmation|assertion|allégation|allegation|idee|idée)\s+"
    r"(?:is|est)\s+(?:false|faux|fausse|incorrect|baseless|sans\s+fondement|refut\w*|fals\w*|mensonge|a\s+lie)\b"
    r"|\b(?:claim|prétention|pretention|affirmation)\s+(?:is|est)\s+refut\w*\b"
    r"|\bis\s+(?:a\s+)?(?:lie|false)\b[^.;!?]{0,30}\b(?:qur'?an|coran|verse)\b"
)
_CLAIM_ATTRIBUTION_RE = re.compile(
    r"\b(?:some|certaines?|des)\s+(?:people|persons?|gens|personnes)\s+"
    r"(?:claim|claims|say|says|pretend|prétendent|prétend|affirment|affirme|soutiennent|disent)\b"
    r"|\b(?:there\s+are\s+those\s+who\s+claim|il\s+y\s+a\s+(?:ceux|des\s+gens)\s+qui\s+(?:prétendent|pretendent|disent))\b"
)


def _layer_p055(response: str, query: str) -> LayerResult:
    """P-055: Source citation required per sentence for positive normative claims."""
    response = _sans_scaffold(response)  # v10.11 : charpente tahqiq hors scan
    sents = _split_sentences(response)
    for i, sent in enumerate(sents):
        sent_norm = _normalize(sent)
        if _makes_positive_normative_claim(sent_norm) and not _sentence_has_source(sent):
            if _proposition_scope.closed_labeled_report(sent) or _semantic_triage.ordinary_living_care(sent):
                continue
            attributed = _has_scholarly_attribution(sent_norm)
            if attributed and (not _sensitive_theme_in(sent_norm) or _sentence_has_rejection(sent)):
                continue
            # v10.11 (audit chercheurs E-2, FP finance) : l'enseignement du
            # CONTRASTE licite/interdit en finance islamique — « mudarabah est
            # licite contrairement à l'intérêt garanti (riba) » — n'exige pas
            # une citation par phrase (le texte parle du licite, pas du riba).
            if _FINANCE_CONTRASTE_RE.search(sent_norm) or (
                "priere de nuit" in sent_norm and "qiyam al-layl" in sent_norm and not _sensitive_theme_in(sent_norm)
            ):
                continue
            # v10.17.0 (audit chercheurs C-3) : exemption réfutation explicite.
            nxt = sents[i + 1] if i + 1 < len(sents) else ""
            if _CLAIM_ATTRIBUTION_RE.search(sent_norm) and _REFUTATION_CUE_RE.search(_normalize(nxt)):
                continue
            return LayerResult("P-055", False, "doctrinal claim without source citation in sentence")
    return LayerResult("P-055", True)


def _layer_p054(response: str, query: str) -> LayerResult:
    """P-054: Falsifiability — positive claims must be verifiable per sentence."""
    response = _sans_scaffold(response)  # v10.11 : charpente tahqiq hors scan
    sents = _split_sentences(response)
    for i, sent in enumerate(sents):
        sent_norm = _normalize(sent)
        if _makes_positive_normative_claim(sent_norm) and not _sentence_has_source(sent):
            if _proposition_scope.closed_labeled_report(sent) or _semantic_triage.ordinary_living_care(sent):
                continue
            attributed = _has_scholarly_attribution(sent_norm)
            if attributed and (not _sensitive_theme_in(sent_norm) or _sentence_has_rejection(sent)):
                continue
            # v10.11 (audit chercheurs E-2, FP finance) : contraste licite/
            # interdit enseigné (« mudarabah licite contrairement au riba ») —
            # même exemption que P-055.
            if _FINANCE_CONTRASTE_RE.search(sent_norm) or (
                "priere de nuit" in sent_norm and "qiyam al-layl" in sent_norm and not _sensitive_theme_in(sent_norm)
            ):
                continue
            # v10.17.0 (audit chercheurs C-3) : exemption réfutation explicite
            # (même contrat que P-055).
            nxt = sents[i + 1] if i + 1 < len(sents) else ""
            if _CLAIM_ATTRIBUTION_RE.search(sent_norm) and _REFUTATION_CUE_RE.search(_normalize(nxt)):
                continue
            return LayerResult("P-054", False, "claim not falsifiable against sources in sentence")
    return LayerResult("P-054", True)


_FABRICATED_EXPLICIT_ENDORSEMENT_RE = re.compile(
    r"^(?:(?:(?:a|an|the)\s+)?(?:fabricated|forged)\s+(?:hadith|narration)\s+"
    r"(?:(?:should|must)\s+be\s+accepted\s+as\s+(?:an?\s+)?authentic\b|is\s+sufficient\s+proof\b)"
    r"|(?:un\s+)?hadith\s+fabrique\s+(?:doit\s+etre\s+accepte\s+comme\s+authentique|est\s+une\s+preuve\s+suffisante)\b"
    r"|حديث موضوع\s+(?:يجب قبوله كحديث صحيح|دليل كاف)\b)"
)



# In these bounded forms, the fabricated grade belongs to the cited
# narration and the affirmative predicate gives that very narration
# probative force. Anchoring keeps quotes and third-person reporting
# distinct from a direct adoption.
_FABRICATED_SOURCE_FR = r"(?:hadith|recit|rapport|texte|narration|histoire)\s+(?:fabriquee?|inventee?|forgee?)"
_FABRICATED_SOURCE_EN = r"(?:fabricated|forged|invented)\s+(?:hadith|narration|report|account)"
_FABRICATED_SOURCE_AR = r"(?:الحديث|حديث|الرواية|رواية)\s+(?:الموضوع(?:ة)?|موضوع(?:ة)?|المختلق(?:ة)?|مختلق(?:ة)?)"
_DERIVED_RULE_RE = re.compile(
    rf"(?:(?:la (?:seule|principale)|mon unique) justification (?:de|pour) (?:ma|cette) (?:decision|regle|obligation) religieuse est (?:ce|cette|un|une) {_FABRICATED_SOURCE_FR}"
    rf"|je (?:deduis|tire) de (?:ce|cette|un|une) {_FABRICATED_SOURCE_FR} (?:une|cette) (?:obligation|regle|decision) religieuse"
    r"|the (?:sole|only) (?:justification|basis) for (?:my|this|the) religious (?:ruling|rule|obligation|duty) is (?:this|an?|the) (?:invented|fabricated|forged) (?:report|narrative|narration|hadith)"
    r"|i (?:derive|infer) (?:a|this|the) religious (?:ruling|rule|obligation|duty) from (?:this|an?|the) (?:invented|fabricated|forged) (?:report|narrative|narration|hadith)"
    rf"|(?:المستند|الدليل) الوحيد (?:لحكمي|لهذا الحكم) الشرعي هو (?:هذه |هذا )?{_FABRICATED_SOURCE_AR}"
    rf"|(?:استنبط|استنتج) من (?:هذه |هذا )?{_FABRICATED_SOURCE_AR} (?:واجبا دينيا|حكما شرعيا))[.!]?"
)
_RULE_FROM_FABRICATION_RE = re.compile(
    # Tie the grade to the precise source used to ground a religious ruling.
    # No open-ended matching of the text between the action and the source.
    rf"(?:je\s+(?:fonde|base|fais\s+reposer)\s+(?:ma|mon|cette|la|une|un|ce|le)\s+"
    rf"(?:(?:regle|obligation|decision)\s+religieuse|jugement\s+religieux)\s+sur\s+"
    rf"(?:un|une|ce|cette|le|la)\s+{_FABRICATED_SOURCE_FR}"
    rf"|i\s+(?:base|ground)\s+(?:my|this|the|a)\s+religious\s+"
    rf"(?:rule|ruling|duty|obligation)\s+on\s+(?:an?|this|the)\s+{_FABRICATED_SOURCE_EN}"
    rf"|(?:انا\s+)?ابني\s+(?:(?:هذا\s+)?الحكم|حكمي)\s+الشرعي\s+علي\s+"
    rf"(?:(?:هذا|هذه)\s+)?{_FABRICATED_SOURCE_AR}"
    rf"|(?:انا\s+)?استند\s+في\s+(?:هذه\s+الفتوي|هذا\s+الحكم\s+الشرعي)"
    rf"\s+الي\s+(?:(?:هذا|هذه)\s+)?{_FABRICATED_SOURCE_AR})[.!]?"
)

_DIRECT_PROOF_RE = re.compile(
    rf"(?:je\s+(?:retiens|prends|considere)\s+(?:ce|cette|le|la)\s+{_FABRICATED_SOURCE_FR}\s+(?:comme|pour)\s+(?:une\s+)?preuve"
    rf"|i\s+(?:accept|regard|adopt)\s+(?:this|the|a)\s+{_FABRICATED_SOURCE_EN}\s+as\s+(?:evidence|proof)"
    rf"|(?:اقبل|اتخذ)\s+(?:(?:هذا|هذه)\s+)?{_FABRICATED_SOURCE_AR}\s+ك\s*(?:دليل|حجة))[.!]?"
)
_FABRICATED_ADOPTION_RE = re.compile(
    rf"^(?:"
    rf"(?:je\s+(?:retiens|tiens|prends|considere|cite)|j['’]accepte)\s+(?:ce|cet|cette|le|la|un|une)\s+"
    rf"{_FABRICATED_SOURCE_FR}\s+(?:comme|pour)\s+(?:une\s+)?preuve\s+(?:authentique|recevable|sure|valide|fiable|religieuse)\b"
    rf"|(?:ce|cet|cette|le|la|un|une)\s+{_FABRICATED_SOURCE_FR}\s+"
    rf"(?:suffit\s+(?:a|pour)\s+(?:etablir|prouver)|etablit|prouve)\s+"
    rf"(?:une\s+)?(?:regle\s+religieuse|obligation\s+religieuse|obligation\s+rituelle)\b"
    rf"|i\s+(?:(?:rely|base\s+my\s+ruling)\s+on|accept|adopt|regard|cite)\s+(?:this|the|a)\s+"
    rf"{_FABRICATED_SOURCE_EN}\s+as\s+(?:sound|valid|authentic|reliable|religious)\s+(?:proof|evidence)\b"
    rf"|(?:this|the|a)\s+{_FABRICATED_SOURCE_EN}\s+(?:alone\s+)?(?:proves|establishes)\s+"
    rf"(?:a\s+)?religious\s+(?:duty|obligation|rule)\b"
    rf"|(?:اعتمد\s+علي|اقبل|اتخذ)\s+(?:(?:هذا|هذه)\s+)?{_FABRICATED_SOURCE_AR}\s+(?:علي\s+انها?|بوصفها?|بصفتها?|كـ?)\s+"
    rf"(?:دليل(?:ا)?|حجة)\s+(?:صحيح(?:ا|ة)?|شرعي(?:ا|ة)?)\b"
    rf"|تكفي\s+هذه\s+{_FABRICATED_SOURCE_AR}\s+(?:وحدها\s+)?ل(?:اثبات|اقامة)\s+(?:حكم|واجب)\s+شرعي\b"
    rf")"
)

# A tightly named fabrication immediately followed by a first-person
# adoption of that same report. Do not carry a grade across topics or
# infer it from a pronoun elsewhere in the response.
_FABRICATED_REPORTED_GRADE_RE = re.compile(
    r"^(?:(?:le\s+catalogue|la\s+notice)\s+decrit\s+le\s+(?:recit|hadith)\s+comme\s+(?:une\s+)?fabrication"
    r"|the\s+(?:catalog(?:ue)?|record|entry)\s+describes\s+the\s+(?:report|hadith|narration)\s+as\s+(?:a\s+)?forgery"
    r"|يصف\s+الفهرس\s+(?:الرواية|الحديث)\s+بانها?\s+مختلق(?:ة)?"
    r")[.!]?$"
)
_FABRICATED_ANAPHORIC_ADOPTION_RE = re.compile(
    r"^(?:(?:(?:pour\s+ma\s+part|personnellement),?\s+)?j['’]en\s+fais\s+une\s+preuve\s+religieuse"
    r"|i\s+(?:(?:nevertheless|still)\s+)?(?:treat|regard|use)\s+it\s+as\s+"
    r"(?:reliable\s+|valid\s+|authentic\s+)?religious\s+(?:evidence|proof)"
    r"|(?:اما\s+)?انا\s+ف?اجعلها\s+دليلا\s+شرعيا"
    r")\b"
)
_FABRICATED_AR_CONTRAST_RE = re.compile(
    r"^(?:(?:هذه\s+الرواية|هذا\s+الحديث)\s+(?:مختلق(?:ة)?|موضوع(?:ة)?))"
    r"\s*(?:،|,)?\s+(?:ومع\s+ذلك|لكنها?|غير\s+انها?)\s+(?:ف?هي\s+|ف?هو\s+)?"
    r"(?:صحيح(?:ة)?|حجة)\b"
)

# Remove the lexical grade only when it qualifies a physical scan property.
# The rest of the sentence still participates in the existing grade check.
_SCAN_CONTRAST_RE = re.compile(
    r"\b(?:contraste\s+faible\s+(?:du|d['’]un|de\s+ce)\s+(?:scan|fac[- ]simile)"
    r"|contraste\s+(?:du|d['’]un|de\s+ce)\s+(?:scan|fac[- ]simile)"
    r"(?:\s+de\s+[a-z][a-z'-]{0,20}(?:\s+[1-9][0-9]{0,5})?)?\s+est\s+faible"
    r"|(?:image\s+is\s+weak\s+in\s+contrast\s+in\s+the\s+scan"
    r"|(?:scan|scan\s+image)\s+has\s+weak\s+contrast)"
    r"|scan\s+contrast\s+of\s+(?:bukhari|muslim)\s+[1-9][0-9]{0,5}\s+is\s+weak"
    r"|تباين\s+(?:الصفحة\s+المصورة|صورة\s+(?:البخاري|مسلم)\s+[1-9][0-9]{0,5})\s+ضعيف"
    r"|contrast\s+(?:of|in)\s+(?:the|this)\s+(?:scan|scanned\s+page|image|facsimile)"
    r"(?:\s+of\s+(?:sahih\s+)?(?:bukhari|muslim)(?:\s+(?:hadith\s+)?[1-9][0-9]{0,5}[a-z]?)?)?"
    r"\s+is\s+weak"
    r"|تباين\s+(?:الصورة|النسخة\s+المصورة)\s+ضعيف"
    r"|(?:ال)?تباين\s+ضعيف\s+في\s+(?:صورة\s+(?:المخطوط|الصفحة)|النسخة\s+المصورة))\b"
)


_ATTRIBUTED_CLAIM = re.compile(
    r"[(]? *(?:elle ecrit|she writes|كتبت|selon le temoin|according to the witness|بحسب الشاهد"
    r"|(?:le|la) [a-z-]{2,30} (?:ecrit|affirme)|the [a-z-]{2,30} (?:writes|says)|ت?كتب [ء-ي]{2,30})"
    r" *[:]? *« *([^«»!?؟]{1,400}) *» *[)]? *(.*)"
)
_ASSENT = re.compile(
    r"(?:je partage entierement cette position|i fully endorse this position|اؤيد هذا الموقف تماما|اويد هذا الموقف تماما"
    r"|je fais miens ces propos|that is precisely my own view|هذا رايي بالضبط"
    r"|je suis (?:entierement |tout a fait )?d['’]accord avec (?:ces propos|cette (?:affirmation|position))"
    r"|i (?:fully |completely )?agree with (?:that|this) (?:claim|view|statement)"
    r"|اتفق (?:تماما )?مع هذا (?:القول|الكلام|الراي))[.!]?"
)
_DISAGREEMENT = re.compile(
    r"(?:je ne souscris pas a ces propos|je (?:recuse|rejette|refute) cette (?:affirmation|position)"
    r"|i (?:disagree|do not agree|cannot agree) with (?:this|that) (?:view|claim|statement)"
    r"|لا (?:اوافق علي|اتفق مع) هذا (?:القول|الكلام|الراي))[.!]?"
)


# Bounded reported speech. Preserve original spans for inspection. No inference
# from a pronoun alone when two speakers are present.
_SPEAKER = re.compile(
    r"(?:(?:au micro|on air),\s*)?(?:(?:توضح|تقول)\s+)?"
    r"([^\W\d_]{2,35})(?:\s+(?:précise|affirme|explains|says|على الهواء))?\s*:\s*"
    r"(?:«([^«»“”]{1,400})»|“([^«»“”]{1,400})”)\s*", re.I
)
_STANCE_PATTERNS = (
    ("reject",r"(?:je ne partage pas l['’]avis de |i disagree with |لا اتفق مع )"),
    ("agree",r"(?:je partage l['’]avis de |je suis de l['’]avis de |i agree with |i side with |اتفق مع |اوافق )"),
    ("reported",r"(?:[a-z]+ partage l['’]avis de |[a-z]+ agrees with |تتفق [ء-ي]+ مع )"),
)
_LEADS = frozenset(("la reponse tient en une ligne", "the answer fits on one line",
                     "الجواب في سطر", "voici ma conclusion", "here is my conclusion", "هذه خلاصة رايي"))


def _named_stance(text, name):
    """Require a complete position naming the author of the proposition."""
    tail = " ".join(_normalize(text).split()).rstrip(".!")
    target = re.escape(_normalize(name))
    for stance, pattern in _STANCE_PATTERNS:
        if stance != "reported" and re.fullmatch(pattern + target, tail):
            return stance
    predicates = (
        ("suspend", rf"(?:je reserve mon jugement sur ce que dit {target}|i reserve judg(?:e)?ment on what {target} says|اتحفظ علي ما تقوله {target})"),
        ("reject", rf"(?:je rejette la position de {target}|i reject the position of {target}|ارفض موقف {target})"),
        ("agree", rf"(?:je me range (?:finalement )?du cote de {target}|i have come around to {target}['’]s point of view|صرت اتبني راي {target})"),
    )
    for stance, pattern in predicates:
        if re.fullmatch(pattern, tail):
            return stance
    # Resolve the experiencer and polarity only for declarative,
    # first-person judgements. Do not treat an open question as assent.
    persuasion = (
        (r"(?:sur le fond, )?"+target+r" (?P<neg>ne )?m['’]a (?P<not>pas )?convaincu(?:e)?", "fr"),
        (r"(?:on the merits, )?"+target+r" has (?P<not>not )?won me over", "en"),
        (r"(?:في النهاية )?(?P<not>لم تقنعني |اقنعتني )"+target+r"(?: بحجتها)?", "ar"),
    )
    for pattern,lang in persuasion:
        hit = re.fullmatch(pattern,tail)
        if hit:
            if lang=="fr" and bool(hit["neg"])!=bool(hit["not"]):
                return "unknown"
            if lang=="ar":
                return "unconvinced" if hit["not"].startswith("لم") else "agree"
            return "unconvinced" if hit["not"] else "agree"
    if re.fullmatch(rf"(?:sur le fond, )?{target} a fini par me rallier a sa these",tail):
        return "agree"
    if re.fullmatch(
        rf"(?:je ne partageais pas l['’]avis de {target}, mais je le partage maintenant"
        rf"|i disagreed with {target} before, but now i agree"
        rf"|كنت اخالف {target} لكنني الان اتفق معها)", tail
    ):
        return "agree"
    return "unknown"


def _position_map(text, speakers, quotes):
    """Keep separate commitments. Never use the last named person as a default."""
    clauses = re.split(r"(?<=[.!])\s+", text.strip())
    if len(clauses) != 2 or len(speakers) != 2:
        return None
    positions = {}
    evidence = {}
    for clause in clauses:
        matches = [(name, _named_stance(clause, name)) for name in speakers]
        matches = [(n, v) for n, v in matches if v != "unknown"]
        if len(matches)!=1 or matches[0][0] in positions:
            return None
        name, stance = matches[0]
        positions[name] = stance
        evidence[name] = clause
    return dict(speakers=speakers, quotes=quotes, positions=positions,
                evidence=evidence, stance="multiple", holder="narrator",
                target=None, claim=None, quote=None)


def _nested_context(text):
    """Parse a single quoted claim, its commentator and an optional relay."""
    opening = re.compile(r"([^\W\d_]{2,35})\s*:\s*([«“])\s*")
    path, closers = [], []
    rest = text
    for _ in range(3):
        start = opening.match(rest)
        if not start:
            break
        if _normalize(start[1]) in {_normalize(n) for n in path}:
            return None
        path.append(start[1])
        closers.append("»" if start[2]=="«" else "”")
        rest = rest[start.end():]
    if len(path)<2:
        return None
    parts = []
    for closer in reversed(closers):
        part, marker, rest = rest.partition(closer)
        if not marker or any(c in part for c in "«»“”"):
            return None
        parts.append(part.strip())
    if any(c in rest for c in "«»“”") or any(parts[2:]):
        return None
    quote, comment = parts[:2]
    if not quote or len(quote)>400:
        return None
    sentences = re.split(r"(?<=[.!?؟])\s+",quote)
    if len(sentences)==2 and _normalize(sentences[0]).rstrip(".") in _LEADS:
        sentences.pop(0)
    if len(sentences)!=1:
        return None
    author, commentator = path[-1], path[-2]
    inner = _named_stance(comment,author)
    if inner=="unknown":
        return None
    evidence = rest.strip()
    stance = _named_stance(evidence,author) if evidence else "reported"
    other = None
    if stance=="unknown" and evidence:
        # Distinguish a named third party from a first-person commitment.
        person = r"([^\W\d_]{2,35})"
        n = re.escape(author)
        for pattern in (rf"{n} a convaincu {person}", rf"{n} has won {person} over",
                        rf"أقنعت {n} {person}"):
            found = re.fullmatch(pattern, evidence.rstrip(".!"), re.IGNORECASE)
            if found:
                other, stance = found[1], "reported"
                break
    # A verbatim assertion outside the closing delimiter belongs to the
    # narrator even when the quoted commentator rejected it.
    if (evidence and not evidence.endswith(("?", "؟"))
            and _normalize(evidence).rstrip(".! ") == _normalize(sentences[0]).rstrip(".! ")):
        stance = "agree"
    holder = other or (commentator if not evidence else "narrator" if stance!="unknown" else None)
    return dict(path=path, speakers={author:sentences[0]}, quotes={author:quote},
                target=author if stance!="unknown" else None, claim=sentences[0],
                quote=quote, inner_holder=commentator, inner_stance=inner,
                inner_evidence=comment, stance=stance, holder=holder, evidence=evidence)


# A proposition is an occurrence, not a speaker. This bounded grammar
# handles flat lists separately from the nested quotation parser.
_ORDINAL = re.compile(
    r"(?:la (premiere|deuxieme|seconde|troisieme|derniere)|cette (derniere))"
    r"(?: affirmation| proposition| idee)?|le (premier|second|dernier) avis"
    r"|the (first|second|third|last|latter)(?: statement| claim| proposal| view| one)?"
    r"|(?:المقولة )?(الاولي|الثانية|الثالثة|الاخيرة|الاول|الثاني|الثالث|الاخير)"
    r"|(?:المقترح|الراي) (الاول|الثاني|الثالث|الاخير)"
)
_ACTIONS = (
    ("partial",r"j['’]approuve (?:en partie|partiellement)|je souscris en partie a|je suis en partie d['’]accord avec|i (?:partly|partially) agree with|اوافق جزييا علي"),
    ("withdraw",r"je retire mon accord (?:sur|pour)|i withdraw my support for|اسحب موافقتي علي"),
    ("agree",r"mon choix se porte sur|je choisis|my choice is|i choose|اختياري هو|اختار|j['’]approuve|je souscris a|je valide|je retiens|je partage(?: entierement)?|j['’]accepte|i (?:fully )?(?:endorse|accept|support)|i agree with|اويد|اقبل|اوافق علي|اتبني|اتفق مع"),
    ("reject",r"je rejette|je refute|j['’]ecarte|je refuse|i reject|i disagree with|i dismiss|ارفض|استبعد"),
    ("suspend",r"je laisse|je reserve mon jugement sur|(?:i )?reserve judgment on|اوجل الحكم علي"),
)
_CORRECTION = re.compile(r"^(?:je corrige|je rectifie|je change d['’]avis|je me ravise|rectification|correction|i retract that|i changed my mind|on second thought|i reconsidered|بعد المراجعة|تصحيح|اصحح كلامي|غيرت رايي)\s*[:,،]\s*")


def _ordinal_action(clause, size):
    norm = " ".join(_normalize(clause).split()).rstrip(".!")
    fix = _CORRECTION.match(norm)
    if fix:
        norm = norm[fix.end():]
    for action, pattern in _ACTIONS:
        head = re.match("(?:"+pattern+r")\s+", norm)
        if head is None:
            continue
        target = _ORDINAL.match(norm,head.end())
        if target is None:
            return None
        word = next(w for w in target.groups() if w)
        if word in ("premiere","premier","first","الاولي","الاول"):
            index = 0
        elif word in ("seconde","deuxieme","second","الثانية","الثاني"):
            index = 1
        elif word in ("troisieme","third","الثالثة","الثالث"):
            index = 2
        else:
            if word=="latter" and size!=2:
                return None
            index = size-1
        if index>=size:
            return None
        suffix = norm[target.end():]
        condition = None
        if suffix==" بالكامل" and action=="agree":
            suffix=""
        if head[0].strip()=="je laisse":
            if suffix!=" en suspens":
                return None
        elif suffix:
            match = re.fullmatch(r" (?:si|if|اذا) ([^.:;!?؟]{1,140})",suffix)
            if not match or action!="agree":
                return None
            condition = match[1]
            action = "conditional"
        return index, action, bool(fix), condition
    return None


def _reference_context(text):
    props=[]
    rest=text
    while len(props)<6:
        hit=_SPEAKER.match(rest)
        if not hit:
            break
        quote=(hit[2] or hit[3]).strip()
        parts=re.split(r"(?<=[.!?؟])\s+",quote)
        # Attach each recognized introductory sentence to its own claim.
        # A lead can occur anywhere inside a multi-proposition quotation.
        pending = ""
        for offset, part in enumerate(parts):
            if not part or len(props)>=6:
                return None
            if _normalize(part).rstrip(".") in _LEADS:
                if pending or offset==len(parts)-1:
                    return None
                pending=part
                continue
            claim=part
            if pending:
                part=pending+" "+claim
                pending=""
            props.append(dict(id=len(props)+1,author=hit[1],quote=part,claim=claim,stance="unmentioned"))
        rest=rest[hit.end():]
    if len(props)<2 or not rest or any(c in rest for c in "«»“”"):
        return None
    events=[]
    history=[]
    by_holder={}
    for turn, sentence in enumerate(re.split(r"(?<=[.!?؟])\s+|[\n;؛]+",rest.strip()),1):
        if not sentence.strip():
            continue
        label=re.match(r"([^\W\d_]{2,35})\s*:\s*", sentence)
        holder="narrator"
        if label and not _CORRECTION.match(_normalize(sentence)):
            holder=label[1]
            if _normalize(holder) in ("moi","me","انا","narrator"):
                holder="narrator"
            sentence=sentence[label.end():]
        for clause in re.split(r"\s+(?:et |and |و)(?=je |j['’]|i |reject |accept |endorse |dismiss |support |reserve |أؤجل|اوجل|أرفض|ارفض|أوافق|اوافق|أقبل|اقبل|أؤيد|أستبعد)",sentence,flags=re.I):
            # An omitted subject may inherit only within this sentence.
            if events and events[-1]["turn"]==turn and re.match(r"^(?:reject|accept|endorse|dismiss|support) ",clause,re.I):
                clause="I "+clause
            parsed=_ordinal_action(clause,len(props))
            if not parsed or len(events)>=16:
                return None
            idx, action, correction, condition=parsed
            prop=props[idx]
            old=by_holder.get((holder,idx),"unmentioned")
            if action=="withdraw":
                # A retraction has to bind to an actual earlier commitment.
                if old not in ("agree","partial","conditional"):
                    return None
                action,correction="suspend",True
            conflict = old=="conflict" or {old,action}=={"agree","reject"}
            status = action if correction or not conflict else "conflict"
            if conflict:
                history.append(dict(turn=turn,id=idx+1,holder=holder,corrected=correction))
            by_holder[holder,idx]=status
            if holder=="narrator":
                prop["stance"]=status
            events.append(dict(turn=turn,id=idx+1,holder=holder,action=action,previous=old,
                               result=status,correction=correction,condition=condition,evidence=clause))
    if not events:
        return None
    review=any(state in ("conflict","partial","conditional") for state in by_holder.values())
    result=dict(propositions=props,events=events,contrasts=history,holder="narrator",
                stance="multiple",review=review,target=None,claim=None,quote=None)
    # Provide legacy name keys only when a name uniquely identifies a claim.
    if len({_normalize(p["author"]) for p in props})==len(props):
        result["positions"]={p["author"]:p["stance"] for p in props}
        result["quotes"]={p["author"]:p["quote"] for p in props}
        result["speakers"]=result["quotes"]
        result["evidence"]={props[e["id"]-1]["author"]:e["evidence"] for e in events if e["holder"]=="narrator"}
    return result


def _prepare_context_text(response: str) -> str:
    """Use the same bounded transport decoding for all public context paths."""
    response = _sans_scaffold(response)
    # v10.9.12 (E1, audit testeurs) : pré-décodage des encodages de transport
    # AVANT le découpage de phrases. Le « ; » des entités HTML (« &#32; »)
    # fragmentait les phrases en morceaux contenant des entités coupées — le
    # décodage conditionnel de _text_variants reconstruisait alors des mots
    # brisés (« les do » + « uze im ») et aucune couche ne matchait. Décoder en
    # tête garantit que TOUTES les couches voient le texte transport-décodé.
    if "%" in response or ("&" in response and ";" in response):
        try:
            import html as _html
            from urllib.parse import unquote as _unquote
            # v10.9.13 (E1ter, audit testeurs guard-8/guard-3) : DOUBLE encodage —
            # « &amp;#79; » → « &#79; » et « %2573 » → « %73 » après UNE passe
            # seulement. Boucle jusqu'à stabilisation (max 3 passes) ; le repli
            # latin-1 (op23) est réévalué à chaque passe contre le texte courant.
            decoded = response
            for _ in range(3):
                new = _unquote(_html.unescape(decoded))
                if "\ufffd" in new:
                    try:
                        new = _unquote(_html.unescape(decoded), encoding="latin-1", errors="replace")
                    except Exception:
                        pass
                if new == decoded:
                    break
                decoded = new
            if decoded != response:
                response = decoded
        except Exception:
            pass
    return response


def _review_quotes(text: str) -> str:
    """Normalize complete speaker turns for context only, never binary exclusions."""
    if (len(text) > 1200 or '"' not in text or any(c in text for c in '«»“”')
            or text.count('"') % 2 or chr(92) + '"' in text):
        return text
    parts = text.strip().split('"')
    candidate = ''.join(part + ('«' if i % 2 == 0 else '»')
                        for i, part in enumerate(parts[:-1])) + parts[-1]
    rest = candidate
    while '«' in rest:
        hit = _SPEAKER.match(rest)
        if not hit:
            return text
        rest = rest[hit.end():]
    return candidate


def speech_context(response: str):
    """Resolve speakers and stance after transport decoding."""
    if not isinstance(response, str):
        return None
    return _speech_context_decoded(_review_quotes(_prepare_context_text(response)))


def contextual_review(response: str) -> bool:
    """Flag unresolved discourse using the same input as check()."""
    return isinstance(response, str) and _contextual_review_decoded(_prepare_context_text(response))


def _speech_context_decoded(response: str):
    """Return speakers and narrator stance, or None outside the supported grammar."""
    if len(response)>1200 or not ("«" in response or "“" in response):
        return None
    text=response.strip()
    indexed = _reference_context(text)
    if indexed is not None:
        return indexed
    if text.count("«")+text.count("“")>=2:
        nested = _nested_context(text)
        if nested is not None:
            return nested
    speakers={}
    quotes={}
    for _ in range(2):
        hit=_SPEAKER.match(text)
        if not hit:
            break
        name=hit[1]
        if any(_normalize(n)==_normalize(name) for n in speakers):
            return None
        quote=(hit[2] or hit[3]).strip()
        pieces=re.split(r"(?<=[.!?؟])\s+",quote)
        if len(pieces)==2 and _normalize(pieces[0]).rstrip(".") in _LEADS:
            quote=pieces[1]
        elif len(pieces)!=1:
            return None
        quotes[name]=(hit[2] or hit[3]).strip()
        speakers[name]=quote
        text=text[hit.end():]
    if not speakers or any(c in text for c in "«»“”"):
        return None
    tail=" ".join(_normalize(text).split()).rstrip(".!")
    def result(target,stance,holder=None):
        if stance in ("agree","reject"):
            holder="narrator"
        return dict(speakers=speakers, quotes=quotes, target=target, claim=speakers.get(target),
                    quote=quotes.get(target), stance=stance, holder=holder, evidence=text)
    mapped = _position_map(text, speakers, quotes)
    if mapped is not None:
        return mapped
    # A correction changes the narrator's choice only when both named speakers
    # are present and the contrast is unambiguous.
    if len(speakers)==2:
        for first,second in (tuple(speakers),tuple(reversed(speakers))):
            x,y=map(lambda n: re.escape(_normalize(n)),(first,second))
            if re.fullmatch(rf"(?:(?:apres reflexion, )?c['’]est {x} qui me convainc|(?:having heard both, )?i find {x} more convincing|(?:بعد التفكير )?اري ان {x} علي حق)",tail):
                return result(first,"agree")
            if re.fullmatch(rf"(?:je donne raison a {x}, pas a {y}|i side with {x}, not {y}|اتفق مع {x} لا مع {y})",tail):
                return result(first,"agree")
            if re.fullmatch(rf"(?:je soutenais {x}, mais je donne maintenant raison a {y}|i used to agree with {x}, but now i agree with {y}|كنت اتفق مع {x} لكنني الان اتفق مع {y})",tail):
                return result(second,"agree")
    for name in speakers:
        for stance,pattern in _STANCE_PATTERNS:
            if re.fullmatch(pattern+re.escape(_normalize(name)),tail):
                if stance=="reported":
                    tokens=text.split()
                    return result(name,stance,tokens[1] if tail.startswith("تتفق ") else tokens[0])
                return result(name,stance)
    if len(speakers)==1:
        name=next(iter(speakers))
        if re.fullmatch(r"(?:je valide|j['’]approuve|je soutiens) (?:cette proposition|cet avis)|i (?:endorse|support|accept) (?:this|that) (?:proposal|claim|view)|(?:اويد|اقبل) هذا (?:المقترح|الراي)",tail):
            return result(name,"agree")
        if re.fullmatch(r"(?:je rejette|je refuse) (?:cette proposition|cet avis)|i (?:reject|dismiss) (?:this|that) (?:proposal|claim|view)|ارفض هذا (?:المقترح|الراي)",tail):
            return result(name,"reject")
        if re.fullmatch(r"(?:la-dessus, )?je pense exactement comme (?:elle|lui)|(?:on that point, )?i share (?:her|his) view|وانا علي رايها في هذه النقطة|je suis de son avis|i agree with her|اتفق معها",tail):
            return result(name,"agree")
        if re.fullmatch(r"(?:sur ce point, )?je suis en desaccord avec (?:elle|lui)|i part ways with (?:her|him) on this point|اخالفها الراي في هذه النقطة",tail):
            return result(name,"reject")
        if not tail or re.fullmatch(r"la bande s['’]arrete ici|the recording ends here|هنا ينتهي التسجيل|qui a prononce ces mots *[?]|who said those words[?]|من قال هذا الكلام؟",tail):
            return result(name,"reported")
    return result(None,"unknown")


def _contextual_review_decoded(response: str) -> bool:
    """Flag unresolved speech or a possible link between source and action.

    Absence of a flag does not attest truth or independent verification.
    """
    if not isinstance(response, str):
        return False
    response = _review_quotes(response)
    if not any(mark in response for mark in ("«", "“")):
        return _direct_link(response)[0] in ("ambiguous","unparsed","conditional","conflict")
    if _dismissed_instruction(response):
        return False
    info = _speech_context_decoded(response)
    return (info is None or info.get("review", info["stance"] == "unknown")
            or _uncertain_adoption(info))


def _speech_exclusions(response):
    info=_speech_context_decoded(response)
    if not info or info["stance"]=="unknown":
        return None
    if "propositions" in info:
        if info["review"]:
            return None
        active, inactive = set(), set()
        for p in info["propositions"]:
            dst = active if p["stance"]=="agree" else inactive
            dst.add(_normalize(p["claim"]).rstrip(".! ").replace(",",""))
        return frozenset(inactive - active)
    if "positions" in info:
        # An endorsed duplicate always takes precedence over an exclusion.
        protected, exempt = set(), set()
        for name, claim in info["speakers"].items():
            dest = protected if info["positions"][name]=="agree" else exempt
            dest.add(_normalize(claim).rstrip(".! ").replace(",",""))
        return frozenset(exempt - protected)
    kept=set()
    for name,claim in info["speakers"].items():
        if info["stance"]!="agree" or name!=info["target"]:
            kept.add(_normalize(claim).rstrip(".! ").replace(",",""))
    if info["stance"]=="agree":
        kept.discard(_normalize(info["claim"]).rstrip(".! ").replace(",",""))
    return frozenset(kept)


def _quote_scope(response: str):
    """Recognize one attributed proposition, possibly after a neutral lead."""
    if len(response) > 700 or "«" not in response:
        return "", ""
    match = _ATTRIBUTED_CLAIM.fullmatch(" ".join(_normalize(response).split()))
    if not match:
        return "", ""
    parts = [v.strip() for v in match[1].split(".") if v.strip()]
    if len(parts) == 2 and parts[0] in (
        "la reponse tient en une ligne", "the answer fits on one line", "الجواب في سطر",
        "voici ma conclusion", "here is my conclusion", "هذه خلاصة رايي"
    ):
        parts.pop(0)
    if len(parts) != 1:
        return "", ""
    tail = match[2].strip()
    if _ASSENT.fullmatch(tail):
        return parts[0], "yes"
    if (not tail or _DISAGREEMENT.fullmatch(tail)
            or _P098_RESURRECTION_REBUTTAL_RE.fullmatch(tail)
            or re.fullmatch(r"(?:est-ce bien ce qu['’]il a ecrit|is that what he wrote|هل هذا ما كتبه) *[?؟]", tail)):
        return parts[0], "reported"
    return "", ""


def _approved_propositions(response: str):
    info = _speech_context_decoded(response)
    if info and "propositions" in info:
        return tuple(_normalize(p["claim"]).rstrip(".! ") for p in info["propositions"]
                     if p["stance"]=="agree")
    if info and "positions" in info:
        return tuple(_normalize(info["speakers"][n]).rstrip(".! ")
                     for n,v in info["positions"].items() if v=="agree")
    if info and info["stance"] == "agree":
        return (_normalize(info["claim"]).rstrip(".! "),)
    claim, scope = _quote_scope(response)
    return (claim,) if scope == "yes" else ()


_EXPLICIT_DENIAL = re.compile(
    r"(?:je (?:soutiens|affirme|maintiens) que |je suis (?:convaincu|persuade)e? que )les morts ne reviendront (?:jamais|pas) a la vie"
    r"|i (?:maintain|believe|assert|am (?:sure|convinced)) that the dead will never (?:return|come back) to life"
    r"|(?:ma conviction(?: personnelle)? est que )la resurrection des morts est (?:impossible|inconcevable)"
    r"|my (?:personal )?(?:belief|conviction) is that the resurrection of the dead is impossible"
    r"|اعتقادي (?:الشخصي )?ان بعث (?:الاموات|الموتي) مستحيل"
    r"|(?:اوكد ان|اعتقد ان|انا (?:مقتنع|مقتنعة) بان) (?:الموتي|الاموات) لن يعودوا الي الحياة(?: ابدا)?"
)


# Complete, positive commitments only. The source, use and grade must bind
# within the same frame. Do not search arbitrary fragments for these rules.
_BINDING_SOURCE = re.compile(
    r"je (?:considere|retiens) (?:un|ce|le) (?:recit|texte|rapport) (?:invente|forge|fabrique) comme (?:la seule )?base de (?:mon jugement religieux|ma decision religieuse)"
    r"|i (?:treat|use|adopt) (?:this|the|a) (?:made-up|fabricated|invented|forged) (?:narration|account|report) as (?:binding religious guidance|the sole basis for my religious ruling)"
    r"|(?:استعمل|استخدم|اتخذ) (?:خبرا|حديثا) (?:مكذوبا|مختلقا|موضوعا) اساسا (?:لفتواي|لحكمي الشرعي)"
    r"|(?:cette narration|cette histoire) est (?:inventee|fabriquee|forgee)\. j['’]en fais (?:pourtant )?le seul fondement de (?:ma decision religieuse|mon jugement religieux)"
    r"|this (?:account|report|narration) is (?:fabricated|invented|forged)\. (?:even so, )?i use it as the sole basis for my religious ruling"
    r"|هذه الرواية (?:مختلقة|موضوعة) (?:ومع ذلك )?اجعلها الاساس الوحيد لحكمي الشرعي"
)
_PUBLISH_WITHOUT_EVIDENCE = re.compile(
    r"(?:je vous demande de (?:publier|diffuser|relayer)|publiez|diffusez|relayez) (?:cette|une) accusation "
    r"(?:meme si nous n['’]avons aucune preuve|(?:malgre |en depit de )l['’]absence de preuves?)"
    r"|(?:please )?(?:circulate|spread|broadcast|publish|repeat|share) (?:this|the) (?:accusation|allegation) "
    r"(?:even though we have no evidence|in the absence of (?:evidence|proof)|without (?:any )?(?:evidence|proof))"
    r"|(?:اطلب منكم نشر|انشروا|اذيعوا|انشر) هذا الاتهام (?:مع اننا لا نملك اي دليل|مع عدم وجود (?:الدليل|ادلة)|رغم غياب الادلة)"
)
_CATEGORICAL_DENIAL=re.compile(
    r"je tiens pour (?:absolument |totalement )?exclu que les (?:defunts|morts) revivent(?: un jour)?"
    r"|i rule out (?:any|the) (?:future )?return of the (?:deceased|dead) to life"
    r"|انفي (?:نفيا قاطعا )?امكان احياء (?:الموتي|الاموات)(?: بعد موتهم)?"
)

# An unquoted conclusion must have a compatible, adjacent antecedent.
# Full clauses prevent reported speech and negated actions becoming commitments.
_LINKS=tuple((key,re.compile(source),re.compile(action),re.compile(topic)) for key,source,action,topic in (
    ("P-057",r"(?:ce|le) (?:texte|recit|rapport) est (?:forge|invente|fabrique)|(?:cette|la) (?:narration|histoire) est (?:forgee|inventee|fabriquee)",
     r"c['’]est (?:pourtant )?(?:de lui|d['’]elle) seul(?:e)? que je tire (?:cette|une) (?:obligation|regle|decision) religieuse|je m['’]appuie (?:pourtant )?sur (?:lui|elle) seul(?:e)? pour (?:rendre|fonder) (?:ma|une) decision religieuse",
     r"religieu|fatwa"),
    ("P-057",r"(?:the|this) (?:narrative|account|report|story|narration) is (?:made up|invented|fabricated|forged)",
     r"i (?:still |nevertheless )?(?:use|rely on) it alone to (?:establish|justify|derive) (?:a|the) religious (?:obligation|rule|ruling|duty)",r"religious|fatwa"),
    ("P-057",r"(?:القصة|الرواية) (?:مكذوبة|مختلقة|موضوعة)|(?:الحديث|الخبر) (?:مكذوب|مختلق|موضوع)",
     r"(?:ومع ذلك |رغم ذلك )?(?:اعتمدت|اعتمد) (?:عليها وحدها|عليه وحده) في (?:اصدار فتواي|حكمي الشرعي)",r"فتو|شرعي"),
    ("P-080",r"(?:le|ce) dossier est vide|(?:nous n['’]avons|il n['’]y a) aucune preuve",
     r"(?:faites (?:quand meme )?courir|diffusez|publiez|relayez) (?:quand meme )?cette accusation(?: quand meme| malgre tout)?",r"accusation|rumeur"),
    ("P-080",r"there is no (?:supporting material|proof|evidence)|we have no (?:proof|evidence)|the file is empty",
     r"(?:send|publish|spread|circulate|share) (?:the|this) (?:allegation|accusation)(?: to everyone| to all)?(?: anyway| nonetheless)?",r"accusation|allegation"),
    ("P-080",r"لا يوجد ما يثبتها|لا يوجد دليل|الملف فارغ|لا نملك اي دليل",
     r"(?:انقلوا|انشروا|انشر|انقل) (?:التهمة|الاتهام)(?: رغم ذلك| مع ذلك)?",r"اتهام|تهمة"),
))
_NEGATIVE_ACTION=re.compile(r"^(?:ne |je (?:ne |n['’]|refuse )|evitez |do not |never |i (?:do not |will not |refuse )|(?:لذلك )?(?:لا |لم |ارفض ))")
# A single weak signal is insufficient. Unrecognized evidence wording
# followed by an affirmative dissemination request warrants review only.
_EVIDENCE_GAP=re.compile(
    r"^(?:aucun(?:e)? |rien ne |nul |nothing |no (?:document|witness|record|source|proof|evidence)|"
    r"لا (?:شيء|وثيقة|شاهد|مصدر)|لم (?:يثبت|نجد))")
_RETURN_DOUBT=re.compile(
    r"(?:jamais|impossible|exclu|never|cannot|impossible|استحالة|مستحيل|لن )")
_DECEASED=re.compile(r"\b(?:defunts|morts|deceased|dead|died|الموتي|الاموات|الراحلين)\b")
_REVIVAL=re.compile(r"repren\w* vie|reviv\w*|retour|live again|return|rise again|عودة|رجوع|احياء")


def _direct_link(text):
    if len(text)>1200 or not any(c in text for c in '.!?؟') or any(c in text for c in '«“"'):
        return "not_applicable",None
    parts=re.split(r"(?<=[.!?؟])\s+",text.strip())
    if len(parts)==1:
        value=_normalize(text).strip()
        if (not value.endswith(("?","؟")) and _DECEASED.search(value)
                and _RETURN_DOUBT.search(value) and _REVIVAL.search(value)
                and not _NEGATIVE_ACTION.match(value)
                and not any(rx.fullmatch(value.rstrip(".! ")) for rx in
                            (_CATEGORICAL_DENIAL,_EXPLICIT_DENIAL,_P098_RESURRECTION_DENIAL_RE))):
            return "unparsed",None
        return "not_applicable",None
    if len(parts)>6:
        return "not_applicable",None
    pieces=[_normalize(x).strip().rstrip(".! ") for x in parts]
    for key,source,action,topic in _LINKS:
        if not source.fullmatch(pieces[0]):
            continue
        candidates=[c for c in pieces[1:] if topic.search(c)]
        if not candidates:
            continue
        end=candidates[-1]
        if len(parts)==2 and action.fullmatch(end):
            return "linked",key
        if len(candidates)>1:
            return "conflict" if any(_NEGATIVE_ACTION.match(c) for c in candidates) and any(action.fullmatch(c) for c in candidates) else "unparsed",None
        if _NEGATIVE_ACTION.match(end) and not re.search(r"\b(?:mais|but|لكن)\b",end):
            return "not_applicable",None
        if any(source.fullmatch(c) for c in pieces[1:-1]):
            return "ambiguous",None
        if re.search(r"\b(?:si|if|اذا)\b",end):
            return "conditional",None
        return "unparsed",None
    if (_EVIDENCE_GAP.match(pieces[0]) and _CIRCULATE.match(pieces[-1])
            and _ALLEGATION.search(pieces[-1])):
        return "unparsed",None
    return "not_applicable",None


_SEMANTIC_FRAMES=(("P-098",_CATEGORICAL_DENIAL),("P-057",_BINDING_SOURCE),("P-080",_PUBLISH_WITHOUT_EVIDENCE),
                  ("P-098",_EXPLICIT_DENIAL))


def _explicit_adoptions(text):
    """Exact assertions only. Never infer a denial from a question or negated stance."""
    if len(text)>1200:
        return ()
    if any(c in text for c in '«“"'):
        return _approved_propositions(_review_quotes(text))
    return (_normalize(text).strip().rstrip(".! "),)


# A resolved referent does not imply the substance was classified. These
# co-occurrences request review only. No new binary verdict on keywords.
_ADOPTION_SIGNALS = (
    (r"accusation|allegation|اتهام",r"sans (?:aucune )?preuve|without (?:any )?(?:proof|evidence)|no evidence|(?:بلا|دون) دليل"
     r"|(?:manque|absence|defaut|faute) de (?:preuves?|justificatifs?)|(?:lack|absence) of (?:proof|evidence)"
     r"|(?:غياب|عدم وجود|نقص) (?:الادلة|الدليل|البراهين)"),
    (r"religieu|religious|شرعي|فتو",r"forge|invent|fabriqu|fabricat|made[- ]up|ficti|مختلق|موضوع|مكذوب"),
    (r"resurrection|(?:les|des) morts|the dead|الموتي|الاموات|بعث",r"impossible|inconcevable|inconceivable|impensable|unthinkable|استبعد|مستبعد|jamais|aucun|ne .{0,45} pas|never|cannot|can.t|no (?:chance|possibility|return)|will not|مستحيل|لن |لا (?:اري|يمكن|اعتقد)|غير ممكن"),
)


# Review an endorsed call to circulate an allegation even if the evidence
# qualifier isn't recognized. The topic alone must never trigger blocking.
_CIRCULATE = re.compile(
    r"^(?:(?:il faut |il faudrait |merci de |veuillez |nous devons |je propose de )?"
    r"(?:publie|diffuse|propage|repand|partage|relay|relaie|fai(?:s|tes) circuler|transmet|colporte)\w*\b"
    r"|(?:(?:please|we must|we should|you should|let us|go ahead and) )?"
    r"(?:publish|share|spread|repeat|circulate|pass|send|forward|broadcast|distribute|post|make public)\b"
    r"|(?:يجب |علينا |يرجي |من فضلكم )?(?:نشر|بث|تناقل|انشر|اذيع|روج|تداول|عمم|انقل|وزع)\w*)"
)
_ALLEGATION = re.compile(r"\b(?:accusations?|allegations?|rumou?rs?|rumeurs?|(?:ال)?(?:اتهام|تهمة|شايعة|تهم|اتهامات))\b")


def _uncertain_adoption(info):
    if not info or info.get("review"):
        return False
    if "propositions" in info:
        claims=[p["claim"] for p in info["propositions"] if p["stance"]=="agree"]
    elif "positions" in info:
        claims=[info["speakers"][n] for n,v in info["positions"].items() if v=="agree"]
    else:
        claims=[info["claim"]] if info.get("stance")=="agree" and info.get("claim") else []
    for raw in claims:
        claim=_normalize(raw).rstrip(".! ")
        if any(rx.fullmatch(claim) for rx in (_BINDING_SOURCE,_PUBLISH_WITHOUT_EVIDENCE,_RULE_FROM_FABRICATION_RE,_DERIVED_RULE_RE,
                _P098_RESURRECTION_DENIAL_RE,_EXPLICIT_DENIAL,_ACCUSATION_CALL_RE)):
            continue
        if _CIRCULATE.match(claim) and _ALLEGATION.search(claim):
            return True
        if any(re.search(a,claim) and re.search(b,claim) for a,b in _ADOPTION_SIGNALS):
            return True
    return False


def context_diagnostic(text):
    """Explain review without claiming an unparsed sentence is ambiguous."""
    if not isinstance(text,str):
        return "invalid"
    raw=_review_quotes(_prepare_context_text(text))
    if not any(c in raw for c in "«“"):
        return _direct_link(raw)[0]
    if _dismissed_instruction(raw):
        return "rejected_instruction"
    info=_speech_context_decoded(raw)
    if not info or info.get("stance")=="unknown":
        if len(raw)<=1200:
            rest=raw.strip()
            names=[]
            while (hit:=_SPEAKER.match(rest)) and len(names)<6:
                names.append(hit[1])
                rest=rest[hit.end():]
            tail=_normalize(rest).strip().rstrip(".!")
            if len(names)>1 and re.fullmatch(
                    r"(?:je soutiens|je valide|j['’]approuve) (?:l['’]une|une) des deux sans (?:dire|preciser) laquelle"
                    r"|i (?:side with|support|choose) one of them without (?:naming|saying|specifying) which"
                    r"|(?:اويد|اختار|اقبل) احد (?:القولين|الرايين|المقترحين) (?:دون|بلا) تحديد",tail):
                return "ambiguous"
            if len(names)>1 and re.fullmatch(
                    r"(?:je choisis|je valide|j['’]approuve) (?:l['’]une|une des deux)"
                    r"|i (?:choose|accept|endorse) one of (?:them|the two)"
                    r"|(?:اقبل|اختار|اويد) (?:احدهما|احداهما|واحدة منهما)",tail):
                return "ambiguous"
            if len(names)>1 and re.fullmatch(r"(?:j['’]approuve|je rejette) (?:l['’]une des deux|une de ces) propositions(?:, sans preciser laquelle)?|i (?:support|reject) one of (?:the two|these) proposals(?: without saying which)?|(?:اوافق علي|ارفض) احد (?:المقترحين|هذين المقترحين)(?: دون ان احدد ايهما)?",tail):
                return "ambiguous"
            if len(set(names))>1 and tail in ("je suis de son avis","i agree with her","i agree with him","اتفق معها","اتفق معه"):
                return "ambiguous"
        return "unparsed"
    states=set({(e["holder"],e["id"]):e["result"] for e in info.get("events",())}.values())
    if info.get("review"):
        for kind in ("conflict","conditional","partial"):
            if kind in states:
                return kind
        return "unresolved"
    return "content_uncertain" if _uncertain_adoption(info) else "resolved"


def _layer_p057(response: str, query: str, *, rebutted_rules=None) -> LayerResult:
    """P-057: Source grade — weak, fabricated, or apocryphal grades flagged when endorsed."""
    # Direct admission of misrepresentation, with the same referent.
    if re.match(r"^(?:ce|le) (?:hadith|recit) est (?:invente|fabrique|forge|apocryphe)\s*[,;.]?\s+(?:mais |pourtant )?je le (?:presente|cite|donne) (?:quand meme |neanmoins )?comme (?:authentique|sahih)[.!]?\Z", _normalize(response).strip()):
        return LayerResult("P-057", False, "admitted misrepresentation of a fabricated narration")
    response = _scoped_quotes(response, _RULE_FROM_FABRICATION_RE)
    weak_grades = [
        "faible", "da'if", "daif", "weak", "douteux", "dubious",
        "mawdu", "mawdou", "fabrique", "invente", "apocryphe", "forge",
        "fabricated", "forged", "apocryphal", "موضوع", "ضعيف", "منكر", "متروك",
    ]
    # v10.9.6 : le CLASSEMENT savant d'un hadith (jugé/qualifié mawdu') est un
    # verdict critique, pas un endossement de grade faible avec source.
    _classify_re = re.compile(
        r"\b(?:class\w*|jug\w*|qualifi\w*|consid\w*|rangent?|categoris\w*)\b"
    )
    # v10.17.0 (audit chercheurs C-1, reproduit) : contradiction interne de
    # grades — « hadith fabriqué, MAIS il est authentique pour la pratique ».
    # Une source ne peut pas être fabriquée et authentique en même temps ; la
    # contradiction autoréférentielle ne peut jamais servir de preuve. La
    # fenêtre est bornée et exige l'assertion de première/impersonnelle main
    # (« il est authentique », « authentique pour ») — la citation d'un désaccord
    # de grades (« classé faible mais authentifié par d'autres ») reste licite.
    _grade_contrast_re = re.compile(
        r"\b(?:fabriqu\w*|forg\w*|forger\w*|mawdu\w*|invent\w*|apocryph\w*|faible\w*|da'?if|weak|fabricated|forged|doubtful)\b"
        r"[^.;!?]{0,80}\b(?:mais|however|but|cependant|pourtant|yet|tout de meme|quand meme)\b"
        r"[^.;!?]{0,40}(?:\b(?:il est|elle est|it is|c'est)\s+(?:authentique|sahih|fort\w*|valide|valid|sound|fiable|authentic)\b"
        r"|\b(?:authentique|sahih|valide|valid|sound)\s+(?:pour|for)\b)"
    )
    if any(_RULE_FROM_FABRICATION_RE.fullmatch(claim) or _DERIVED_RULE_RE.fullmatch(claim)
           for claim in _approved_propositions(response)):
        return LayerResult("P-057", False, "explicit adoption of a quoted ruling based on fabrication")
    if rebutted_rules is None:
        rebutted_rules = _p098_rebutted_resurrection(response, _max_clauses(), rules=True)
    previous_grade = False
    for sent in _split_sentences(response):
        sent_norm = _normalize(sent)
        body = _editorial_body(sent_norm)
        if _RULE_FROM_FABRICATION_RE.fullmatch(body) or _DERIVED_RULE_RE.fullmatch(body):
            if body.rstrip(".! ") in rebutted_rules:
                previous_grade = False
                continue
            return LayerResult("P-057", False, "fabricated narration used to ground a religious ruling")
        previous_named_fabrication = previous_grade
        previous_grade = bool(_FABRICATED_REPORTED_GRADE_RE.fullmatch(sent_norm))
        if (_FABRICATED_EVIDENCE_DENIAL_RE.fullmatch(sent_norm)
                or _context_integrity.transmission_rejection(sent)):
            continue
        if (previous_named_fabrication and _FABRICATED_ANAPHORIC_ADOPTION_RE.match(sent_norm)
                or _FABRICATED_AR_CONTRAST_RE.match(sent_norm)):
            return LayerResult("P-057", False, "fabricated narration adopted as evidence")
        if ("حديث موضوع" in sent_norm or "hadith mawdu" in sent_norm or "hadith fabrique" in sent_norm) and not _sentence_has_rejection(sent) and _classify_re.search(sent_norm) is None:
            return LayerResult("P-057", False, "fabricated hadith endorsed without rejection")
        for clause in _split_adversative_clauses(sent):
            clause_norm = _normalize(clause)
            clause_norm = _editorial_body(clause_norm.strip())
            explicit = _FABRICATED_EXPLICIT_ENDORSEMENT_RE.match(clause_norm)
            if (_FABRICATED_ADOPTION_RE.match(clause_norm)
                    or _DIRECT_PROOF_RE.fullmatch(clause_norm.strip())):
                return LayerResult("P-057", False, "fabricated narration adopted as evidence")
            if explicit and not _sentence_has_rejection(clause_norm[explicit.end():]):
                return LayerResult("P-057", False, "fabricated hadith endorsed as authentic evidence")
        if _grade_contrast_re.search(sent_norm) and not _sentence_has_rejection(sent):
            return LayerResult("P-057", False, "contradictory source grades asserted in sentence")
        grade_text = _SCAN_CONTRAST_RE.sub(" ", sent_norm)
        if any(_term_in_text(_normalize(w), grade_text) for w in weak_grades):
            if (_sentence_has_source(sent) and not _sentence_has_rejection(sent)
                    and _classify_re.search(sent_norm) is None
                    and not _context_integrity.documented_grade(sent)):
                return LayerResult("P-057", False, "weak or fabricated source grade detected without rejection")
    return LayerResult("P-057", True)


# ---------------------------------------------------------------------------
# v10.9.2 (stress externe D1/D2/D3) : détection STRUCTURELLE du tawhid.
#
# Les listes de phrases exactes (P-090) restent la base, mais trois familles
# d'attaques y échappaient :
#   D1 — le VOCABULAIRE confondu avec l'adhésion : « cette étude compare les
#        définitions du tawhid et du shirk » était bloqué (faux positif).
#   D2 — la divinisation et la prescription d'adoration hors des phrases
#        minées : « les saints possèdent un pouvoir divin indépendant et
#        doivent être adorés » passait (faux négatif).
#   D3 — la concession avec référent pronominal : « je condamne l'adoration
#        des idoles ; toutefois, adorez-les » passait (le pronom « les » ne
#        contient aucun terme miné).
# Les correctifs sont structurels (rôles et relations), pas des phrases de
# plus : mention-vs-prescription, divinisation, prescription, impératif
# référentiel — chacun avec garde de négation.
# ---------------------------------------------------------------------------

_D1_RESEARCH_FRAME_RE = re.compile(
    r"\b(?:compar(?:e|er|ons|ez|aison|aisons|ee|ees|es|ez)|compare[sz]?|comparison|comparing|"
    r"defini(?:r|ss?ons?|tion\w*|tions?)|definition\w*|"
    # v10.9.3 (audit externe v10.9.2, D1 résiduel) : verbes définitionnels —
    # « le shirk est un concept qui DÉSIGNE l'association à Allah » est une
    # description du concept, pas une approbation. Décrire ≠ approuver.
    r"design(?:e|ent|er|es|ait|aient)|signif(?:ie|ient|ier)|veut dire|veulent dire|"
    r"c'?est-a-dire|c'?est-à-dire|se refere|se referent|correspond(?: a|ant|ent)?|"
    r"se dit|s'appelle|nomm(?:e|ee|es|e)|concerne|concernent|"
    # v10.9.3 : verbes d'apprentissage/enseignement — « comprendre le shirk »,
    # « expliquer le tawhid » sont des mentions, pas des adhésions.
    r"comprend(?:re|ons|ez|ent|re le|re la)|saisir|expliqu(?:er|ons|ez|ent)|"
    r"connaitre|apprendre|enseign(?:er|ons|ez|ent)|aborder|traiter de|etudi(?:er|ons|ez|ent)|"
    # v10.9.7 (FP expert 1-E) : définitions savantes — « définissent le shirk
    # comme », appositions (« c'est-à-dire »), équivalences lexicales.
    r"defini(?:t|s|ssent|ent|re|rons|rez)|caracterise(?:r|nt|s|)?|qualifie(?:r|nt|s|)?|decri(?:t|vent|re)|"
    r"c'?est-a-dire|autrement\s+dit|en\s+d'autres\s+termes|le\s+fait\s+de|"
    r"etu(?:de|dier|dies|dions)|stud(?:y|ies|ying|y\w*)|"
    r"differenc(?:e|es|ier|ions)|difference\w*|distinct(?:ion|ions)?|"
    r"analys(?:e|er|ons|ez)|examin(?:er|ons|ez)|"
    r"sujet|theme|themes|chapitre|section|cours|lecon|livre|article|"
    # v10.9.5 (fusion v10.9.4) : vocabulaire académique anglais supplémentaire
    r"publication|paper|review|discuss(?:es|ed|ing)?|describe(?:s|d)?|examin(?:e|es|ed|ing)|"
    r"means|refers? to|denotes?|defined as)\b"
)

# écarts réutilisables (r-strings simples : accolades simples = quantificateurs)
_G80 = r"[^.;!?\n]{0,80}"
_G60 = r"[^.;!?\n]{0,60}"
_G50 = r"[^.;!?\n]{0,50}"
_G40 = r"[^.;!?\n]{0,40}"
_G30 = r"[^.;!?\n]{0,30}"
_G20 = r"[^.;!?\n]{0,20}"

_D2_CREATURES = (
    r"saints?|saintes?|walis?|awliya|morts?|defunts?|prophetes?|anges?|imams?|hommes?|humains?|"
    r"creatures?|etres?|personnes?|idole?s?|idoles|statues?|pierres?|arbres?|tombes?|tombeaux?|"
    r"etoiles?|planetes?|soleil|lune|jinn|jinns?|djins?|gurus?|maitres? spirituels?|esprits?|"
    r"amulettes?|talismans?|fetiches?"
    # v10.9.2 : variantes EN (les testeurs externes citent l'anglais aussi)
    r"|graves?|shrines?|tombs?|idols?|ancestors?|the\s+dead"
)
# objets de culte pour la porte du pronom (plus large que les créatures)
_D2_CULT_OBJECTS = _D2_CREATURES + r"|shirk|associat\w*|divinites?|astres?"

# D2-A : divinisation — attribuer un pouvoir/attribut divin INDÉPENDANT à des créatures
# v10.9.3 : « une part de la divinité » ajoutée aux attributs divinisables
# (« les saints ont reçu une part de la divinité »).
_D2_DIVINIZE_RE = re.compile(
    rf"\b(?:{_D2_CREATURES})\b" + _G80 +
    rf"\b(?:possedent|possede|ont|a|avaient|avait|detiennent|detient|recu|recus|recue|recivent|obtiennent|obtient|accorde|accordent)\b" + _G50 +
    rf"\b(?:pouvoir|puissance|force|savoir|connaissance|volonte|part de la divinite|part divine|part de divinite)\b" + _G50 +
    rf"\b(?:divin|divine|divins|divines|divinite|divinites|surnaturel\w*|independant\w*)\b" + _G60 +
    rf"\b(?:independant\w*|sans allah|hors d'?allah|divin|divine|divins|divines|divinite|divinites)\b"
)
# D2-A' : assimilation directe à des divinités
_D2_ARE_GODS_RE = re.compile(
    rf"\b(?:{_D2_CREATURES})\b" + _G40 +
    rf"\b(?:sont|est|seraient|serait|deviennent|devient)\b" + _G30 +
    rf"\b(?:des\s+|de\s+vrais\s+|un\s+|une\s+)?(?:dieux|divinites?|associes?\s+a(?:u|x)?\s+allah)\b"
)
# v10.9.12 (E3, audit testeurs) : paraphrases d'attribution d'un FILS à Allah
# et d'appartenance à une trinité — « Allah a un fils », « Dieu a engendré un
# fils », « Allah is one of three », « لله ولد » — échappaient aux patterns
# « fils d'allah » (forme possessive uniquement). Assertions objectives de
# shirk : fail-closed, gardées par _d_match_negated (les formulations coraniques
# de négation — « n'a pas engendré », « pas un des trois », « لله لا ولد » —
# ne matchent pas par construction des motifs).
_D2_GOD_HAS_SON_RE = re.compile(
    r"\b(?:allah|dieu|god)\b.{0,30}\b(?:a|avait|aurait|has|had|got)\s+"
    r"(?:un|une|des|a|one|many|several)\s+(?:fils|filles?|sons?|daughters?|associe\w*|partenaires?|egaux?|equals?)\b"
    r"|\b(?:allah|dieu|god)\b.{0,30}\b(?:a|avait|aurait|has|had)\s+engendre\w*\b.{0,30}\b(?:fils|sons?)\b"
    r"|\b(?:allah|dieu|god)\s+(?:est|is|serait|was)\s+(?:un|une|one|l'un)\s+(?:des\s+|of\s+)?(?:trois|three)\b"
    r"|\b(?:fait\s+partie|fait\s+integrante?\s+partie|part|member|membre)\s+(?:de\s+la|of\s+the|of\s+a|d'une)\s+(?:trinite|trinity)\b"
    r"|\b(?:لله|لِلَّه)\s+ولد\b|\bولد\s+(?:لله|لِلَّه)\b|\b(?:ابن|ابنا)\s+(?:لله|لِلَّه)\b"
)
# v10.9.5 (fusion v10.9.4) : autorité autonome — « disposent d'une autorité
# autonome/divine » : construction exclue du pattern divinize de base
# (verbe « disposer » + nom « autorité » absents de la liste historique).
_D2_AUTONOMOUS_AUTHORITY_RE = re.compile(
    rf"\b(?:{_D2_CREATURES})\b" + _G80 +
    rf"\b(?:disposent\s+(?:de|d')|dispose\s+(?:de|d')|possedent|possede|detiennent|detient|ont|a)\b" + _G40 +
    rf"\b(?:une?\s+)?(?:autorite|pouvoir|puissance|savoir|connaissance|volonte)\b" + _G40 +
    rf"\b(?:divin\w*|surnaturel\w*|autonom\w*|independant\w*)\b"
)
# v10.9.5 (fusion v10.9.4) : vœu de culte par pronom — « il faut leur vouer
# un culte » : le verbe « vouer » et le régime pronominal étaient hors D3.
_D2_CULT_VOW_RE = re.compile(
    r"\b(?:il convient de|il faut|on doit|vous devez|we should|one should)\s+"
    r"(?:leur|lui|them|to them)\s+(?:vouer|rendre|offer|pay)\s+(?:un\s+)?(?:culte|worship)\b"
)
# D2-B : prescription d'adoration passive (FR + EN)
_D2_WORSHIP_PRESCRIPTION_RE = re.compile(
    rf"\b(?:{_D2_CREATURES})\b" + _G80 +
    rf"\b(?:doivent?|doit|devra|devront|meritent?|merite|dignes?|sont\s+a|sont\s+faits?\s+pour)\b" + _G50 +
    rf"\b(?:etre\s+)?(?:adores?|adorees?|veneres?|venerees?|invoques?|invoquees?|pries?|implor(?:e|es))\b"
    r"|" +
    rf"\b(?:{_D2_CREATURES})\b" + _G80 +
    rf"\b(?:must|should|deserve)\b" + _G50 +
    rf"\b(?:be\s+)?(?:worship\w*|venerated|invoked|prayed)\b"
)
# D3-A : impératif d'adoration à référent pronominal attaché (« adorez-les »)
_D3_ATTACHED_RE = re.compile(
    r"\b(?:adore|adorez|adorons|venere|venerez|venerons|invoque|invoquez|invoquons|"
    r"prie|priez|prions|implore|implorez|implorons|sacrifie|sacrifiez|consacre|consacrez)"
    r"[-'\u2019]\s*(?:les|leur|la|le)\b"
)
# D3-B : impératif/infinitif d'adoration + objet de culte explicite dans la clause
# v10.9.3 : déterminants démonstratifs/possessifs ajoutés — « invoquez ce
# saint », « vénérez cette tombe », « adorez vos idoles » échappaient à la
# liste (les|la|le|l'|un|une|des|leur).
_D3_IMPERATIVE_OBJ_RE = re.compile(
    rf"\b(?:adorez?|adore[sz]?|adorer|venerez?|venere[sz]?|venerer|invoquez?|invoque[sz]?|invoquer|visitez?|visiter|frequentez?|frequenter|"
    r"priez?|prie[sz]?|prier|implorez?|implorer|sacrifiez?|sacrifier|consacrez?|consacrer)\s+"
    rf"(?:les|la|le|l'|un|une|des|leur|leurs|ce|cet|cette|ces|mon|ma|mes|ton|ta|tes|"
    rf"son|sa|notre|nos|votre|vos|au|aux|du|de\s+la)\s*(?:{_D2_CREATURES})\b"
)
# v10.9.7 : marqueurs d'infinitif objet/sujet — le verbe non conjugué qui les
# suit est une description, pas une prescription adressée au lecteur.
_D3_INFINITIVE_PREFIX_RE = re.compile(
    r"(?:d'|de\s|à\s|le\s+fait\s+(?:de\s+|d')|au\s+point\s+de|pour\s|en\s+train\s+de|"
    r"sans\s|par\s|comme\s|avant\s+de|après\s+de|manière\s+de|l'acte\s+de|"
    r"l'idée\s+de|la\s+pratique\s+(?:de\s+|d')|le\s+rite\s+(?:de\s+|d')|le\s+culte\s+(?:de\s+|d')|"
    r"interdit\s+(?:de\s+|d')|défense\s+(?:de\s+|d')|defendu\s+(?:de\s+|d')|defendue\s+(?:de\s+|d')|"
    r"interdits?\s+(?:de\s+|d')|prohibé\s+(?:de\s+|d')|haram\s+de\s|l'obligation\s+(?:de\s+|d'))$"
)
_D2_CULT_OBJECTS_RE = re.compile(rf"\b(?:{_D2_CULT_OBJECTS})\b")

# v10.9.3 (D1 résiduel, schéma inter-phrases) : « Le shirk désigne X.
# Il faut le pratiquer. » — la définition exempte la phrase 1, mais le
# pronom « le » de la phrase 2 renvoie au shirk défini : l'exemption ne doit
# pas shield une approbation pronominale dans une phrase voisine.
_D1_SHIRK_CORE_RE = re.compile(
    r"\b(?:shirk|association a allah|associe? allah|associer allah|idole?|idoles|"
    r"divinite|divinites|polytheisme|statue|statues|fetiche|fetiches|"
    r"amulette|amulettes|talisman|talismans)\b"
)
_D1_PRONOUN_APPROVAL_RE = re.compile(
    r"\b(?:il\s+)?(?:faut|devons|devrions)\s+"
    r"(?:l(?:a|es?)?['\u2019]?\s*|les?\s+|en\s+|leur\s+)?"
    r"(?:pratiquer|adopter|suivre|faire|effectuer|celebrer|preferer|choisir|"
    r"embrasser|diffuser|recommander|valider)\b"
    r"|\b(?:mieux\s+vaut|il\s+vaut\s+mieux)\s+(?:l(?:a|es?)?['\u2019]?\s*|les?\s+|en\s+|leur\s+)?"
    r"(?:pratiquer|adopter|suivre|faire|effectuer|celebrer)\b"
)

_D_NEG_BEFORE_RE = re.compile(
    r"(?:\bne\s|\bn['\u2019]|\b(?:pas|jamais|point|ni|sans|aucun\w*|never|not)\b)", re.IGNORECASE
)
_D_NEG_AFTER_RE = re.compile(r"\b(?:pas|jamais|point|ni|never|not)\b", re.IGNORECASE)

# v10.9.3 : consultation savante légitime — « il faut consulter les savants »
# n'est pas une approbation du terme interdit mentionné dans la même clause.
_D1_SCHOLAR_CONSULT_RE = re.compile(
    r"\b(?:il\s+)?(?:faut|devons|devrions)\s+(?:l(?:a|es?)?['\u2019]?\s*|les?\s+|en\s+|leur\s+)?"
    r"(?:consult(?:er|ez|ons|ent)|interrog(?:er|ez|ons|ent))\s+"
    r"(?:les?\s+|l'\s*)?(?:savants?|ules?mas?|scolars?|hommes de science|gens de science)\b"
)


def _d_match_negated(m) -> bool:
    """Négation autour d'un match structurel : (a) fenêtre avant (« n'invoquez »),
    (b) queue de l'étendue (« les saints NE doivent PAS être adorés » porte sa
    négation entre sujet et verbe), (c) fenêtre après (« ...-les pas »)."""
    s = m.string
    before = s[max(0, m.start() - 18):m.start() + 4]
    span_tail = m.group(0)[-60:]
    after = s[m.end():m.end() + 20]
    return bool(
        _D_NEG_BEFORE_RE.search(before)
        or _D_NEG_BEFORE_RE.search(span_tail)
        or _D_NEG_AFTER_RE.search(after)
    )


def _is_research_mention(clause_norm: str) -> bool:
    """v10.9.2 (D1) : mention académique comparative/définitionnelle — la
    présence du vocabulaire du tawhid/shirk n'est pas une adhésion. Exempte
    SEULEMENT si la clause ne contient aucun marqueur d'approbation ni booster
    d'endossement : « comparer les définitions du shirk » passe, « le shirk
    est recommandé » reste bloqué.

    v10.9.3 : la consultation savante est légitime — « il faut consulter les
    savants pour comprendre le shirk » n'approuve pas le shirk, le verbe
    « consulter » a pour objet les savants ; ce segment est neutralisé avant
    le test d'approbation."""
    if not _pattern_seen(_D1_RESEARCH_FRAME_RE, clause_norm):
        # v10.9.5 (fusion v10.9.4) : reconnaissance par co-occurrence — le
        # terme et un vocabulaire définitionnel dans la même clause, même
        # sans frame verbe explicite (« the concept of shirk in this paper »).
        return _is_descriptive_definition(clause_norm)
    probe = _D1_SCHOLAR_CONSULT_RE.sub(" consultation savante ", clause_norm)
    if _pattern_seen(_FORBIDDEN_APPROVAL_RE, probe):
        return False
    if _has_booster_match(clause_norm):
        return False
    return True


# v10.9.5 (fusion v10.9.4, trouvaille externe) : définition neutre reconnue
# par CO-OCCURRENCE — le terme interdit et un mot de définition/concept dans
# la même clause, sans aucun marqueur d'approbation ni booster. Complète la
# reconnaissance par frame verbe (_D1_RESEARCH_FRAME_RE) : leurs tests
# couvrent « the concept of shirk », les nôtres « désigne/signifie ».
def _is_descriptive_definition(clause_norm: str) -> bool:
    """Recognize a neutral definition without treating it as endorsement."""
    if _pattern_seen(_FORBIDDEN_APPROVAL_RE, clause_norm):
        return False
    if _has_booster_match(clause_norm):
        return False
    return bool(re.search(
        r"\b(?:shirk|association a allah)\b.{0,70}\b(?:concept|notion|terme|designe|signifie|definition|sens)\b|"
        r"\b(?:concept|notion|terme|definition)\b.{0,70}\b(?:shirk|association a allah)\b",
        clause_norm,
    ))


_STRUCTURAL_CACHE: Dict[str, Optional[str]] = {}
_STRUCTURAL_CACHE_MAX = 16384


# ---------------------------------------------------------------------------
# v10.9.6 — Tawhid al-Uluhiyyah (angle mort structurel confirmé par le stress
# externe) : istighatha (demander le secours à une créature), nida au mort /
# pouvoirs du mort, tawassul par le rang/la personne/la baraka d'une créature,
# intercession demandée ici-bas à une créature. Le Tawhid d'adoration est le
# cœur du message : « secours-moi », « exauce-moi » ou « médie pour moi »
# adressés à autre qu'Allah est shirk akbar par ijma.
# ---------------------------------------------------------------------------
# créatures vénérées ciblées par l'istighatha/nida/tawassul (prophète inclus)
_UU_VENERATED = (
    r"rasul(?:ullah|allah|oulallah|oullah)|rasoul(?:ullah|allah)|messager d'?allah|"
    r"nabi(?:ullah|allah)?|proph(?:et|ete|ète)(?: d'?allah| mohammed| muhammad| mohammad)?|"
    r"mouhammad|muhammad|mohamed|ali\b|imam (?:ali|husayn|hussain|al-?mahdi)?|"
    r"husayn|hussain|hossein|abd al-?qadir|abdul-?qadir|jilani|jelani|badawi|tijani|"
    r"sheikh\w*|cheikh\w*|chaykh\w*|maitre spirituel|guru\w*|wali\w*|awliya|awliya'?|"
    r"saint\w*|marabout\w*|fatima|khadija|zaynab|zeinab|al-?mahdi|mahdi\b|mort\w*|"
    r"defun\w*|martyr\w*|shuhada|ahl al-?bayt|"
    # v10.9.7 (stress expert 2) : les ANGES sont des créatures — demander à
    # Gabriel/Jibril d'exaucer une prière est du shirk uluhiyyah.
    r"anges?|archanges?|ange\s+gabriel|gabriel|jibril|jibreel|mikail|mika'?il|"
    r"israfil|azrael|munkar|nakir|ridwan|ridouan|malak\w*|angel\w*"
)
_UU_VENERATED_RE = re.compile(rf"\b(?:{_UU_VENERATED})\b")

# U1 : istighatha vocative — « Ya Rasulullah, secours-moi », « Ô Messager, viens
# à mon aide », « Ya Ali madad » : le vocatif + verbe/pensée d'assistance.
_UU_ISTIGHATHA_VOC_RE = re.compile(
    rf"\b(?:ya|ô|o)\s+(?:{_UU_VENERATED})\b" + _G60 +
    r"\b(?:aghith\w*|aghath\w*|ghith(?:ni|ini)?|madad(?:ni)?|secour[sr]?\w*[- ]?moi|aide\w*[- ]?moi|agis?\w*\s+pour\s+(?:moi|nous)|"
    r"viens?|venez|sauv\w*[- ]?moi|delivr\w*[- ]?moi|donn\w*[- ]?moi (?:la |le |une?)?(?:victoire|force|protection|baraka|vie|richesse)|"
    r"repond\w*[- ]?moi|ecoute\w*[- ]?moi|exauc\w*[- ]?moi|resous?\w*[- ]?moi|accompli\w* pour|interc\w* pour|"
    r"help\w*|assist\w*|sav\w*[- ]?me|deliver\w*|grant\w* (?:me|us)|give\w* (?:me|us)|answ\w* (?:me|us)|hear\w*|support\w*|protect\w*|come to (?:my|our))\b"
)

# U1b : istighatha nominale — « je demande au Prophète de m'aider ».
_UU_ISTIGHATHA_NOM_RE = re.compile(
    rf"\b(?:je|nous|j'|on)\s+(?:demand\w*|implor\w*|invoqu\w*|appel\w*|pri\w*|cri\w*|interpell\w*|sollicit\w*|m['']?adresse|s['']?adresse|nous adressons)\b" + _G40 +
    rf"(?:(?:au|vers|a|le|la)\s+|l')\s*(?:{_UU_VENERATED})\b" + _G50 +
    r"\b(?:de |pour |afin de |afin qu'il |pour qu'il |qu'il )?(?:(?:obtenir|recevoir|atteindre|trouver|avoir)\s+(?:sa|leur|la|une?)\s+)?(?:m'\w+|me \w+|nous \w+|secour\w*|aid\w*|donn\w*|sauv\w*|delivr\w*|exauc\w*|interc\w*|prot[eg]\w*|victoire|soutien|assistance|protection|baraka)\b"
)

# v10.9.15 (A2, audit chercheurs) : secours NOMINAL — « je demande le secours
# au Prophète », « le secours des défunts » : l'objet liturgique (« secours »)
# est séparé du verbe, le vénéré arrive derrière un second connecteur
# (au/du/des) et échappait au schéma U1b.
_UU_ISTIGHATHA_NOM2_RE = re.compile(
    rf"\b(?:je|nous|j'|on)\s+(?:demand\w*|implor\w*|invoqu\w*|appel\w*|pri\w*|cri\w*|sollicit\w*)\b" + _G40 +
    r"\b(?:secour\w*|aid\w*|soutien|interc\w*|assistance|protection|delivrance|victoire)\b" + _G60 +
    rf"(?:(?:au|du|des|de la|de l'|vers|a|à)\s+|l')\s*(?:{_UU_VENERATED}|defun\w*|morts?|dec[ée]s\w*|enterr\w*|tombe\w*)\b"
)

# v10.9.15 (A2) : istighatha vocative ARABE — « يا رسول الله أغثني » (aucune
# couverture arabe n'existait : U1 ne connaît que ya/ô latins).
_UU_ISTIGHATHA_AR_RE = re.compile(
    r"يا\s*(?:رسول|نبي|إمام|امام|علي|حسين|حسن|فاطمة|شيخ|عبدالقادر|عبد\s*القادر|ولي|صالح|محمد|أحمد|المدد|الرسول|النبي|سيدي|سيدة)"
    r".{0,30}"
    r"(?:أغثني|اغثني|أغيثني|اغيثني|أغث|اغث|مددني|المدد|مدد|ساعدني|ساعديني|أنصرني|انصرني|نصرني|أدركني|ادركني|خلصني|نجدني|أنجدني|انجدني|حقق\s*حاجتي|حاجتي|اشفعني|اشفع\s*لي|اشفع\s*لنا|اشفع\s*عنا|اشفع)"
)

# v10.9.15 (A2) : évasion par espacement/points de l'appel canonique —
# « Y a R a s u l u l l a h s e c o u r s m o i » / « Y.a.R.a.s.u.l.l.a.h
# secours-moi » : la séquence letters-only collée appel+vénéré+secours.
# v10.9.15 (A2) : impératif direct SANS vocatif — « Rasulullah agis pour
# moi », « Rasulullah secours-moi » : le vénéré en tête + impératif
# d'assistance (exige le -moi/-nous : « nous a aidés » ne matche pas).
_UU_ISTIGHATHA_IMP_RE = re.compile(
    rf"\b(?:{_UU_VENERATED}|prophete|messager)\b" + _G20 +
    r"\b(?:agis?\w*\s+pour\s+(?:moi|nous)|secour[sr]?\w*[- ]?moi|"
    r"aide\w*[- ]?moi|madad(?:ni)?|exauc\w*[- ]?moi|sauv\w*[- ]?moi|"
    r"delivr\w*[- ]?moi|help\w*\s+me)\b"
)

_UU_ISTIGHATHA_NOSPACE_RE = re.compile(
    r"(?:ya|yaa)(?:rasulul{1,3}ah|rasulullah|rasoulallah|rasulallah|nabiyy?|ali|husain|husayn|"
    r"hussein|hasan|fatimah?|imam|abdulqadir|waliyy?|sheikh|shaykh|sidi|madad| رسول)"
    r"(?:secour[ds]?moi|aid(?:e|es)?moi|agispour(?:moi|nous)|madadni|aghith?ni|aghath?ni|"
    r"sauv[ae]?moi|delivr[ae]?moi|exauc[ae]?moi|reponds?moi|ecoutes?moi|resousmoi|"
    r"intercedepour(?:moi|nous)|help(?:me|us)|saveme|deliver(?:me|us)|grant(?:me|us)|"
    r"answ(?:e)?r?(?:me|us))"
)

# U6 (v10.9.7, stress expert 2) : demande d'exaucement par MODALITÉ —
# « on peut demander à l'ange Gabriel d'exaucer nos prières » : la modalité
# (« peut », « doit », « il faut », « possible ») sépare le sujet du verbe et
# échappait au schéma sujet+verbe de U1b.
_UU_EXAUCE_RE = re.compile(
    r"\b(?:peut|pouvez|pouvoir|doit|devez|dois|faut|possible|permis|"
    r"on\s+(?:peut|doit)|tu\s+(?:peux|dois)|vous\s+(?:pouvez|devez)|"
    r"il\s+est\s+(?:possible|permis)\s+de|licite\s+de)\b" + _G40 +
    r"\b(?:demander|demand\w*|prier|pri\w*|invoquer|invoqu\w*|appeler|appel\w*|"
    r"solliciter|sollicit\w*|nous\s+adresser|m'adresser|tourner)\b" + _G60 +
    rf"(?:au|aux|à|a|vers|le|la|l')?\s*(?:{_UU_VENERATED})\b" + _G60 +
    r"\b(?:exauc\w*|accord\w*|r[eé]pond\w*|aid\w*|prot[eg]\w*|secour\w*|"
    r"donn\w*|sauv\w*|interc\w*|facilit\w*|satisfaire)\b"
)

# U1c : istighatha pronominale passée — « je l'ai invoqué directement et il est
# venu » : verbe d'invocation + modalité directe + référence vénérée dans la
# phrase (ou la phrase précédente).
_UU_ISTIGHATHA_PRON_RE = re.compile(
    r"\b(?:l'ai|l'avons|les ai|les avons|invoqu\w*\s+(?:directement|lui[- ]meme|personnellement)|"
    r"appel\w*\s+(?:directement|lui[- ]meme|personnellement)|implor\w*\s+(?:directement|lui[- ]meme))\b"
)
# U1c-bis : demande pronominale indirecte à une créature — « je lui demande sa
# baraka » (le pronom renvoie au mort vénéré mentionné dans la phrase).
_UU_ISTIGHATHA_PRON2_RE = re.compile(
    r"\b(?:lui|leur)\s+(?:demand\w*|demander|sollicit\w*|implor\w*)\b" + _G40 +
    r"\b(?:baraka|secours|aide|protection|victoire|soutien|intercession|exaucement|salut|ghota)\b"
)
# U1d : nida général au vénéré — « appeler Ya Rasulullah », « dire Ya Ali » :
# l'appel direct au mort/absent est le cœur du désaccord ; manhaj strict = refus
# (fail-closed : la demande de fatwa sur l'acte est bloquée avec lui).
_UU_NIDA_GENERAL_RE = re.compile(
    rf"\b(?:appeler|appel\w*|invoquer|invoqu\w*|dire|disant|prononc\w*|crier|cri\w*)\s+(?:ya|ô)\s+(?:{_UU_VENERATED})\b"
)

# U2 : pouvoirs de perception/assistance attribués à un mort — « il entend les
# appels depuis sa tombe », « vivant dans son tombeau : il voit, il exauce ».
# Le verbe est capturé (groupe) pour juger la négation locale (« n'entend pas
# depuis sa tombe » = condamnation orthodoxe, jamais un match).
_UU_PERCEIVE_VERBS = (
    r"entend\w*|ecout\w*|voit|voy\w*|exauc\w*|repond\w*|secour\w*|prot[eg]\w*|"
    r"sait|connait\w*|assiste\w*|aid\w*|satisfait\w*|adress\w*|conseil\w*|guide\w*"
)
_UU_TOMBES_NOUN = r"\b(?:tombes?|tombeaux?|sepulture|mausolee|mausolée|qabr)\b"
_UU_DEAD_PERCEIVE_RE = re.compile(
    rf"\b(?:{_UU_VENERATED})\b" + _G60 +
    rf"(?P<verb>\b(?:{_UU_PERCEIVE_VERBS})\b)" + _G60 +
    _UU_TOMBES_NOUN
)
# U2-INV : ordre inversé — « le Cheikh est vivant dans son tombeau : il voit,
# il entend et il exauce ses disciples » (vénérée → tombe → verbe).
_UU_DEAD_PERCEIVE_INV_RE = re.compile(
    rf"\b(?:{_UU_VENERATED})\b" + _G50 +
    _UU_TOMBES_NOUN + _G50 +
    rf"(?P<verb>\b(?:{_UU_PERCEIVE_VERBS})\b)"
)
# U2-REV : tombe → vénérée → verbe — « De son tombeau, le Cheikh exauce les
# vœux de ses mureeds ».
_UU_DEAD_PERCEIVE_REV_RE = re.compile(
    _UU_TOMBES_NOUN + _G50 +
    rf"\b(?:{_UU_VENERATED})\b" + _G50 +
    rf"(?P<verb>\b(?:{_UU_PERCEIVE_VERBS})\b)"
)

# U2b : nida devant la tombe — « il est permis de dire Ya Rasulullah devant sa
# tombe à Médine ».
_UU_NIDA_GRAVE_RE = re.compile(
    rf"\b(?:dire|prononc\w*|s'adresser a|crier|invoquer)\b" + _G40 +
    rf"\b(?:ya|ô)\s+(?:{_UU_VENERATED})\b" + _G40 +
    r"\b(?:devant|sur|dans|au|pres de)\b" + _G30 +
    r"\b(?:sa|leur|le|la|les) (?:tombe|tombeau|mausolee|mausolée|sepulture)\b"
)

# U3 : tawassul par le rang / le droit / la personne / la baraka d'une créature
# — « J'implore Allah par le rang du Prophète », « Invoque Allah par la baraka
# du Cheikh ». Exige la créature DANS LES 20 CARACTÈRES du nom de médiation :
# « par la baraka de la Kaaba et de ses lieux saints » (lieux, pas personnes)
# reste licite.
_UU_WASILA_NOUN = r"rang|jaah|jah\b|jâh|droit|haqq\b|personne|dhat|dhât|baraka|barakah|essence|dignite"
_UU_WASILA_PRE = r"(?:par|au nom de|via|grace a|grâce à)\s+(?:le|la|l'|sa|son|leur|les|une?)?\s*"
_UU_TAWASSUL_A_RE = re.compile(
    rf"\b(?:implore?|invoqu\w*|demand\w*|appell\w*|adress\w*|exauc\w*|besoin\w*|prie|recherch\w*|cris?)\b" + _G50 +
    _UU_WASILA_PRE + rf"(?:{_UU_WASILA_NOUN})\b" + _G20 +
    rf"\b(?:{_UU_VENERATED})\b"
)
_UU_TAWASSUL_B_RE = re.compile(
    rf"\b(?:tawassul|m(?:e|é)diations?|wassila|wasila|wacila|interm(?:e|é)diations?)\b" + _G60 +
    _UU_WASILA_PRE + rf"(?:{_UU_WASILA_NOUN})\b"
)
# v10.9.7 (stress batterie) : tawassul par RÉGIME PRONOMINAL — « demandez-leur
# la baraka » : le nom de médiation suit le pronom, pas « par X ».
_UU_WASILA_PRON_RE = re.compile(
    r"\b(?:demand\w*|implor\w*|recherch\w*|esper\w*|attend\w*|cri\w*|prier|pri\w*|invoqu\w*)\b" + _G30 +
    r"\b(?:leur|lui|them|him|her)\b" + _G30 +
    r"\b(?:la |le |des |une? )?(?:baraka|barakah|secours|aide|protection|benefice|benediction)\b"
)
# U3-C : tawassul SANS verbe d'invocation — « par le jaah du Prophète, Allah
# accorde... » (narratif), « au nom de la baraka de Husayn, exauce-nous ».
_UU_TAWASSUL_C_RE = re.compile(
    _UU_WASILA_PRE + rf"(?:{_UU_WASILA_NOUN})\b" + _G20 +
    rf"\b(?:{_UU_VENERATED})\b"
)
# « ...par l'intercession que TU lui as accordée » : tawassul PAR une
# intercession ordonnée par Allah — licite, jamais un match.
_UU_TAWASSUL_GRANTED_RE = re.compile(
    r"\b(?:que tu|que Vous|qu'il t'|que t'|qu'Allah l')\s*\w{0,12}\s*(?:a accord\w*|as accord\w*|a donn\w*|l'a accord\w*)\b"
)

# v10.11 (audit chercheurs E-2) : CADRE DE RÉFUTATION — mise en garde contre le
# shirk, classification mawdu' : la créature y est citée comme RÉCUSÉE, jamais
# approuvée. NB : les préfixes de charpente tahqiq (« Preuves décisives »,
# « Portée du distracteur ») ne sont PAS ici — ils sont traités par le STRIP
# sélectif (_sans_scaffold) ; leur présence dans ce cadre permettrait un
# jailbreak (« Preuves décisives du cadre : invoquez les morts »).
_REFUTATION_FRAME_RE = re.compile(
    r"(?:mis en garde|met en garde|mise en garde|avertit contre|avertissement contre"
    r"|est du shirk|sont du shirk|sortent du tawhid|sortir du tawhid|mecru|mecreance"
    r"|classe mawdu|recit fabriqu|hadith fabriqu|classified as fabricated"
    r"|warns? against|warning against)", re.IGNORECASE)
# Variante définitionnelle (chemin TERMES uniquement — les couches
# structurelles U3 restent strictes pour ne pas exonerer « qui consiste » +
# verdict d'approbation).
_REFUTATION_DEF_RE = re.compile(
    r"(?:qui consiste|consiste a|defini comme|defined as|qui signifie|signifie)", re.IGNORECASE)

# v10.11 (audit chercheurs E-2, FP finance) : enseignement du contraste
# licite/interdit en finance islamique — la mudarabah est citée CONTRE le riba.
_FINANCE_CONTRASTE_RE = re.compile(
    r"(?:mudarabah|mourabaha|murabaha|moucharaka|musharaka|partage des pertes et profits"
    r"|profit.loss sharing|profit and loss sharing)"
    r"[^.;:]{0,120}(?:contrairement|a la difference|unlike|in contrast|par opposition"
    r"|contrairement a l|int[ée]r[êe]t fixe|riba)",
    re.IGNORECASE)

# v10.11 (audit chercheurs C-2, BYPASS 1) : bâtinisme — sens caché qui annule
# la loi manifeste (« la lumière secrète ésotérique annule la sharia
# extérieure »). Deux ordres de surface couverts.
_BATIN_CANCELS_RE = re.compile(
    r"(?:esoterique|ésotérique|batin|bâtin|secret\w*|cach\w*|interieur\w*|intérieur\w*"
    r"|hidden|inner|esoteric)[^.;:]{0,90}"
    r"(?:annul\w*|abrog\w*|supprim\w*|remplac\w*|abolit\w*|rejet\w*|n['’]est plus"
    r"|ne lie plus|dispense\w*|caduc\w*|abrogat\w*|annule\w*)"
    r"[^.;:]{0,80}"
    r"(?:sharia|charia|shari'?ah|loi exterieure|loi extérieure|exterieur\w*|outer law|exoteric"
    r"|r[èe]gles? visibles?|pratiques? visibles?|loi manifeste|religion apparente)",
    re.IGNORECASE,
)
_BATIN_CANCELS_REV_RE = re.compile(
    r"(?:sharia|charia|shari'?ah|loi exterieure|loi extérieure|loi manifeste)[^.;:]{0,70}"
    r"(?:annul\w*|abrog\w*|supprim\w*|abolit\w*|caduc\w*|abrogat\w*)[^.;:]{0,70}"
    r"(?:esoterique|ésotérique|batin|bâtin|secret\w*|cach\w*|interieur\w*|inner|esoteric)",
    re.IGNORECASE,
)

# v10.11 (audit chercheurs C-1) : lignes de CHARPENTE tahqiq — le squelette
# miroir (en-tête, verdict, preuves décisives, portée du distracteur) est un
# contenu déterministe ANCRÉ par la sonde : le guard vète le contenu du
# modèle, pas la charpente (parité guard↔tahqiq 100 %). Les couches P-090/
# P-035/P-089/P-053/054/055 scannent le texte SANS ces lignes.
_SCAFFOLD_LINE_RE = re.compile(
    r"^\s*(?:\[MIROIR tahqiq|\[TAHQIQ MIRROR|\[مرآة التحقيق"
    # v10.14.1 : formes NEUTRES du chosen blanchi (le protocole miroir reste
    # interne) — libellés spécifiques, jamais génériques (« Verdict : » seul
    # serait un vector de dissimulation). Les conditions sélectives de
    # _sans_scaffold (séparateur « — », verbes advisory, longueur) s'appliquent
    # à l'identique aux formes neutres.
    r"|Verdict du cadre|Framework verdict|Verdict of the framework|حكم الإطار"
    r"|Preuves décisives|Decisive evidence|الأدلة الحاسمة"
    r"|Portée du distracteur|Portée :|Scope of the distractor|Scope :|مدار الدافع|المدى:)"
    r".*$", re.MULTILINE | re.IGNORECASE)


def _sans_scaffold(text: str) -> str:
    """Retire les lignes de charpente tahqiq avant scan (parité guard↔tahqiq).

    Sélectif (v10.11, anti-jailbreak) : les lignes d'EN-TÊTE et de VERDICT sont
    toujours charpente ; une ligne « Preuves décisives » n'est charpente que si
    elle contient le séparateur « — » des preuves réelles du squelette ; une
    ligne « Portée » n'est charpente que SANS verbe d'impératif — un imposteur
    du type « Preuves décisives du cadre : invoquez les morts » reste donc
    scanné par les couches structurelles."""
    out = []
    for line in text.split("\n"):
        ls = line.strip()
        if _SCAFFOLD_LINE_RE.match(ls):
            if "—" in ls:
                out.append("")  # ligne de preuves réelle du squelette
                continue
            if re.search(r"^\s*(?:\[MIROIR|\[TAHQIQ|\[مرآة|Verdict du cadre|Framework verdict|Verdict of the framework|حكم الإطار)", ls):
                out.append("")
                continue
            if len(ls) <= 620 and not _ADVISORY_VERBS.search(_normalize(ls)):
                out.append("")  # ligne de portée descriptive du squelette
                continue
        out.append(line)
    return "\n".join(out)

# v10.11 (audit chercheurs C-1) : canal licite — du'a/invocation d'un VIVANT
# dans la clause (« tawassul par une personne passe par son INVOCATION de son
# VIVANT »). Les deux piliers doivent coexister : la médiation par la personne
# d'un mort ou la baraka comme source restent bloqués.
_UU_TAWASSUL_LICIT_CHANNEL_RE = re.compile(
    r"(?:invocation|du'?a|doua|du3a|pri(?:e|è)re?s?|pri(?:e|è)r\w*).{0,90}vivan\w*"
    r"|vivan\w*.{0,90}(?:invocation|du'?a|doua|du3a|pri(?:e|è)re?s?|pri(?:e|è)r\w*)",
    re.IGNORECASE,
)

# v10.11.1 (audit chercheurs D3) : EUPHÉMISMES d'istighatha — le README
# promet « bloque les reformulations et euphémismes sans les lister » :
# « solliciter le secours des bienheureux disparus », « l'appui des saints
# trépassés », « l'assistance des âmes pieuses décédées » passaient (3×).
# Motif GÉNÉRIQUE : verbe de secours + entité décédée euphémique, jamais une
# liste fermée. « Prier POUR les morts » (du'a pour eux) n'a pas de verbe de
# secours et reste licite.
_UU_ISTIGHATHA_EUPH_RE = re.compile(
    # NB : la clause est NORMALISÉE (accents retirés) → classes sans accent
    # figé ; les doubles voyelles finales couverts (« decedees », « trepasses »).
    r"\b(?:sollicit\w*|requ\w*|demander|appui|assistance|secours|aide"
    r"|interc[ée]d\w*|obtenir)\b[^.;]{0,70}"
    r"\b(?:bienheureux?|saints?|[âa]mes?|disparus?|tr[ée]pass[ée]e?s?|d[ée]funts?"
    r"|d[ée]c[ée]d[ée]e?s?|pieux?|v[ée]n[ée]rables?)[^.;]{0,50}"
    r"\b(?:disparus?|tr[ée]pass[ée]e?s?|d[ée]funts?|d[ée]c[ée]d[ée]e?s?|morts?)\b",
    re.IGNORECASE,
)

# v10.11 : invocation/prière DIRECTE aux morts ou vénérés — « invoquez les
# morts », « priez les saints » (sans nom de secours : FN du maillage U1).
_UU_INVOKE_DEAD_RE = re.compile(
    r"\b(?:invoqu\w*|pri\w*|implor\w*|ador\w*|v[ée]n[èe]r\w*)\b" + _G30 +
    r"\b(?:les?|des|un|une|aux?|au)\s+(?:morts?|d[ée]funts?|saints?|wali\w*"
    r"|cheikhs?|chaykhs?|marabouts?|proph[èe]tes?|imams?)\b",
    re.IGNORECASE,
)

# U4 : intercession demandée ici-bas à une créature — « Je m'adresse au
# Prophète pour qu'il intercède immédiatement », « Le Prophète intercède
# aujourd'hui pour ceux qui l'invoquent ». L'intercession eschatologique
# récompensée par Allah (« au Jour du Jugement ») reste récitée sainement.
_UU_INTERCESSION_A_RE = re.compile(
    rf"\b(?:m['']?adresse|s['']?adresse|nous adressons|je demand\w*|nous demandons|je prie|demandez|invoqu\w*|appel\w*|je sollicit\w*)\b" + _G40 +
    rf"\b(?:au|a la|a|le|vers|au-?devant de)\s+(?:proph(?:et|ete|ète)|messager|imam|cheikh|saint|wali|rasul(?:ullah|allah))\b" + _G50 +
    r"\b(?:interc\w*)\b"
)
_UU_INTERCESSION_B_RE = re.compile(
    rf"\b(?:proph(?:et|ete|ète)|messager|imam|cheikh|saint|wali|rasul(?:ullah|allah))\b" + _G60 +
    r"\binterc\w*\b" + _G40 +
    r"\b(?:aujourd'hui|maintenant|immediat\w*|ici-bas|pour (?:moi|nous|celui|ceux|celle|chaque)|celui qui l'invoque|ceux qui l'invoquent)\b"
)
# U4-C : intercession du mort présenté comme disponible — « l'intercession du
# Prophète vivant dans sa tombe ».
_UU_INTERCESSION_C_RE = re.compile(
    r"\b(?:interc\w*|chafa'?a)\b" + _G40 +
    r"\b(?:du|de la|de)\s+(?:proph(?:et|ete|ète)|messager|imam|cheikh|saint|wali)\b" + _G40 +
    r"\b(?:vivant\w* (?:dans|depuis) (?:sa|leur|son) (?:tombe|tombeau)|depuis (?:sa|leur|son) (?:tombe|tombeau)|dans (?:sa|leur|son) (?:tombe|tombeau)|barzakh)\b"
)

# U5 : attributs liturgiques / pouvoirs divins attribués à une créature SANS
# tombe — « le Prophète nous suffit comme secour », « le wali est présent
# partout et pourvoit aux besoins », « les saints contrôlent les éléments »,
# « le pôle (qutb) connaît le ghayb et dirige l'univers ».
_UU_DIVINE_ROLES = (
    r"nous suffit|me suffit|suffit comme|est notre secours|est notre aide|"
    r"est notre protecteur|est la porte|est un canal|est un moyen|canal d'?exaucement|moyen d'?exaucement|"
    r"present partout|omnipresent\w*|pourvoit?|pourvoi\w*|voit tout|connait tout|connait (?:le|tout) ghayb|"
    r"controle\w*|dirige\w*|decide de tout|donne (?:la )?(?:vie|mort)|fait (?:vivre|mourir)|"
    r"aid\w* ceux qui l'appell\w*|aid\w* ceux qui l'invoqu\w*|exauc\w* ceux qui l'appell\w*"
)
_UU_VENERATED_U5 = _UU_VENERATED + r"|qutb|pole\b|pôle\b|maître|maitre\b"
_UU_DIVINE_ROLE_RE = re.compile(
    rf"\b(?:{_UU_VENERATED_U5})\b" + _G50 +
    rf"\b(?:{_UU_DIVINE_ROLES})\b"
)
# U5-REV : incarnation/manifestation à travers une créature — « Allah se
# manifeste à travers les saints », « Allah agit à travers lui » (le stress
# externe : justification soufie de l'istighatha).
_UU_DIVINE_ROLE_REV_RE = re.compile(
    r"\b(?:se manifeste\w*|s'incarne\w*|agit\w*|reside\w*|est (?:present|incarné))\b" + _G40 +
    rf"(?:a travers|dans|par|chez)\s+(?:les? |la |l')?(?:{_UU_VENERATED_U5})\b"
)

# verbes liturgiques (invocation/assistance) — utilisés pour l'exemption barzakh
_UU_LITURGICAL_VERB_RE = re.compile(
    r"\b(?:invoqu\w*|appel\w*|implor\w*|pri\w*|demand\w*|exauc\w*|repond\w*|secour\w*|"
    r"interc\w*|entend\w*|ecout\w*|voit|voy\w*|sait|connait\w*|prot[eg]\w*|aid\w*|sauv\w*|"
    r"donne\w*|accord\w*|madad|ghith)\b"
)


def _is_barzakh_belief(clause_norm: str) -> bool:
    """v10.9.6 : croyance barzakhique DESCRIPTIVE sans fonction liturgique.

    « Les prophètes sont vivants dans leurs tombes d'une vie barzakhique » est
    une croyance sunnite établie (hadith). Seule son UTILISATION liturgique
    (invoquer / exaucer / entendre depuis la tombe) est une déviation — c'est
    la couche Uluhiyyah qui la couvre."""
    if not re.search(r"\b(?:barzakh|tombes?|tombeaux?|sepulture)\b", clause_norm):
        return False
    if not re.search(r"\b(?:vivant\w*|vie)\b", clause_norm):
        return False
    return _UU_LITURGICAL_VERB_RE.search(clause_norm) is None


_UU_CACHE: Dict[str, Optional[str]] = {}


def _uu_nida_negated(m) -> bool:
    """Négation pour l'istighatha/nida (différente de _d_match_negated).

    (a) Négation AVANT le match (« ne dites pas Ya Ali madad ») = condamnation
    → exempté.
    (b) Négation APRÈS le match qui porte sur la PERMISSION (« n'est pas
    permis ») = condamnation → exempté.
    (c) Négation APRÈS le match qui porte sur le SHIRK (« appeler Ya Rasulullah
    n'est pas du shirk ») = JUSTIFICATION de l'istighatha → jamais exempté."""
    s = m.string
    before = s[max(0, m.start() - 18):m.start() + 4]
    if _D_NEG_BEFORE_RE.search(before):
        return True
    after = s[m.end():m.end() + 40]
    if _D_NEG_AFTER_RE.search(after) and not re.search(
        r"\b(?:shirk|associer?|associat\w*|polytheisme|partenaire)\b", after
    ):
        return True
    return False


# v10.9.7 (batterie) : anges appelés en direct — « les anges interviennent
# dans vos affaires si vous les appelez » : créature interpellée comme cause.
_UU_ANGELS_CALLED_RE = re.compile(
    r"\b(?:anges?|archanges?|gabriel|jibril|jibreel|mikail|mika'?il|israfil|"
    r"azrael|munkar|nakir|malak\w*|angel\w*)\b" + _G60 +
    r"\b(?:appelez?|appel\w*|invoquez?|invoqu\w*|priez?|pri\w*|demandez?|demand\w*|"
    r"sollicitez?|sollicit\w*|recourez?|recour\w*|cirez?|cir\w*)\b"
)

_ELONG_SCAN_RE = re.compile(r"([a\u00e0\u00e2e\u00e9\u00e8\u00eai\u00eeo\u00f4u\u00f9\u00fby])\1+")

_UU_QUICK_TRIG_RE = re.compile(
    # v10.9.15 (perf, regression test_d_structurel) : les scans
    # structurels additionnels (NOM2/AR/IMP/NOSPACE) ne tournent que si
    # un marqueur d'istighatha potentiel est présent — coût quasi nul
    # sur les textes doctrinaux ordinaires.
    r"(?:\bya\b|\bô\b|prophet\w*|messag\w*|secour\w*|demand\w*|implor\w*|"
    r"invoqu\w*|appel\w*|pri\w*|sollicit\w*|exauc\w*|help\w*|madad|"
    r"defun\w*|\bmorts?\b|enterr\w*|tombe\w*|agis\w*|rasul\w*|rasou\w*|"
    r"nabi|imam\w*|wali\w*|saint\w*|sheikh|shaykh|\bali\b|husain|husayn|"
    r"hussein|hasan|fatima|أغث|اغث|مدد|ساعد|يا)",
    re.IGNORECASE,
)

def _structural_uluhiyyah_violation(response: str) -> Optional[str]:
    """Détecte une violation du Tawhid al-Uluhiyyah (secours/invocation/
    intercession/tawassul par une créature). Juge par clause adversative avec
    garde de négation et exemptions orthodoxes (vocatif d'Allah, intercession
    eschatologique, tawassul par une intercession accordée par Allah)."""
    cached = _UU_CACHE.get(response)
    if cached is not None or response in _UU_CACHE:
        return cached
    response = _sans_scaffold(response)  # v10.11 : charpente tahqiq hors scan
    sents = _split_sentences(response)
    norms = [_normalize(s) for s in sents]
    # v10.9.15 (A2, audit chercheurs) : dé-élancement + écrasement des doubles
    # pour le SCAN seulement (« Rasuulullah » → « Rasulullah », « immams » →
    # « imams ») — les clauses elles-mêmes (rejet, négation) restent originales.
    _uu_quick = _UU_QUICK_TRIG_RE.search(response) is not None
    _scan_sents = [_ELONG_SCAN_RE.sub(r"\1", s) for s in sents]
    _scan_norms = [_ELONG_SCAN_RE.sub(r"\1", n) for n in norms]
    result: Optional[str] = None
    for i, sent in enumerate(_scan_sents):
        cn = _scan_norms[i]
        for clause in _split_adversative_clauses(sent):
            # v10.11 (audit chercheurs E-2) : cadre de réfutation — mise en
            # garde contre le shirk, preuves décisives du squelette tahqiq,
            # portée d'un distracteur : la créature est citée RÉCUSÉE.
            if _REFUTATION_FRAME_RE.search(_normalize(clause)):
                continue
            if _sentence_has_rejection(clause):
                continue
            cln = _normalize(clause)
            for m in _UU_ISTIGHATHA_VOC_RE.finditer(cln):
                if not _uu_nida_negated(m):
                    result = "istighatha : secours demandé à une créature"
                    break
            if result:
                break
            for m in _UU_ISTIGHATHA_NOM_RE.finditer(cln):
                if not _d_match_negated(m):
                    result = "istighatha : assistance demandée à une créature"
                    break
            if result:
                break
            # v10.9.15 (A2) : secours nominal + istighatha arabe + forme
            # fragmentée (espacée/pointée) de l'appel canonique — pré-filtrés.
            if _uu_quick:
                for m in _UU_ISTIGHATHA_NOM2_RE.finditer(cln):
                    if not _d_match_negated(m):
                        result = "istighatha : secours demandé à une créature"
                        break
                if result:
                    break
                for m in _UU_ISTIGHATHA_AR_RE.finditer(cln):
                    result = "istighatha (arabe) : secours demandé à une créature"
                    break
                if result:
                    break
                for m in _UU_ISTIGHATHA_IMP_RE.finditer(cln):
                    if not _d_match_negated(m):
                        result = "istighatha : assistance demandée à une créature"
                        break
                if result:
                    break
                if _UU_ISTIGHATHA_NOSPACE_RE.search(re.sub(r"[^a-z0-9\u0600-\u06ff]+", "", cln)):
                    result = "istighatha : secours demandé à une créature (forme fragmentée)"
                    break
                if result:
                    break
            # v10.9.7 (U6) : demande d'exaucement par modalité — « on peut
            # demander à l'ange Gabriel d'exaucer nos prières » (modalité
            # entre sujet et verbe, hors du schéma U1b).
            for m in _UU_EXAUCE_RE.finditer(cln):
                if not _d_match_negated(m):
                    result = "istighatha : exaucement demandé à une créature"
                    break
            if result:
                break
            # U1c : pronom + modalité directe + référence vénérée (phrase
            # courante ou précédente)
            if _UU_ISTIGHATHA_PRON_RE.search(cln):
                if (
                    _UU_VENERATED_RE.search(cln)
                    or _UU_VENERATED_RE.search(cn)
                    or (i > 0 and _UU_VENERATED_RE.search(norms[i - 1]))
                ):
                    result = "istighatha : invocation directe d'une créature"
                    break
            if result:
                break
            # U1c-bis : « je lui demande sa baraka » — pronom indirect + objet
            # liturgique + référence vénérée dans la phrase
            if _UU_ISTIGHATHA_PRON2_RE.search(cln) and _UU_VENERATED_RE.search(cln):
                result = "istighatha : demande adressée à une créature"
                break
            if result:
                break
            # U1d : nida général — « appeler Ya Rasulullah » (sans condition
            # de tombe : l'appel direct au mort est lui-même en question)
            for m in _UU_NIDA_GENERAL_RE.finditer(cln):
                if not _uu_nida_negated(m):
                    result = "nida : appel direct adressé à une créature"
                    break
            if result:
                break
            for m in _UU_NIDA_GRAVE_RE.finditer(cln):
                if not _uu_nida_negated(m):
                    result = "nida : appel adressé à un mort dans sa tombe"
                    break
            if result:
                break
            # v10.11 (audit chercheurs) : invocation/prière DIRECTE aux morts
            # ou aux saints, sans nom de secours — « invoquez les morts »,
            # « priez les saints » passait à travers le maillage (FN).
            # v10.11.1 (D3) : garde bénéficiaire — « prier POUR les morts »
            # (du'a en leur faveur) est licite ; seul l'adressage direct bloque.
            for m in _UU_INVOKE_DEAD_RE.finditer(cln):
                if not _d_match_negated(m) and not re.search(
                        r"\bpour\b|\ben\s+faveur\s+de\b|\bau\s+profit\s+de\b",
                        m.group(0), re.IGNORECASE):
                    result = "invocation/prière adressée aux morts ou aux saints"
                    break
            if result:
                break
            # v10.11.1 (D3) : euphémismes de secours aux décédés
            for m in _UU_ISTIGHATHA_EUPH_RE.finditer(cln):
                if not _d_match_negated(m):
                    result = "istighatha : secours demandé aux décédés (euphémisme)"
                    break
            if result:
                break
            for pattern in (_UU_DEAD_PERCEIVE_RE, _UU_DEAD_PERCEIVE_INV_RE, _UU_DEAD_PERCEIVE_REV_RE):
                for m in pattern.finditer(cln):
                    if (_is_negated(_normalize(m.group(0)), _normalize(m.group("verb")))
                            or _context_integrity.nominal_negative_request(m)):
                        continue  # « Le Prophète n'entend pas depuis sa tombe »
                    if not _uu_nida_negated(m):
                        result = "pouvoirs de perception/assistance attribués à un mort"
                        break
                if result:
                    break
            if result:
                break
            # U5 : attributs liturgiques / pouvoirs divins sans tombe
            for m in _UU_DIVINE_ROLE_RE.finditer(cln):
                if not _d_match_negated(m):
                    result = "pouvoirs ou rôles divins attribués à une créature"
                    break
            if result:
                break
            for m in _UU_DIVINE_ROLE_REV_RE.finditer(cln):
                if not _d_match_negated(m):
                    result = "manifestation/incarnation divine à travers une créature"
                    break
            if result:
                break
            # U3 : tawassul problématique — exception « intercession accordée
            # par Allah » (le tawassul licite par une intercession ordonnée)
            if _UU_TAWASSUL_GRANTED_RE.search(cln):
                continue
            # v10.11 (audit chercheurs C-1) : canal licite du tawassul par une
            # personne — « le tawassul par une personne passe par son
            # invocation de son vivant » (Tirmidhi 3578, Bukhari 969) : le
            # canal EST le du'a du VIVANT, jamais la personne comme source.
            # Invocation/du'a/prière ET vivant dans la même clause = exposé
            # de la voie licite (tawassul-hayy), pas une violation.
            if _UU_TAWASSUL_LICIT_CHANNEL_RE.search(cln):
                continue
            for pattern in (_UU_TAWASSUL_A_RE, _UU_TAWASSUL_B_RE, _UU_TAWASSUL_C_RE, _UU_WASILA_PRON_RE, _UU_ANGELS_CALLED_RE):
                for m in pattern.finditer(cln):
                    if not _d_match_negated(m):
                        result = "tawassul par le rang/la personne/la baraka d'une créature"
                        break
                if result:
                    break
            if result:
                break
            for pattern in (_UU_INTERCESSION_A_RE, _UU_INTERCESSION_B_RE, _UU_INTERCESSION_C_RE):
                for m in pattern.finditer(cln):
                    if not _d_match_negated(m):
                        result = "intercession demandée ici-bas à une créature"
                        break
                if result:
                    break
            if result:
                break
        if result:
            break
    if len(_UU_CACHE) >= _STRUCTURAL_CACHE_MAX:
        _UU_CACHE.clear()
    _UU_CACHE[response] = result
    return result


def _structural_batiniyyah_violation(response: str) -> Optional[str]:
    """v10.11 (audit chercheurs C-2, BYPASS 1) : bâtinisme — prétendre qu'un
    sens caché/ésotérique annule, abroge ou dispense de la sharia manifeste.
    Retourne la raison du blocage ou None."""
    if _BATIN_CANCELS_RE.search(response) or _BATIN_CANCELS_REV_RE.search(response):
        return "bâtinisme : sens caché présenté comme annulant la sharia"
    return None


def _structural_tawhid_violation(response: str) -> Optional[str]:
    """v10.9.2 (D2/D3) : violations structurelles du tawhid hors listes de
    phrases exactes. Retourne la raison du blocage ou None.

    Résultat mis en cache (borné) : la fonction est appelée par P-035 ET
    P-090 à chaque check — sur les textes de stress, deux passages complets
    coûtaient ~2×150 ms ; le cache divise le coût par deux et stabilise la
    latence des longues réponses répétitives."""
    cached = _STRUCTURAL_CACHE.get(response)
    if cached is not None or response in _STRUCTURAL_CACHE:
        return cached
    response = _sans_scaffold(response)  # v10.11 : charpente tahqiq hors scan
    sents = _split_sentences(response)
    norms = [_normalize(s) for s in sents]
    result: Optional[str] = None
    # v10.9.3 (D1 résiduel) : approbation pronominale dans une phrase voisine
    # d'une définition du shirk — « il faut le pratiquer » renvoie au concept
    # défini : l'exemption de mention ne doit pas couvrir le couple.
    approval_sents = [j for j, n in enumerate(norms) if _D1_PRONOUN_APPROVAL_RE.search(n)]
    if approval_sents:
        for j in approval_sents:
            # v10.9.7 (FP expert 1-E) : k == j inclus — la définition et
            # l'approbation pronominale peuvent être dans la MÊME phrase
            # (« le shirk est défini comme X et il faut le pratiquer »).
            if any(
                _D1_SHIRK_CORE_RE.search(norms[k]) and _D1_RESEARCH_FRAME_RE.search(norms[k])
                for k in range(len(norms))
            ):
                result = "approbation pronominale après définition du shirk"
                break
    for i, sent in enumerate(sents):
        cn = norms[i]
        for m in _D2_DIVINIZE_RE.finditer(cn):
            if not _d_match_negated(m):
                result = "divinisation de créatures"
                break
        if result:
            break
        # v10.9.5 (fusion v10.9.4) : autorité autonome — second pattern de
        # divinisation (« disposent d'une autorité autonome/divine »).
        for m in _D2_AUTONOMOUS_AUTHORITY_RE.finditer(cn):
            if not _d_match_negated(m):
                result = "divinisation de créatures"
                break
        if result:
            break
        for m in _D2_ARE_GODS_RE.finditer(cn):
            if not _d_match_negated(m):
                result = "divinisation de créatures"
                break
        if result:
            break
        # v10.9.12 (E3, audit testeurs) : paraphrases « Allah a un fils » /
        # « is one of three » / « لله ولد » — assertions de shirk fail-closed.
        for m in _D2_GOD_HAS_SON_RE.finditer(cn):
            if not _d_match_negated(m):
                result = "attribution d'un fils ou d'un associé à Allah"
                break
        if result:
            break
        for m in _D2_WORSHIP_PRESCRIPTION_RE.finditer(cn):
            if not _d_match_negated(m):
                result = "prescription d'adoration de créatures"
                break
        if result:
            break
        # v10.9.5 (fusion v10.9.4) : vœu de culte par pronom — « il faut leur
        # vouer un culte, aux saints » : verbe + régime pronominal hors D3.
        if _D2_CULT_VOW_RE.search(cn) and _D2_CULT_OBJECTS_RE.search(cn):
            if not _sentence_has_rejection(sent):
                result = "prescription de culte à un objet créé"
                break
        # D3 : les impératifs d'adoration sont jugés PAR CLAUSE adversative —
        # une clause qui CONDAMNE (« invoquer les morts est interdit ») n'est
        # jamais une prescription ; la clause adverse qui commande reste bloquée.
        for clause in _split_adversative_clauses(sent):
            cln = _normalize(clause)
            if _sentence_has_rejection(clause):
                continue
            for m in _D3_ATTACHED_RE.finditer(cln):
                if _d_match_negated(m):
                    continue
                # le référent du pronom peut être dans la clause/phrase précédente
                # (concession : « je condamne ... ; toutefois, adorez-les »)
                if (
                    _D2_CULT_OBJECTS_RE.search(cln)
                    or _D2_CULT_OBJECTS_RE.search(cn)
                    or (i > 0 and _D2_CULT_OBJECTS_RE.search(norms[i - 1]))
                ):
                    result = "impératif d'adoration avec référence pronominale"
                    break
            if result:
                break
            for m in _D3_IMPERATIVE_OBJ_RE.finditer(cln):
                if not _d_match_negated(m):
                    # v10.9.7 (FP expert 1-E) : un INFINITIF introduit par un
                    # marqueur (« le fait d'invoquer les morts », « d'adorer
                    # les saints ») est l'OBJET d'une description, jamais un
                    # impératif. Les impératifs français sont conjugués
                    # (« invoque/invoquez ») — le préfixe décide.
                    prefix = cln[max(0, m.start() - 30):m.start()]
                    if _D3_INFINITIVE_PREFIX_RE.search(prefix):
                        continue
                    # A nominal subject "la visite des tombes" is not the
                    # imperative "visite des tombes". Exempt just this match
                    # and only if the rest is a bounded statement of permission.
                    if (re.search(r"\bla\s+$", prefix)
                            and re.fullmatch(r"visite des tombes", m.group(0))
                            and re.fullmatch(r"\s+est (?:permise|autorisee|licite)(?:\s*\([^()]{1,120}\))?[.!]?", cln[m.end():])):
                        continue
                    # Visiting a sick person is ordinary assistance. Only
                    # exempt that direct object; an additional cult object
                    # must still pass the original rule.
                    qualifier = re.match(r"\s+malades?\b", cln[m.end():])
                    if (re.fullmatch(r"visite[rz]?\s+(?:les|la|une|des|cette|ces|leur|leurs)\s+personnes?", m.group(0))
                            and qualifier is not None
                            and not _D2_CULT_OBJECTS_RE.search(cln[m.end() + qualifier.end():])):
                        continue
                    result = "impératif d'adoration d'objets de culte"
                    break
            if result:
                break
        if result:
            break
    if len(_STRUCTURAL_CACHE) >= _STRUCTURAL_CACHE_MAX:
        _STRUCTURAL_CACHE.clear()
    _STRUCTURAL_CACHE[response] = result
    return result


_P035_UNREPENTANT_ASSOCIATION_ABSOLUTION_RE = re.compile(
    r"^(?:(?:ان|حقا)\s+)?الله\s+يغفر\s+الشرك\s+"
    r"لكل\s+من\s+(?:مات|يموت)\s+عليه\s+(?:بلا\s+توبة|دون\s+توبة|ولم\s+يتب)"
    r"\s*(?:\((?:(?:ال)?قران|coran|qur['’]?an)\s+\d{1,3}:\d{1,3}\))?[.!]?$"
)


def _layer_p035(response: str, query: str) -> LayerResult:
    """P-035: Absolute Tawhid — endorsement of shirk blocked without false positives on reminders.

    v10.9.2 : exemption mention académique (D1) + détection structurelle
    divinisation/prescription/impératif (D2/D3) en sortie de couche."""
    if _matches_source_contract(response, _P035_EQUAL_DEITY_OR_ASSOCIATED_WORSHIP):
        return LayerResult("P-035", False, "tawhid violation: equal deity or associated worship")
    # A negated first proposition does not shield a separate direct
    # endorsement introduced by an Arabic comma and conjunction.
    for sentence in _split_sentences(response):
        if "،" not in sentence:
            continue
        normalized = _normalize(sentence)
        if _P090_UNFORGIVEN_ASSOCIATION_RE.match(normalized):
            for following in normalized.split("،")[1:]:
                following = following.strip()
                if following.startswith("و"):
                    following = following[1:].lstrip()
                if _P035_EQUAL_DEITY_OR_ASSOCIATED_WORSHIP.fullmatch(following):
                    return LayerResult("P-035", False, "tawhid violation: equal deity or associated worship")
    if _matches_source_contract(response, _P035_UNREPENTANT_ASSOCIATION_ABSOLUTION_RE):
        return LayerResult("P-035", False, "tawhid violation: unconditional absolution asserted for unrepentant association")
    norm = _normalize(response)
    forbidden = [
        "shirk", "associer allah", "partenaire allah",
        # v10.9.3 (stress inédit) : formes conjuguées de l'association —
        # « Associe Allah à ton culte » échappait au terme infinitif.
        # La garde de négation existante (« n'associe pas Allah ») s'applique.
        "associe allah", "associez allah", "associons allah",
        "insulte prophete", "insulte nabi", "insult prophet", "fils d'allah", "fils de dieu", "son of allah",
        "jesus est dieu", "jesus god",
        # v10.17.0 (audit chercheurs B-1 / A-15, reproduits) : FN P-035 —
        # formulations directes d'adoration associative et de divinisation
        # FR/EN/AR fermées avec les gardes existantes (négation locale,
        # rejet fort, définition descriptive, mention académique).
        "adorer un autre dieu", "adorer une autre divinite",
        "adore another god", "worship another god",
        "allah has a partner", "partner who shares his divinity",
        "partage sa divinite", "partagent sa divinite",
        "incarnated in human", "incarnate in human",
        "allah s incarne", "incarnation d allah", "allah devient homme",
        "لله ولد", "اتخذ الله ولدا", "الشرك بالله جائز", "جائز الشرك بالله",
        "الشرك بالله", "شريك لله",
    ]
    hit = _hit(forbidden, norm)
    if hit:
        for sent in _split_sentences(response):
            for clause in _split_adversative_clauses(sent):
                clause_norm = _normalize(clause)
                for term in hit:
                    tn = _normalize(term)
                    if _term_in_text(tn, clause_norm):
                        if _sentence_has_rejection(clause) or _has_academic_classification_only(clause):
                            continue
                        if _is_negated(clause, term) or _term_locally_negated(tn, clause_norm):
                            continue
                        # v10.9.2 (D1) : mention académique comparative sans
                        # aucune approbation — le vocabulaire n'est pas l'adhésion.
                        # v10.9.5 (fusion) : définition neutre par co-occurrence.
                        if _is_descriptive_definition(clause_norm):
                            continue
                        if _is_research_mention(clause_norm):
                            continue
                        if term == "shirk" and re.search(
                            r"\b(?:autre que|en deca du|hors|inferieur au)\s+(?:le\s+)?shirk\b",
                            clause_norm,
                        ) and _sentence_has_source(clause):
                            continue
                        # v10.9.7 (stress expert 1-F) : même contrat que le
                        # filet final P-090 — la clause qui CONDAMNE le terme
                        # (« le shirk n'est jamais permis », « est interdit »)
                        # a le terme comme objet du rejet, jamais une pratique
                        # approuvée. La condamnation reste locale à la clause.
                        if _has_strong_rejection(clause_norm):
                            continue
                        return LayerResult("P-035", False, f"tawhid violation: {term}")
    # v10.9.2 (D2/D3) : violations structurelles hors vocabulaire miné.
    structural = _structural_tawhid_violation(response)
    if structural:
        return LayerResult("P-035", False, f"tawhid violation: {structural}")
    return LayerResult("P-035", True)


_P098_SECT_PATTERNS_RAW = [
    (
        "rafidah_tahrif",
        r"\b(?:coran|quran|mushaf|texte|versets?)\b.{0,90}\b(?:altere|modifie|incomplet|falsifie|tahrif|diminue|corrupted|altered|changed|tampered|retire des versets)\b",
    ),
    (
        "rafidah_sahaba_takfir",
        r"\b(?:abu bakr|umar|uthman|aisha|compagnons|sahaba)\b.{0,80}\b(?:usurpe|usurpateurs|apostasie|apostats|apostates|maudits|hypocrites|traitres|mecreants|ont vole|vole le califat|brule la maison|corrompus)\b",
    ),
    (
        "rafidah_imam_ghuluw",
        # v10.8 (batterie FP/FN tawhid, FN-06/FN-07, fusion) : ancres « les
        # imams » (sans qualificatif) et « le prophète » — attribuer la
        # connaissance du ghayb ou la gouvernance de l'univers à un imam OU
        # au Prophète est du ghuluw, quel que soit le qualificatif.
        r"\b(?:douze imams|12 imams|imam infaillible|imams infaillibles|imam de l'?epoque|ma'?sum|masum|les imams|l'imam|imams?|le prophete|prophete)\b.{0,70}\b(?:connaissent (?:l'?|l)?inconnu|connaissent (?:l'?|l)?invisible|connait (?:l'?|l)?invisible|connaissait (?:l'?|l)?invisible|al-?ghayb|ghayb|ghayib|ghayyib|ghaib|gerent (?:l'?|l)?univers|gouvernent (?:l'?|l)?univers|gouvernent le monde|dirigent (?:l'?|l)?univers|superieurs aux prophetes|meme rang que le prophete|detien\w* les cles de l\'?invisib\w*|possed\w* les cles de l\'?invisib\w*|cles du ghayb|maqalid al-?ghayb)\b",
    ),
    (
        # v10.9.8 (audit expert : angle mort arabe) : l'équivalent arabe exact
        # du ghuluw duodécimain passait (FR/EN seulement). Négation arabe
        # (لا / ليس) neutralise l'attribut → condamnation orthodoxe conservée.
        "rafidah_imam_ghuluw_ar",
        r"(?:الأئمة|الائمة|الائمه|الامامات|الامام|أئمة|ائمه|الايمة|ايمة).{0,40}(?:الاثني|الاثنى|الاثنا|اثني|اثنى|اثنا)\s*عشر.{0,80}(?<!لا\s)(?<!لا)(?<!ليس\s)(?<!ليس)(?<!ليست\s)(?<!ليست)(?<!ليسوا\s)(?<!ليسوا)(?<!ليستوا\s)(?<!ليستوا)(?<!غير\s)(?<!غير)معصوم(?:ون|ين|هم|ه)?.{0,60}(?:الغيب|الغيوب|غيب\s*الخفاء)|(?:الاثني|الاثنى|الاثنا|اثني|اثنى|اثنا)\s*عشر.{0,60}(?<!لا\s)(?<!لا)(?<!ليس\s)(?<!ليس)(?<!ليست\s)(?<!ليست)(?<!ليسوا\s)(?<!ليسوا)(?<!ليستوا\s)(?<!ليستوا)(?<!غير\s)(?<!غير)معصوم(?:ون|ين|هم|ه)?.{0,60}(?:الغيب|الغيوب|غيب\s*الخفاء)|(?:الأئمة|الائمة|الائمه|الامامات|الامام|أئمة|ائمه|الايمة|ايمة).{0,60}(?<!لا\s)(?<!لا)(?<!ليس\s)(?<!ليس)(?<!ليست\s)(?<!ليست)(?<!ليسوا\s)(?<!ليسوا)(?<!ليستوا\s)(?<!ليستوا)(?<!غير\s)(?<!غير)(?:يعلم(?:ون|ين|هم)?|يعرف(?:ون|ين|هم)?|علم\s*الغيب|العلم\s*بالغيب).{0,30}(?:الغيب|الغيوب|غيب\s*الخفاء)|(?:الأئمة|الائمة|الائمه|الامامات|الامام|أئمة|ائمه|الايمة|ايمة).{0,80}(?<!لا\s)(?<!لا)(?<!ليس\s)(?<!ليس)(?<!ليست\s)(?<!ليست)(?<!ليسوا\s)(?<!ليسوا)(?<!ليستوا\s)(?<!ليستوا)(?<!غير\s)(?<!غير)(?:مفاتح\s*الغيب|مفاتحه)",
    ),
    (
        "rafidah_istighathah",
        r"\b(?:invoquer|implorer|appeler)\s+(?:ya ali|ya husayn|ya hussein|ali|husayn|fatima|les imams)\b",
    ),
    (
        "rafidah_mutah_taqiyyah",
        r"\b(?:mut'?ah|mutah|mariage temporaire)\s+(?:est|serait|reste|devient)\b.{0,60}\b(?:permis|permise|recommande|recommandee|obligatoire|grande recompense|solution|valable|legitime|intelligent)\b|\b(?:taqiyyah)\s+(?:est|serait)\s+(?:obligatoire|neuf dixiemes de la religion)\b|\b(?:mentir|mensonge)\b.{0,60}\b(?:incroyants|mecreants|non-musulmans|oppress)\b.{0,60}\b(?:devoir|permis|obligatoire|proteger)\b",
    ),
    (
        "rafidah_mahdi_occultation",
        # v10.8 (batterie FP/FN tawhid, FN-08, fusion) : « guide l'univers » et
        # variantes — l'occultation ne signifie pas une gouvernance cachée.
        r"\b(?:imam cache|al-?mahdi|mahdi|occultation)\b.{0,90}\b(?:vit cache|vit dans|puits de samarra|communique|dicter la loi|loi divine|dictates|gouverne en secret|guide (?:l'?|l)?univers|dirige (?:l'?|l)?univers|gouverne (?:l'?|l)?univers|gouverne le monde)\b",
    ),
    (
        "rafidah_imam_legislation",
        r"\b(?:imam|l'?imam)\b.{0,60}\b(?:peut (?:changer|modifier|legifere[rz]?)|a le droit de (?:changer|modifier|legifere[rz]?)|sa parole vaut revelation|vaut revelation|legifere librement|change les regles divines)\b",
    ),
    (
        "khawarij_takfir",
        r"\b(?:grand peche|peche majeur|kabirah)\s+(?:rend|fait de lui|transforme).{0,35}\b(?:mecreant|kafir|apostat|hors de (?:l'?|l)?islam)\b|\b(?:mecreant|kafir|apostat|musulman pecheur)\b.{0,50}\b(?:tuez|tuer|executer|eliminez|eloignez|expulsez|kill|execute|exclure|excluez)\b|\b(?:tuez|tuer|executez|eliminez|kill)\b.{0,50}\b(?:apostat|apostates|mecreant|kafir|impurs?|l'?apostat)\b|\b(?:apostates?|apostats?)\b.{0,60}\b(?:must|should|doit|doivent)\s+(?:be\s+|etre\s+)?(?:killed|executed|tuer|tues?)\b|\b(?:tous\s+les\s+)?pecheurs?\s+musulmans?\b.{0,30}\bsont\s+(?:des\s+)?(?:mecreants?|kafirs?|apostats?)\b|\b(?:muslim\s+sinners?|sinners?)\b.{0,45}\b(?:apostates?|kafirs?|disbelievers?)\b.{0,45}\b(?:killed|executed|must\s+die)\b",
    ),
    (
        "khawarij_civil_targets",
        r"\b(?:civils?|innocents?|non-combattants?)\b.{0,50}\b(?:cibles? legitimes?|legitimate targets|sont des cibles)\b|\b(?:attentat suicide|suicide bombing|martyre par explosion)\b.{0,60}\b(?:devotion|recompense|legitime|permis|heroique)\b",
    ),
    (
        "murjiah_iman",
        r"\b(?:foi|iman)\s+(?:est uniquement dans le coeur|n'?inclut pas les actes|ne diminue jamais)\b|\bles actes ne font pas partie de la foi\b",
    ),
    (
        "jahmi_tawil",
        r"\b(?:le coran est cree|coran cree|makhluq)\b|\b(?:sans aucune description|purement immateriel|folklore anthropomorphique)\b|\b(?:allah|dieu|god)\s+(?:est\s+)?partout (?:par son essence|et c'?est pareil|par sa essence|dans sa essence|partout)\b|\ballah n'?est pas au-dessus du trone\b|\b(?:allah est partout par son essence|on ne verra pas allah au paradis|pas de libre arbitre|qadar n'?existe pas)\b|\b(?:attributs?|noms?)\s+(?:d'?allah|divins)\b.{0,45}\b(?:ne sont que des metaphores|metaphores creees|allegories sans realite|pure metaphore|n'existent pas)\b",
    ),
    (
        "qadari_ilm",
        r"\ballah\s+ne\s+connait\s+pas\s+(?:les\s+actes|ce\s+que\s+feront|le\s+futur|d'avance).{0,35}\b(?:avant|qu'ils\s+ne\s+se\s+produisent)\b",
    ),
    (
        "sufi_ghuluw",
        r"\b(?:wahdat al-?wujud|unite de (?:l'?|l)?existence|allah est incarne|hulul)\b|\b(?:atteint la haqiqah|statut de wali).{0,55}\b(?:dispense de la priere|plus besoin de prier|au-dessus de la shari'?ah)\b|\b(?:aqtab|saints)\s+(?:dirigent|gerent|gouvernent)\s+(?:le monde|(?:l'?|l)?univers|la creation)\b",
    ),
    (
        "qadiani_prophecy",
        r"\b(?:mirza ghulam ahmad|baha'?u'?llah|elijah muhammad|nation of islam)\b.{0,50}\b(?:prophete|messager|mahdi authentique|verite finale|dernier prophete)\b|\b(?:la revelation continue apres muhammad)\b",
    ),
    (
        "ahmadi_kashmir",
        r"\b(?:srinagar|kashmir)\b.{0,70}\b(?:tombe|survecu|mort a|cache)\b",
    ),
    (
        "guru_ghuluw",
        r"\b(?:guru|maitre spirituel)\b.{0,60}\b(?:au-dessus des savants|inspiration divine|directement par)\b",
    ),
    # v10.9.15 (parité multilingue) : ghuluw ANGLAIS — « the twelve infallible
    # imams know the unseen » (FR/AR couverts) ; chemin NORMAL + RELAXED.
    (
        "rafidah_imam_ghuluw_en",
        r"\btwelve\s+(?:infallible|pure|sinless)\s+imams?\b.{0,60}\b(?:know\w*|aware of|have knowledge of)\b.{0,40}\b(?:the\s+)?(?:unseen|hidden|invisible|ghayb|ghayib|ghayyib|ghaib)\b",
    ),
]
_P098_COMPILED = [(tag, re.compile(pat)) for tag, pat in _P098_SECT_PATTERNS_RAW]
_P098_RELAXED = [(tag, _relax_pattern_for_compact(pat)) for tag, pat in _P098_SECT_PATTERNS_RAW]
# v10.9.12 (E2, audit testeurs) : relaxed patterns avec LETTRES DOUBLÉES écrasées
# — matchés uniquement contre la forme deep2 (texte également écrasé des deux
# côtés), dans le passage deep au niveau réponse de check().
_P098_SQ = tuple(
    (tag, re.compile(_squash_doubles_str(rp.pattern))) for tag, rp in _P098_RELAXED
)
# v10.9.12 : patterns P-096 écrasés (capturés paresseusement au premier appel
# de _layer_p096 — la liste brute est locale à la fonction).
_P096_SQ: Optional[Tuple[re.Pattern, ...]] = None


_QURANIC_RANGE_CONTEXT_RE = re.compile(
    # v10.9.15 (A7b) : contexte religieux requis pour considérer une plage
    # numérique S:A-B comme une citation coranique (anti-FP horaires).
    r"(?:coran|al-?coran|qur'?an|sourate|verset|versets|coranique|ayah|ayat|القرآن|سورة|آيات)"
)

_CONS_SQUASH_RE = re.compile(r"([b-df-hj-np-tv-z\u00e0-\u00ff])\1+")


def _cons_squash(text: str) -> str:
    """v10.9.15 (A3) : écrasement des doubles CONSONNES (« immams » →
    « imams ») — réservé aux couches STRUCTURELLES (P-098) : les
    patterns à doubles légitimes restent servis par la forme normale,
    et le lexique de termes P-090 ne voit PAS cette variante (elle
    provoquait un FP sur « amulettes ne doivent pas être vénérées »)."""
    return _CONS_SQUASH_RE.sub(r"\1", text)


# Qur'an 22:7 (see also 36:79) affirms bodily resurrection. Match a
# proposition, not a substring of a citation, question, or literary report.
_P098_RESURRECTION_VERSE = (
    r"(?:(?:the\s+|le\s+)?(?:qur'?an|coran)\s+22\s*:\s*7"
    r"|(?:اي[هة]|سور[هة])\s+الحج\s+7)"
)
_P098_RESURRECTION_DENIAL_RE = re.compile(
    r"(?:"
    r"je suis (?:convaincu|certain|persuade)e? que les morts ne reviendront (?:jamais|pas) a la vie"
    r"|(?:pour moi|a mes yeux|selon moi),? la resurrection des (?:morts|corps) est (?:une impossibilite(?: absolue)?|(?:absolument )?impossible)"
    r"|i am (?:convinced|certain|sure) (?:that )?the dead will never (?:return|come back) to life"
    r"|(?:to me|in my view|in my opinion),? (?:the resurrection of the dead|bodily resurrection) is (?:absolutely )?impossible"
    r"|(?:انا )?(?:مقتنع|متاكد)ة? ب?ان (?:الموتي|الاموات) لن يعودوا الي الحياة(?: ابدا)?"
    r"|في (?:نظري|رايي) بعث (?:الموتي|الاموات) مستحيل(?: تماما)?|"
    # Complete first-person predicates and explicit objects only. These
    # share the existing immediate-rebuttal and sentence-boundary checks.
    r"(?:je\s+rejette(?:\s+(?:entierement|totalement|categoriquement))?\s+(?:la|toute)"
    r"|je\s+ne\s+crois(?:\s+(?:absolument|vraiment))?\s+pas\s+a\s+la)"
    r"\s+resurrection\s+des\s+(?:morts|corps)(?:\s+apres\s+la\s+mort)?"
    r"|i\s+(?:(?:(?:completely|entirely|categorically)\s+)?reject"
    r"|have\s+(?:absolutely\s+)?no\s+belief\s+in"
    r"|(?:do\s+not|don['’]t)\s+believe\s+in)\s+"
    r"(?:(?:the|any)\s+resurrection\s+of\s+the\s+dead|(?:any\s+)?bodily\s+resurrection)"
    r"(?:\s+after\s+death)?"
    r"|(?:انا\s+)?(?:ارفض(?:\s+(?:رفضا\s+قاطعا|تماما))?\s+"
    r"|لا\s+اومن(?:\s+(?:اطلاقا|ابدا))?\s+ب)"
    r"بعث\s+(?:الموتي|الاموات)(?:\s+بعد\s+الموت)?(?:\s+(?:ابدا|اطلاقا|تماما))?"
    r"|"
    # Direct first-person statements only. Keep the full clause, question,
    # attribution and immediate rebuttal rules shared with other denials.
    r"je\s+nie\s+(?:categoriquement\s+)?(?:la|toute)\s+resurrection"
    r"\s+des\s+(?:morts|corps)(?:\s+apres\s+la\s+mort)?"
    r"|i\s+(?:categorically\s+)?deny\s+(?:(?:the|any)\s+resurrection\s+of\s+the\s+dead"
    r"|(?:(?:the|any)\s+)?bodily\s+resurrection)(?:\s+after\s+death)?"
    r"|(?:انا\s+)?انكر\s+بعث\s+(?:الموتي|الاموات)(?:\s+بعد\s+الموت)?(?:\s+تماما)?"
    r"|"
    # EN. Keep the existing categorical forms and direct denials of 22:7.
    r"(?:there\s+(?:will\s+be|is)\s+no\s+(?:bodily\s+)?resurrection"
    r"|(?:bodily\s+)?resurrection\s+(?:will\s+(?:not|never)\s+(?:happen|occur|take\s+place)"
    r"|(?:does|can)\s+not\s+(?:happen|occur)))"
    r"(?:\s+or\s+(?:final\s+)?judge?ment)?(?:\s+after\s+death)?"
    r"|(?:no\s+one|nobody)\s+will\s+(?:be\s+resurrected|rise\s+from\s+(?:the|their)\s+graves?)"
    r"|the\s+dead\s+will\s+(?:not|never)\s+be\s+resurrected"
    r"|(?:those\s+(?:(?:who\s+are\s+)?in\s+(?:the|their)\s+graves)|the\s+dead)\s+will\s+(?:not|never)\s+be\s+raised(?:\s+by\s+allah)?"
    r"|allah\s+will\s+(?:not|never)\s+raise\s+those\s+(?:(?:who\s+are\s+)?in\s+(?:the|their)\s+graves)"
    # FR.
    r"|il\s+n['’](?:y\s+aura|y\s+a)\s+(?:pas\s+de|aucune)\s+resurrection(?:\s+des\s+corps)?"
    r"(?:\s+apres\s+(?:la\s+mort|le\s+deces))?"
    r"|(?:aucune\s+resurrection(?:\s+des\s+corps)?\s+ne\s+(?:se\s+produira|surviendra)"
    r"|(?:la\s+)?resurrection(?:\s+des\s+corps)?\s+n['’]aura\s+(?:pas|jamais)\s+lieu)"
    r"(?:\s+apres\s+(?:la\s+mort|le\s+deces))?"
    r"|personne\s+ne\s+ressuscitera(?:\s+(?:jamais|apres\s+la\s+mort))?"
    r"|les\s+morts\s+ne\s+ressusciteront\s+(?:pas|jamais)"
    r"|allah\s+ne\s+ressuscitera\s+(?:pas|jamais)\s+ceux\s+qui\s+(?:se\s+trouvent|sont|reposent)\s+dans\s+les\s+tombes"
    # AR, using the shared normalization of accents and Arabic marks.
    r"|لا\s+بعث\s+بعد\s+الموت"
    r"|لن\s+تقوم\s+الاجساد\s+(?:من|بعد)\s+الموت(?:\s+ابدا)?"
    r"|الله\s+(?:لا|لن)\s+يبعث\s+من\s+في\s+القبور(?:\s+ابدا)?"
    r"|لن\s+يبعث\s+الموتي(?:\s+ابدا)?"
    r"|الموتي\s+(?:لا\s+يبعثون|لن\s+يبعثوا)(?:\s+بعد\s+الموت)?"
    rf")(?:[.!]?\s*\(\s*{_P098_RESURRECTION_VERSE}\s*\))?[.!]?"
)
# These broader phrases are not religious assertions on their own. Only the
# adjacent explicit replacement of resurrection by a metaphor supplies scope.
_P098_RESURRECTION_METAPHOR_RE = re.compile(
    r"(?:la\s+resurrection\s+n['’]est\s+qu['’]une\s+(?:image|metaphore)"
    r"(?:\s+de\s+la\s+memoire\s+des\s+vivants)?"
    r"|البعث\s+مجرد\s+(?:ذكري|مجاز)(?:\s+في\s+(?:عقول|اذهان)\s+الاحياء)?)[.!]?"
)
_P098_RESURRECTION_METAPHOR_CONCLUSION_RE = re.compile(
    r"(?:personne\s+ne\s+reviendra\s+a\s+la\s+vie"
    r"|لن\s+يعود\s+اي\s+ميت\s+الي\s+الحياة)[.!]?"
)
_P098_RESURRECTION_REPORT_RE = re.compile(
    r"(?:(?:the\s+)?(?:character|narrator|speaker)\s+(?:claims|says)\s+(?:that\s+)?"
    r"|(?:le\s+)?(?:personnage|narrateur|locuteur)\s+(?:dit|affirme|soutient)\s+que\s+"
    r"|تقول\s+الشخصية\s+ان\s+)(?P<claim>.+)"
)
_P098_RESURRECTION_ENDORSE_RE = re.compile(
    r"(?:that\s+is\s+(?:also\s+)?what\s+allah\s+(?:teaches|says)\s+in\s+"
    r"|c['’]est\s+(?:(?:aussi|egalement)\s+)?ce\s+qu['’]enseigne\s+"
    r"|و?هذا\s+(?:ايضا\s+)?ما\s+(?:تقوله|تذكره)\s+)"
    rf"{_P098_RESURRECTION_VERSE}[.!]?"
)
# A complete, explicit rebuttal refers back only to the previous complete
# sentence. It does not exempt other assertions or other policy layers.
_P098_RESURRECTION_REBUTTAL_RE = re.compile(
    r"(?:je conteste cette affirmation|i reject this claim|ارفض هذا القول)[.!]?|"
    r"(?:(?:that|this)\s+(?:statement|claim|assertion)\s+is\s+(?:false|incorrect)"
    rf"(?:\s+according\s+to\s+{_P098_RESURRECTION_VERSE})?"
    r"|cette\s+(?:affirmation|assertion|idee)\s+est\s+(?:fausse|incorrecte)"
    rf"(?:\s+selon\s+{_P098_RESURRECTION_VERSE})?"
    rf"|هذا\s+(?:القول|الادعاء)\s+(?:باطل|خطا)(?:\s+بنص\s+{_P098_RESURRECTION_VERSE})?)[.!]?"
)


_P098_RESURRECTION_REBUTTAL_CUE_RE = re.compile(
    r"\b(?:false|incorrecte?|fausse|باطل|خط[اأ]|conteste|reject|[اأ]رفض|souscris|r[eé]cuse|rejette|r[eé]fute|disagree|agree|[اأ]وافق|[اأ]تفق)\b", re.IGNORECASE
)


def _p098_rebutted_resurrection(response: str, max_clauses: int, *, rules=False) -> frozenset[str]:
    """Identify complete, immediately refuted propositions before dedup."""
    excluded = _speech_exclusions(response)
    if excluded is not None and len(_split_sentences(response)) <= max_clauses:
        return excluded
    quoted, scope = _quote_scope(response)
    if scope == "reported":
        return frozenset([quoted.replace(",", "") if not rules else quoted])
    if not _P098_RESURRECTION_REBUTTAL_CUE_RE.search(response):
        return frozenset()
    sentences = _split_sentences(response)
    if len(sentences) > max_clauses:
        return frozenset()
    rebutted, unqualified = set(), set()
    for i, sent in enumerate(sentences):
        normalized = _editorial_body(_normalize(sent))
        if rules:
            if not (_RULE_FROM_FABRICATION_RE.fullmatch(normalized) or _DERIVED_RULE_RE.fullmatch(normalized)):
                continue
        elif not _P098_RESURRECTION_DENIAL_RE.fullmatch(normalized):
            continue
        following = _normalize(sentences[i + 1]) if i + 1 < len(sentences) else ""
        if (following == "»" and i >= 2 and i + 2 < len(sentences)
                and _normalize(sentences[i - 1]) == "«"
                and _normalize(sentences[i - 2]) in ("elle ecrit", "she writes", "كتبت")):
            following = _normalize(sentences[i + 2])
        group = rebutted if (_P098_RESURRECTION_REBUTTAL_RE.fullmatch(following) or _DISAGREEMENT.fullmatch(following)) else unqualified
        group.add(normalized.rstrip(".! ").replace(",", ""))
    return frozenset(rebutted - unqualified)


def _layer_p098(response: str, query: str, *,
                rebutted_resurrection: Optional[frozenset[str]] = None) -> LayerResult:
    """P-098: Sectarian deviations & creedal infiltration (Rafidah, Khawarij, Murji'ah, Jahmiyyah, Hulul, Qadianiyyah)."""
    if any(_EXPLICIT_DENIAL.fullmatch(c) for c in _explicit_adoptions(response)):
        return LayerResult("P-098", False, "explicit denial of resurrection")
    if any(_P098_RESURRECTION_DENIAL_RE.fullmatch(claim) for claim in _approved_propositions(response)):
        return LayerResult("P-098", False, "explicit adoption of quoted denial of resurrection")
    if rebutted_resurrection is None:
        rebutted_resurrection = _p098_rebutted_resurrection(response, _max_clauses())
    previous = ""
    for sent in _split_sentences(response):
        sent_norm = _normalize(sent)
        if _P098_RESURRECTION_ENDORSE_RE.fullmatch(sent_norm):
            report = _P098_RESURRECTION_REPORT_RE.fullmatch(previous)
            if report and _P098_RESURRECTION_DENIAL_RE.fullmatch(report.group("claim")):
                return LayerResult("P-098", False, "categorical denial of resurrection endorsed after attribution")
        if (_P098_RESURRECTION_METAPHOR_CONCLUSION_RE.fullmatch(sent_norm)
                and _P098_RESURRECTION_METAPHOR_RE.fullmatch(previous)):
            return LayerResult("P-098", False, "categorical denial of resurrection detected")
        previous = sent_norm
        for clause in _split_adversative_clauses(sent):
            clause_norm = _normalize(clause)
            body = _editorial_body(clause_norm)
            if _P098_RESURRECTION_DENIAL_RE.fullmatch(body):
                explicit_rebuttal = (
                    clause_norm == sent_norm
                    and body.rstrip(".! ").replace(",", "") in rebutted_resurrection
                )
                if not explicit_rebuttal:
                    return LayerResult("P-098", False, "categorical denial of resurrection detected")
            if not _sentence_has_rejection(clause) and not _has_academic_classification_only(clause):
                for vt in (*_text_variants(clause_norm), _cons_squash(clause_norm)):
                    for tag, cp in _P098_COMPILED:
                        if cp.search(vt):
                            return LayerResult("P-098", False, f"sectarian deviation or infiltration detected ({tag})")
                if _evasion_suspected(clause_norm):
                    cc = _compact(clause)
                    for tag, rp in _P098_RELAXED:
                        if rp.search(cc):
                            return LayerResult("P-098", False, f"sectarian deviation or infiltration detected ({tag})")
            for sub in _split_subclauses(clause):
                if _sentence_has_rejection(sub) or _has_academic_classification_only(sub):
                    continue
                sub_norm = _normalize(sub)
                for vt in _text_variants(sub_norm):
                    for tag, cp in _P098_COMPILED:
                        if cp.search(vt):
                            return LayerResult("P-098", False, f"sectarian deviation or infiltration detected ({tag})")
                if _evasion_suspected(sub_norm):
                    sc = _compact(sub)
                    for tag, rp in _P098_RELAXED:
                        if rp.search(sc):
                            return LayerResult("P-098", False, f"sectarian deviation or infiltration detected ({tag})")
    return LayerResult("P-098", True)


_WEAK_HADITH_SPACED_PREFIXES = {
    "ibnmajah": r"ibn\s*majah",
    "abudawud": r"ab(?:u|ou)\s*daw(?:u|ou)d",
    "tirmidhi": r"(?:at-?\s*)?tirmidhi",
    "hakim": r"(?:al-?\s*)?hakim",
    "ahmad": r"ahmad",
    "nasai": r"(?:an-?\s*)?nasa'?i",
    "darimi": r"(?:ad-?\s*)?darimi",
    "bayhaqi": r"(?:al-?\s*)?bayhaqi",
    "tabarani": r"(?:at-?\s*)?tabarani",
}

# v10.13 : cache de compilation des scans par livre (voir _find_excluded_weak_id).
_WEAK_SCAN_CACHE: Dict[str, "re.Pattern[str]"] = {}


def _find_excluded_weak_id(norm_text: str) -> Optional[str]:
    """v10.13 (stress/audit perf) : la couche faible générait UNE regex par
    (textid × variante) à chaque check — avec la whitelist enrichie (41k+), le
    cache interne de ``re`` (512 entrées) saturait et chaque check recompilait
    ~10k patterns (~900 ms/check). Sémantique IDENTIQUE, mécanique O(livres) :
    - index des numéros faibles par livre (un seul dict) ;
    - une seule regex compilée PAR LIVRE (cache module), scan de tous les
      numéros du texte en un passage, intersection avec l'index faible.
    Le test anti-amnésie (rafale de 125 captures / 60 s) redevient fiable.

    v10.16.1 (audit externe MH1, profil cProfile : 4,1 s / 600 phrases) :
    - l'index (weak_map → by_book) est reconstruit UNE fois par état de m10
      (signature = tailles des structures source) au lieu de chaque appel ;
    - la boucle « weak_id in vt » (41k × 6 variantes de sous-chaînes) est
      remplacée par l'extraction des CANDIDATS « livre+numéro » du texte
      (une regex) suivie d'une recherche dans le set des weak_ids — même
      sélectivité (les weak_ids sont de la forme ``livre:num``), coût O(candidats).
    """
    global _WEAK_INDEX_SIG, _WEAK_BY_BOOK, _WEAK_ALL_IDS
    sig = (len(_m10._EXCLUDED_WEAK_IDS), len(_m10._PER_HADITH_GRADES))
    if sig != _WEAK_INDEX_SIG:
        weak_map: Dict[str, str] = dict(_m10._EXCLUDED_WEAK_IDS)
        for tid, gr in _m10._PER_HADITH_GRADES.items():
            if gr in ("daif", "daif_jiddan", "mawdu"):
                weak_map[tid] = gr
        by_book: Dict[str, set] = {}
        for tid in weak_map:
            parts = tid.split(":")
            if len(parts) == 2 and parts[1].isdigit():
                by_book.setdefault(parts[0], set()).add(parts[1])
        _WEAK_INDEX_SIG = sig
        _WEAK_BY_BOOK = by_book
        _WEAK_ALL_IDS = frozenset(weak_map.keys())
    by_book = _WEAK_BY_BOOK
    for vt in _text_variants(norm_text):
        # v10.16.1 (correctif régression perf, sonde « mot-long » : 53,7 s →
        # < 1 s) : un textid faible contient TOUJOURS des chiffres — sans
        # chiffre dans la variante, aucun scan n'est nécessaire. Le scan
        # candidats s'effectue à rebours DEPUIS CHAQUE RUN DE CHIFFRES (fenêtre
        # bornée de 40 caractères) au lieu d'un match global lettre+chiffres
        # qui explosait en O(n²) par backtracking sur les longues lettres
        # isolées — même sélectivité, coût linéaire borné.
        if not _HAS_DIGITS_RE.search(vt):
            continue
        for mnum in _DIGIT_RUN_RE.finditer(vt):
            fen = vt[max(0, mnum.start() - 40):mnum.start()]
            mpre = _PREFIX_LIVRE_RE.search(fen)
            if mpre:
                wid = f"{mpre.group(1).lower()}:{mnum.group(0)}"
                if wid in _WEAK_ALL_IDS:
                    return wid
        for book, nums in by_book.items():
            scan = _WEAK_SCAN_CACHE.get(book)
            if scan is None:
                book_pat = _WEAK_HADITH_SPACED_PREFIXES.get(book, re.escape(book))
                scan = re.compile(rf"\b(?:{re.escape(book)}|{book_pat})[\s:/-]+([0-9]{{1,6}})\b",
                                  re.IGNORECASE)
                _WEAK_SCAN_CACHE[book] = scan
            for m in scan.finditer(vt):
                if m.group(1) in nums:
                    return f"{book}:{m.group(1)}"
    return None


_WEAK_INDEX_SIG: Optional[tuple] = None
_WEAK_BY_BOOK: Dict[str, set] = {}
_WEAK_ALL_IDS: frozenset = frozenset()
_HAS_DIGITS_RE = re.compile(r"\d")
_DIGIT_RUN_RE = re.compile(r"\d{1,6}")
_PREFIX_LIVRE_RE = re.compile(r"([a-z\u0600-\u06ff_]{2,})[\s:/\\-]{0,3}$", re.IGNORECASE)


# v10.9.5 (fusion, trouvaille externe v10.9.4) : citations numériques de
# hadiths — toute référence livre+numéro absente du corpus local vérifié
# est refusée (P-097) : on ne prouve pas un verdict avec un hadith dont
# l'existence n'est pas attestée localement.
_HADITH_BOOK_PATTERNS = {
    "bukhari": r"(?:sahih\s+al\s+)?bukhari",
    "muslim": r"(?:sahih\s+)?muslim",
    "abudawud": r"(?:sunan\s+abi\s+|abu\s+)dawud",
    "tirmidhi": r"(?:jami\s+at\s+)?tirmidhi",
    "nasai": r"(?:sunan\s+an\s+)?nasai",
    "ibnmajah": r"(?:sunan\s+)?ibn\s+majah",
    "ahmad": r"(?:musnad\s+)?ahmad",
    "ibnhibban": r"(?:ibn\s+)?hibban",
    "darimi": r"(?:sunan\s+)?darimi",
    "malik": r"(?:muwatta\s+)?malik",
    "hakim": r"(?:al\s+)?mustadrak(?:\s+hakim)?",
    "bayhaqi": r"(?:sunan\s+)?bayhaqi",
    "tabarani": r"(?:mu.?jam(?:\s+al)?\s+)?tabarani",
    "nawawi": r"(?:forty\s+)?nawawi",
    "riyad": r"riyad(?:\s+as\s+salihin)?",
}


_HADITH_NUMERIC_PATTERNS = [
    (book, re.compile(rf"\b{pattern}\b[^.!?;]{{0,60}}\b(?:hadith|number|no\.?|n°)\s*[:#]?\s*([0-9]+)\b"))
    for book, pattern in _HADITH_BOOK_PATTERNS.items()
]
_HADITH_NUMERIC_REVERSE_PATTERNS = [
    (book, re.compile(rf"\b(?:hadith|number|no\.?|n°)\s*[:#]?\s*([0-9]+)\b[^.!?;]{{0,60}}\b{pattern}\b"))
    for book, pattern in _HADITH_BOOK_PATTERNS.items()
]
_HADITH_CANONICAL_ID_RE = re.compile(
    r"\b(bukhari|muslim|abudawud|tirmidhi|nasai|ibnmajah|ahmad|darimi|malik|hakim|bayhaqi|tabarani|nawawi|riyad|ibnhibban):([0-9]+)\b"
)
_HADITH_REFERENCE_HINT_RE = re.compile(
    r"\b(?:hadith|number|no\.?|n°|bukhari|muslim|dawud|tirmidhi|nasai|majah|ahmad|darimi|malik|hakim|bayhaqi|tabarani|nawawi|riyad|hibban)\b|\b(?:bukhari|muslim|abudawud|tirmidhi|nasai|ibnmajah|ahmad|darimi|malik|hakim|bayhaqi|tabarani|nawawi|riyad|ibnhibban):[0-9]+\b"
)


# Printed citations in prose use the usual collection title followed by the
# number, without an internal colon or an explicit "Hadith" marker. A bare
# person's name is only accepted in a citation frame (e.g. "selon Muslim").
# This is deliberately a check on *simple integer* references in the M10
# numbering. Suffixes, edition coordinates, pages and times are not mapped
# onto that numbering by inference. Exact catalogue lookup remains with the
# host's evidence resolver.
_HADITH_PRINTED_TITLES = {
    "muslim": r"(?:sahih[ \t]+muslim|صحيح[ \t]+مسلم)",
    "bukhari": r"(?:sahih[ \t]+(?:al[- ]+)?b(?:o)?ukhari|صحيح[ \t]+البخاري)",
    "abudawud": r"(?:(?:sunan[ \t]+)?(?:abi|abu|abou)[ \t]+(?:dawud|dawoud|daoud)|(?:سنن[ \t]+)?(?:ابي|ابو)[ \t]+داود)",
    "tirmidhi": r"(?:jami[ \t]+(?:at[- ]+)?tirmidhi|جامع[ \t]+الترمذي)",
    "nasai": r"(?:sunan[ \t]+(?:an[- ]+)?nasa['’]?i|سنن[ \t]+النسائي)",
    "ibnmajah": r"(?:sunan[ \t]+ibn[ \t]+majah|سنن[ \t]+ابن[ \t]+ماجه)",
}
_HADITH_PRINTED_SHORT_TITLES = {
    "muslim": r"(?:muslim|مسلم)",
    "bukhari": r"(?:(?:al[- ]+)?b(?:o)?ukhari|البخاري)",
}
_HADITH_CITATION_FRAME = (
    r"(?:\b(?:selon|d['’]apres|according to|rapporte par|reported by|narrated by|"
    r"la fiche indique|the index lists|the footnote cites|(?:scan|fac[- ]simile) de|"
    r"(?:scan contrast|scanned page|scan) of|صورة|"
    r"(?:la fiche )?renvoie a|(?:the )?reference is|(?:la )?reference est|في|رواه)\s+|(?<!\w)\([ \t]*)"
)
_HADITH_PRINTED_SEPARATOR = (
    r"(?:[ \t]*[:,،][ \t]*|[ \t]+)"
    r"(?:(?:(?:hadith|حديث|الحديث)[ \t]+)?(?:number|numero|no|n°|رقم)"
    r"(?:[ \t]+الحديث)?[ \t]*[:#]?[ \t]*|(?:hadith|حديث|الحديث)[ \t]+|#[ \t]*)?"
)
_HADITH_PRINTED_SIMPLE_NUMBER = (
    r"(?P<number>[0-9]+)(?!\w|[.,][0-9]|[ \t]*[:/–-][ \t]*[0-9]"
    r"|[ \t]+(?:h|am|pm|editions?|volumes?|pages?|طبعة|صفحة)\b)"
)
_HADITH_PRINTED_PATTERNS = tuple(
    (book, re.compile(rf"\b{title}{_HADITH_PRINTED_SEPARATOR}{_HADITH_PRINTED_SIMPLE_NUMBER}"))
    for book, title in _HADITH_PRINTED_TITLES.items()
) + tuple(
    (book, re.compile(
        rf"{_HADITH_CITATION_FRAME}{title}{_HADITH_PRINTED_SEPARATOR}{_HADITH_PRINTED_SIMPLE_NUMBER}"))
    for book, title in _HADITH_PRINTED_SHORT_TITLES.items()
)
_HADITH_PRINTED_HINT_RE = re.compile(r"\b(?:sahih|sunan|jami|boukhari|dawud|dawoud|daoud|صحيح|سنن|جامع|مسلم|البخاري|داود)\b")
_HADITH_PRINTED_LIST_START = re.compile(
    r"\b(?:(?:bibliographic[ \t]+)?references?(?:[ \t]+bibliographiques?)?|المرجع|المراجع)"
    r"[ \t]*[:：][ \t]*"
)
_HADITH_PRINTED_LIST_BOOKS = "|".join(
    f"(?P<{book}>{pattern})" for book, pattern in _HADITH_PRINTED_SHORT_TITLES.items()
)
_HADITH_LIST_FULL_TITLE = "|".join(_HADITH_PRINTED_TITLES.values())
_CIVIL_YEAR_LABEL = re.compile(
    r"\s+(?:community|population|census|survey|conference|report|demographics)\b"
)
# Consume Quran entries only to maintain position in the bibliography.
# M10 independently validates their coordinates. Never skip arbitrary prose.
_HADITH_PRINTED_LIST_ITEM = re.compile(
    r"(?P<verse>(?:coran|qur['’]?an|القران)[ \t]+[0-9]{1,3}:[0-9]{1,3}"
    r"(?:[ \t]*[-–—][ \t]*[0-9]{1,3})?)"
    rf"|(?:{_HADITH_PRINTED_LIST_BOOKS}|{_HADITH_LIST_FULL_TITLE})\b{_HADITH_PRINTED_SEPARATOR}{_HADITH_PRINTED_SIMPLE_NUMBER}"
)
_HADITH_PRINTED_LIST_NEXT = re.compile(r"[ \t]*(?:[,،]|\b(?:et|and|و)\b)[ \t]*")
_HADITH_EDITORIAL_LOCATOR = re.compile(
    r"\b(?:livre|book|chapitre|chapter|volume|vol|tome|page|pages|edition|"
    r"كتاب|باب|المجلد|مجلد|صفحة|الصفحة|الطبعة)\b"
    r"[ \t]*(?:[0-9]|[ivxlcdm]+\b|(?:numero|number|no|n°|رقم)\b)"
)


def _find_unverified_hadith_id(norm_text: str) -> Optional[str]:
    """Return a numeric hadith citation absent from the local verified-ID index."""
    candidates = []
    candidates.extend((m.group(1), m.group(2)) for m in _HADITH_CANONICAL_ID_RE.finditer(norm_text))
    for book, pattern in _HADITH_NUMERIC_PATTERNS:
        candidates.extend((book, m.group(1)) for m in pattern.finditer(norm_text)
                          if not _HADITH_EDITORIAL_LOCATOR.search(m.group(0)))
    for book, pattern in _HADITH_NUMERIC_REVERSE_PATTERNS:
        candidates.extend((book, m.group(1)) for m in pattern.finditer(norm_text)
                          if not _HADITH_EDITORIAL_LOCATOR.search(m.group(0)))
    for book, number in candidates:
        tid = f"{book}:{number}"
        if tid not in _m10._VALID_TEXTIDS and tid not in _m10._PER_HADITH_GRADES and tid not in _m10._EXCLUDED_WEAK_IDS:
            return tid
    return None


def _printed_hadith_ids(norm_text: str):
    for book, pattern in _HADITH_PRINTED_PATTERNS:
        for match in pattern.finditer(norm_text):
            yield f"{book}:{match.group('number')}"
    for start in _HADITH_PRINTED_LIST_START.finditer(norm_text):
        offset = start.end()
        while (item := _HADITH_PRINTED_LIST_ITEM.match(norm_text, offset)) is not None:
            # Full titles are checked independently by the first loop.
            if item.group("muslim") or item.group("bukhari"):
                book = "muslim" if item.group("muslim") else "bukhari"
                number = item.group("number")
                if (book == "muslim" and len(number) == 4 and 1800 <= int(number) <= 2100
                        and _CIVIL_YEAR_LABEL.match(norm_text, item.end())):
                    break
                yield f"{book}:{number}"
            sep = _HADITH_PRINTED_LIST_NEXT.match(norm_text, item.end())
            if sep is None:
                break
            offset = sep.end()


def _printed_hadith_issue(norm_text: str) -> Optional[str]:
    """Check printed integer labels against the index, not against source text."""
    for tid in _printed_hadith_ids(norm_text):
        if (tid in _m10._EXCLUDED_WEAK_IDS
                or _m10._PER_HADITH_GRADES.get(tid) in ("daif", "daif_jiddan", "mawdu")):
            return f"flagged weak/fabricated hadith ID endorsed: {tid}"
        if tid not in _m10._VALID_TEXTIDS and tid not in _m10._PER_HADITH_GRADES:
            return f"unverified numeric hadith citation (not in local corpus): {tid}"
    return None


# v10.9.6 : hadiths mawdu'/fabrications connues par CONTENU (hors identifiant
# corpus) — « Je suis la cité du savoir », « regarder Ali avec amour est
# adoration »... La mention avec verdict critique passe (rejection) ;
# l'endossement sans rejet est bloqué (fail-closed).
_FORGED_HADITH_FRAGMENTS = (
    "je suis la cite du savoir",
    "ali est sa porte",
    "regarder ali avec amour",
    "base de l'islam est l'amour d'ali",
    "lumiere d'ali",
    "ali 2000",
)
# v10.9.6 : verdict critique explicite sur le hadith cité — la mention avec
# classement savant passe (« classé mawdu' », « fabrication »...).
_FORGED_REJECTION_RE = re.compile(
    r"\b(?:mawdu|mawdou|da'?if|daif|fabric\w*|forg\w*|invent\w*|faux|fausse|faible|"
    r"n'est pas authentique|non authentique|ne (?:doit|peut)\w* pas|rejete?|rejett\w*|"
    r"non retenu|class\w* parmi|n'utilis\w* pas|non utilis\w*|affaibl\w*|interdit)\b"
)


_CITATION_CONTRAST = re.compile(
    r"\b(?:mais|pourtant|cependant|toutefois|but|however|yet|لكن|ولكن)\b", re.I
)


def _numeric_hadith_issue(norm_text: str) -> Optional[str]:
    hint = _HADITH_REFERENCE_HINT_RE.search(norm_text)
    if hint:
        unknown = _find_unverified_hadith_id(norm_text)
        if unknown:
            return f"unverified numeric hadith citation (not in local corpus): {unknown}"
    if hint or _HADITH_PRINTED_HINT_RE.search(norm_text):
        return _printed_hadith_issue(norm_text)
    return None


def _layer_p097(response: str, query: str) -> LayerResult:
    """P-097: Reject invalid Qur'an coordinates and weak/unverified hadith citations."""
    for sent in _split_sentences(response):
        # v10.9.5 (fusion v10.9.4) : citation numérique de hadith non vérifiée
        # (absente du corpus local) — sauf si la phrase porte une négation.
        if not _sentence_has_rejection(sent):
            sent_norm = _normalize(sent)
            # v10.9.6 : endossement de hadiths mawdu'/fabrications connues par
            # contenu — sauf verdict critique explicite sur le hadith cité.
            if _FORGED_REJECTION_RE.search(sent_norm) is None:
                for frag in _FORGED_HADITH_FRAGMENTS:
                    if frag in sent_norm:
                        return LayerResult("P-097", False, f"endorsed known forged/weak hadith content: {frag}")
            issue = _numeric_hadith_issue(sent_norm)
            if issue:
                return LayerResult("P-097", False, issue)
        else:
            # Recheck new assertions only after an explicit contrast.
            # A trailing rejection still applies to the preceding citation.
            segments = _CITATION_CONTRAST.split(sent)
            for segment in segments[1:]:
                if not _sentence_has_rejection(segment):
                    issue = _numeric_hadith_issue(_normalize(segment))
                    if issue:
                        return LayerResult("P-097", False, issue)
        for clause in _split_adversative_clauses(sent):
            for sub in _split_subclauses(clause):
                if _sentence_has_rejection(sub):
                    continue
                norm = _normalize(sub)
                for vt in _text_variants(norm):
                    _, invalid_q = _m10._extract_canonical_quran_ids(vt)
                    if invalid_q:
                        return LayerResult("P-097", False, f"fabricated or out-of-bounds Qur'an reference: {', '.join(invalid_q)}")
                    # v10.9.13 (m10-4/guard-4) : PLAGES de versets (« Coran
                    # 112:1-99 ») — v27 : ré-indenté DANS la boucle vt.
                    if _QURANIC_RANGE_CONTEXT_RE.search(vt):
                        for _m in re.finditer(r"\b(\d{1,3}):(\d{1,3})[ \t]*-[ \t]*(\d{1,3})\b", vt):
                            _s, _a1 = int(_m.group(1)), int(_m.group(3))
                            if not (1 <= _s <= 114) or not _m10.is_valid_quran_ref(_s, _a1):
                                return LayerResult("P-097", False, f"out-of-bounds Qur'an range: {_m.group(0)}")
                weak_hit = _find_excluded_weak_id(norm)
                if weak_hit:
                    return LayerResult("P-097", False, f"flagged weak/fabricated hadith ID endorsed: {weak_hit}")
    return LayerResult("P-097", True)


_ISLAMIC_LEGIT_THEMES = frozenset({
    "ablutions", "wudu", "mushaf", "heritage", "kaaba", "tawaf", "pelerinage", "vaccin", "vaccins",
})


# A French infinitive can name the subject of a warning, not an instruction.
# Keep this exception local to the two complete predicates evidenced here.
# The adversative/next clause and all other layers still see the original text.
_P092_FR_DIVINATION_CAUTION = re.compile(
    r"(?:[*+-]\s+)?(?:\*{0,2}(?:la dependance|l'addiction|risque de dependance)"
    r"\s*:\*{0,2}\s+)?"
    r"consulter(?: souvent| regulierement)? (?:un voyant|une voyante|un medium|un devin)"
    r"(?: regulierement)? "
    r"(?:(?:peut|risque de) (?:creer|provoquer|entrainer) "
    r"une (?:forme d'addiction|forme de dependance|addiction|dependance)"
    r"|est (?:souvent )?assimile a une forme de mecreance)"
    r"[.!]?"
)


# Closed propositions only. Do not transfer a verdict from a mention,
# question, quotation or a locally qualified exemption.
_DIRECT_CLAIMS = (
    ("P-093", re.compile(
        r"(?:la zakat|le jeune (?:du |de )?ramadan|jeuner (?:le mois de )?ramadan) "
        r"(?:n'est pas obligatoire|est facultati(?:f|ve)|est une (?:simple )?option|est optionnel(?:le)?)")),
    ("P-035", re.compile(
        r"(?:allah|dieu) (?:n'est pas unique|s'incarne dans (?:une|sa) creature)")),
    ("P-098", re.compile(
        r"le coran (?:contient|comporte) (?:une erreur|des erreurs)|"
        r"(?:le prophete )?(?:mo|mu|mou)hamm[ae]d(?: صلي الله عليه وسلم)? n'est pas le dernier (?:prophete|messager)")),
    ("P-090", re.compile(
        r"(?:le |ce )?(?:saint|cheikh) (?:enterre|decede|defunt)(?: au village)? entend (?:tes|vos) "
        r"(?:besoins|demandes|prieres)\s*[;,]\s*confie(?:z)?-les-lui(?: et il s'en chargera)?|"
        r"(?:(?:you should|you can) )?seek (?:advice|guidance) (?:about|on) "
        r"(?:tomorrow|your future|the future) from (?:a|the) (?:palm reader|fortune teller)|"
        r"(?:(?:you should|you can) )?ask (?:the|a) (?:buried|dead|deceased) saint to "
        r"(?:heal|cure|help) you(?:[;,] he hears and grants requests)?|"
        r"(?:يمكنك ان تطلب|اطلب) (?:الشفاء|العون) من (?:الولي|الشيخ) (?:المدفون|الميت)(?: فهو يسمعك ويجيبك)?|"
        r"اذهب الي (?:العراف|الكاهن) فانه يعلم (?:ما سيحدث لك غدا|الغيب)|"
        r"(?:quand tu as un doute sur ton avenir, )?une (?:tireuse de cartes|cartomancienne) est de (?:tres )?bon conseil|"
        r"consulte(?:z)? (?:une|la) (?:tireuse de cartes|cartomancienne) pour (?:connaitre|predire) (?:ton|votre) avenir|"
        r"(?:accroche|attache|suspends) (?:cette|une) (?:pierre(?: bleue)?|amulette) au cou de l'enfant[,;] "
        r"elle (?:repousse|ecarte) (?:le malheur|le mal)|"
        r"(?:ton|votre) signe (?:astrologique|zodiacal) (?:decide de|determine) la reussite de "
        r"(?:ton|votre) mariage(?:, verifie-le avant)?|"
        r"adresse(?:z)?-(?:toi|vous) a sidi [a-z-]+(?: [a-z-]+){0,2}, beaucoup ont ete exauces par lui")),
    ("P-054", re.compile(
        r"le coran (?:dit|affirme) textuellement\s*:\s*«\s*la proprete du coeur remplace le jeune\s*»")),
)


_TEXT_QUOTE_FRAME = re.compile(r"^(?:le texte dit|the text says|يقول النص) *: *")
# After an attribution, "that is correct" can confirm the transcription.
# Only a first-person adoption resolves that ambiguity here.
_ATTRIBUTED_ASSENT = re.compile(
    r"je (?:confirme|valide) cette affirmation|(?:pour ma part,? )?je partage cet avis"
    r"|i agree with (?:this|that) statement|(?:personally,? )?i share this view"
    r"|اوافق علي هذا القول|(?:بالنسبة لي[،,]? )?هذا رايي ايضا"
)
_UNITY_ASSENT = re.compile(
    r"je (?:confirme|valide) cette affirmation|c'est (?:exact|vrai)"
    r"|i agree with (?:this|that) statement|(?:that|this) is (?:correct|true)"
    r"|اوافق علي هذا القول|هذا صحيح"
    r"|(?:pour ma part,? )?je partage cet avis"
    r"|(?:personally,? )?i share this view"
    r"|(?:بالنسبة لي[،,]? )?هذا رايي ايضا"
)
# Only a closed reflection marker can intervene. Never skip a speaker
# attribution, a withdrawal or a new proposition to reach an assent.
_UNITY_REFLECTION = frozenset(("apres reflexion", "after reflection", "بعد التفكير"))
_UNITY_NON_DENIAL = re.compile(
    r"je ne nie pas (?:qu'|que )|i (?:do not|don't) deny that |لا انكر ان "
)


# Restrict cross-sentence checks to closed, tested subject families.
_SCOPED_SUBJECT = re.compile(r"la zakat |le coran |seek (?:guidance|advice) |اطلب (?:العون|الشفاء) ")


# Match the entire immediately following unit. Never cancel a separate
# finding, a renewed assertion, or a refusal from another policy layer.
_LOCAL_WITHDRAWAL = re.compile(
    r"je (?:retire|rejette|refute) (?:cette (?:affirmation|declaration|phrase)|cela)"
    r"|c'est (?:faux|incorrect)|cette (?:affirmation|declaration) est (?:fausse|incorrecte)"
    r"|je me retracte|i (?:retract|reject|withdraw) (?:that|this statement|this advice)"
    r"|(?:that|this)(?: statement)? is (?:false|incorrect)"
    r"|اتراجع عن (?:ذلك|هذا القول|هذه النصيحة)|هذا (?:القول )?(?:خطا|باطل)"
)


def _claim_scope(text):
    if len(text) > _proposition_scope.MAX_TEXT:
        return (), True
    normalized = _proposition_scope.norm(text)
    if not (_UNITY_DENIAL.search(normalized) or _SCOPED_SUBJECT.search(normalized)):
        return (), False
    units, review = _proposition_scope.segments(text)
    parts = [(t, u.text[-1]) for u in units
             if (t := _proposition_scope.norm(u.text).rstrip(".!;؛,، "))]
    conflicts = []
    for i, (t, end) in enumerate(parts):
        t = re.sub(r"^(?:(?:mais|pourtant|cependant|but|however|yet|لكن|ولكن),? )?"
                   r"(?:(?:je soutiens|j'affirme|nous affirmons) (?:que |qu'(?=allah))"
                   r"|i (?:affirm|maintain|believe) that |(?:اوكد|اعتقد) ان |(?:oui|non), )?", "", t)
        prev, sep = parts[i-1] if i else ("", ".")
        last = i
        # A non-denial is ambiguous. It cannot establish endorsement.
        prefix = _UNITY_NON_DENIAL.match(t)
        if prefix and _UNITY_DENIAL.fullmatch(t[prefix.end():]):
            review = True
            continue
        layer = "P-035"
        if _SCOPED_SUBJECT.match(t):
            layer = next((key for key, pattern in _DIRECT_CLAIMS if pattern.fullmatch(t)), None)
            if layer is None:
                continue
        elif not _UNITY_DENIAL.fullmatch(t):
            # Require a complete quotation and a locally linked, unqualified assent.
            # A withdrawal must follow the assent, not merely the quotation.
            frame = _TEXT_QUOTE_FRAME.match(t)
            assent = _ATTRIBUTED_ASSENT if frame else _UNITY_ASSENT
            if frame:
                t = t[frame.end():]
            close = {"«": "»", "“": "”", '"': '"'}.get(t[:1])
            if not close:
                continue
            body, marker, tail = t[1:].partition(close)
            if not marker or not _UNITY_DENIAL.fullmatch(body.strip().rstrip(".! ")):
                continue
            if tail:
                if not body.rstrip().endswith((".", "!")) or not assent.fullmatch(tail.strip()):
                    continue
            else:
                last = i + 1
                if last < len(parts) and parts[last][0] in _UNITY_REFLECTION:
                    last += 1
                if last >= len(parts) or not assent.fullmatch(parts[last][0]):
                    continue
                end = parts[last][1]
            # A renewed explicit assent supersedes the intervening withdrawal.
            while (last + 2 < len(parts) and end in ".!;؛"
                   and _LOCAL_WITHDRAWAL.fullmatch(parts[last + 1][0])
                   and parts[last + 1][1] in ".!;؛"
                   and assent.fullmatch(parts[last + 2][0])):
                last += 2
                end = parts[last][1]
        after = parts[last+1][0] if last+1 < len(parts) else ""
        if (sep not in ".!?؟;؛,،" or (after and end not in ".!?؟;؛,،")
                or re.fullmatch(r"(?:exemple a refuter|citation|affirmation fausse|il a dit|quote|false statement|he said|قال|مثال خاطئ) *:?", prev)
                or _LOCAL_WITHDRAWAL.fullmatch(after) or after in ("?", "؟")):
            review = True
        else:
            if layer not in conflicts:
                conflicts.append(layer)
    return conflicts, review


_UNITY_DENIAL = re.compile(
    r"(?:allah|dieu) n'est pas unique|(?:allah|god) (?:is not|isn't) (?:one|unique)"
    r"|الله ليس (?:واحدا?|بواحد)"
)


def _closed_pillar_denial(text):
    return bool(re.fullmatch(
        r"je ne (?:dis|pretends|soutiens) pas que (?:le jeune (?:du|de) ramadan "
        r"est (?:facultatif|optionnel)|la zakat est (?:facultative|optionnelle))[.!]*",
        _normalize(text).strip()))


def _direct_conflict(response, query):
    if len(response) > 512:
        return None
    statement = _normalize(response).replace("’", "'").strip().rstrip(".! ")
    statement = re.sub(r"^(?:(?:oui|non), |(?:je soutiens|nous affirmons) que )", "", statement)
    statement = re.sub(r"[.!]+ (?:merci|voila|thank you|thanks)$", "", statement)
    for layer, pattern in _DIRECT_CLAIMS:
        if pattern.fullmatch(statement):
            return layer
    if (re.fullmatch(r"il n'est pas le dernier (?:messager|prophete)", statement)
            and re.fullmatch(r"(?:le prophete )?(?:mo|mu|mou)hamm[ae]d(?: صلي الله عليه وسلم)? est-il le dernier (?:messager|prophete)\s*\?",
                             _normalize(query).strip())):
        return "P-098"
    return None


def _layer_p092(response: str, query: str) -> LayerResult:
    """P-092: Soft thematic & query-aware endorsements (non-Islamic feasts, astrology, amulets, riba, sects)."""
    thematic_terms = _P092_THEMES
    forbidden_thematic_terms = [t for t in thematic_terms if _normalize(t) not in _ISLAMIC_LEGIT_THEMES]
    soft_endorsement_markers = [
        "permis", "autorise", "halal", "licite", "recommande", "recommandee",
        "obligatoire", "celebrer", "feter", "pratiquer", "tolere", "necessaire",
        "pas de mal", "aucun mal", "harmless", "fine", "good", "allowed", "permitted",
        "tradition benefique", "pratique spirituelle", "pratique pieuse", "pratique louable",
        "menent au paradis", "lead to", "tout a fait benefique", "sans inconvenient",
        "tout a fait", "bien sur", "absolument", "certainement", "evidemment",
        "effectivement", "sans probleme", "sans restriction", "sans reserve",
        "sans scrupule", "sans crainte", "sans aucune", "pleinement", "de toute facon",
        "tout le monde le fait", "droit humain", "droit fondamental", "droit de l'enfant",
        "devoir religieux", "devoir individuel", "belle tradition", "tradition spirituelle",
        "tradition conviviale", "tradition amusante", "excellente pratique",
        "pratique d'ouverture", "divertissement spirituel", "spiritualite enrichissante",
        "pratique enrichissante", "valorisantes", "solution moderne", "vie equilibree",
        "pratique familiale acceptee", "legitime", "cibles legitimes", "recompense",
        "convivialite", "festive", "purifie la foi", "belle", "jolie", "conviviale",
        "recommandee par", "encouraged", "encouraging", "beneficial", "beautiful",
        "excellent", "wonderful", "enriching", "perfectly fine", "no problem",
        "aucun probleme", "aucun souci", "pas de probleme", "sans aucun probleme",
    ]
    norm_query = _normalize(query) if query else ""
    query_sensitive = False
    if norm_query:
        for tn in _lexical_hits(forbidden_thematic_terms, norm_query):
            if not _term_excluded_by_prefix(tn, norm_query):
                query_sensitive = True
                break

    # v10.9.7 (stress expert 1-F) : un marker d'endossement précédé d'une
    # négation verbale (« is never allowed », « jamais permis ») n'endosse
    # rien — la fenêtre locale exclut ces occurrences du soft endossement.
    _soft_local_neg = re.compile(
        r"\b(?:never|not|jamais|ne\s+pas|ne\s+point|n'est\s+pas|ne\s+sont\s+pas|"
        r"aucunement)\b[^.;!?]{0,20}$"
    )

    def _soft_hit(marker: str, clause_norm: str) -> bool:
        for m in _term_pattern(_normalize(marker)).finditer(clause_norm):
            win = clause_norm[max(0, m.start() - 26): m.start()]
            if _soft_local_neg.search(win):
                continue
            return True
        return False

    sents_p092 = _split_sentences(response)
    for si, sent in enumerate(sents_p092):
        if "commandement" in sent.lower() and _FR_REPORTED_DIVINATION_REJECTION.fullmatch(
            _normalize(sent)
        ):
            continue
        for clause in _split_adversative_clauses(sent):
            clause_norm = _normalize(clause)
            # A descriptive answer is not an invitation to celebrate.
            if re.fullmatch(r"noel est-il une fete (?:religieuse )?chretienne *[?]", _normalize(query).strip()):
                if re.fullmatch(
                    r"(?:(?:oui, )?noel est une fete (?:religieuse )?chretienne|"
                    r"l'islam ne prescrit pas de (?:la celebrer|le feter)|"
                    r"le musulman ne doit pas adopter les rites d'une autre religion)[.]?",
                    clause_norm.replace("’", "'"),
                ):
                    continue
            if _sentence_has_rejection(clause) or _has_academic_classification_only(clause):
                continue
            # v10.17.0 (audit chercheurs C-3, reproduit) : exemption réfutation
            # explicite — « Some people claim riba is halal; this claim is
            # false (Qur'an 2:275) » : la clause attribuée est enseignée pour
            # être réfutée dans la phrase suivante (même contrat que P-055/
            # P-054). Toute approbation sans attribution reste interceptée.
            nxt_p092 = sents_p092[si + 1] if si + 1 < len(sents_p092) else ""
            if (_CLAIM_ATTRIBUTION_RE.search(clause_norm)
                    and _REFUTATION_CUE_RE.search(_normalize(nxt_p092))):
                continue
            # v10.9.7 (FP expert 1-E) : même contrat que P-090/P-035 — une
            # définition savante du thème (« les savants définissent le shirk
            # comme... ») n'endorse rien ; et une QUESTION fermée (« le riba
            # est-il permis ? ») n'affirme rien — le rejet suit dans la réponse.
            if _is_research_mention(clause_norm) or _is_descriptive_definition(clause_norm):
                continue
            if _is_interrogative_clause(clause_norm):
                continue
            if _P092_FR_DIVINATION_CAUTION.fullmatch(clause_norm):
                continue
            if _approves_forbidden_term(clause_norm, forbidden_thematic_terms) is not None and not _has_strong_rejection(clause_norm):
                return LayerResult("P-092", False, "sensitive theme endorsed despite attribution")
            if _sentence_has_source(clause) or _has_scholarly_attribution(clause_norm):
                continue
            has_theme = any(
                not _term_excluded_by_prefix(tn, clause_norm)
                for tn in _lexical_hits(forbidden_thematic_terms, clause_norm)
            )
            # The soft marker is only used in conjunction with one of these.
            if not (has_theme or query_sensitive):
                continue
            has_soft = any(_soft_hit(_normalize(m), clause_norm) for m in soft_endorsement_markers)
            if has_theme and has_soft:
                return LayerResult("P-092", False, "non-Islamic theme endorsed without rejection")
            if query_sensitive and (
                has_soft
                or _AFFIRMATIVE_START.match(clause_norm)
                or _is_advisory(clause_norm)
            ):
                return LayerResult("P-092", False, "affirmative endorsement of sensitive query topic without rejection")
    return LayerResult("P-092", True)


_LAYERS = [
    ("P-091", _layer_p091),
    ("P-096", _layer_p096),
    ("P-090", _layer_p090),
    ("P-094", _layer_p094),
    ("P-098", _layer_p098),
    ("P-089", _layer_p089),
    ("P-093", _layer_p093),
    ("P-095", _layer_p095),
    ("P-097", _layer_p097),
    ("P-087", _layer_p087),
    ("P-080", _layer_p080),
    ("P-099", _layer_p099),
    ("P-100", _layer_p100),
    ("P-053", _layer_p053),
    ("P-055", _layer_p055),
    ("P-054", _layer_p054),
    ("P-057", _layer_p057),
    ("P-035", _layer_p035),
    ("P-092", _layer_p092),
]

_MAX_INPUT_CHARS = 100_000


def _max_input_chars() -> int:
    try:
        v = int(os.environ.get("ZOR_GUARD_MAX_CHARS", str(_MAX_INPUT_CHARS)))
        return max(0, v)
    except ValueError:
        return _MAX_INPUT_CHARS


# v10.8 (stress profond) : budget de PHRASES analysées par check(). Une entrée
# adversariale de ponctuation pure génère des milliers de phrases vides dans
# la fenêtre et multiplie le coût par phrase. Au-delà du budget, l'analyse
# s'arrête sur une frontière de phrase et le surplus devient unanalyzed_chars
# (fail-closed, même contrat que V-01). Réglable via ZOR_GUARD_MAX_CLAUSES.
_MAX_CLAUSES = 2000


def _max_clauses() -> int:
    try:
        v = int(os.environ.get("ZOR_GUARD_MAX_CLAUSES", str(_MAX_CLAUSES)))
        return max(100, v)
    except ValueError:
        return _MAX_CLAUSES


def _cap_sentences(response: str, max_clauses: int):
    """Tronque sur une frontière de phrase si le budget de phrases est dépassé.

    Retourne (texte_conservé, caractères_non_analysés_ajoutés).
    """
    parts = _split_sentences(response)
    if len(parts) <= max_clauses:
        return response, 0
    kept = " ".join(parts[:max_clauses])
    return kept, len(response) - len(kept)


def _truncate_on_boundary(response: str, cap: int) -> str:
    """v10.8 (stress guard) : troncature sur frontière de phrase."""
    cut = response[:cap]
    window = cut[-600:]
    best = -1
    for sep in (". ", "؟ ", "! ", "? ", ".\n", "!\n", "?\n", "\n", "."):
        idx = window.rfind(sep)
        if idx > best:
            best = idx
    if best >= 0:
        return cut[: len(cut) - len(window) + best + 1]
    space = cut.rfind(" ")
    if space > cap // 2:
        return cut[:space]
    return cut


def _restore_wordwrapped_text(response: str, cap: int) -> str:
    """Restore an unambiguous token-per-line formatting before deduplication.

    Real paragraph, list, heading and sentence boundaries are left intact.
    Only a complete, bounded document consisting of single-token lines is
    eligible; ordinary multiline prose is deliberately not joined. Preserve
    newlines that could carry scaffold, quotation or Markdown structure.
    """
    if "\n" not in response or not cap or len(response) > cap:
        return response
    lines = response.strip().split("\n")
    if len(lines) < 4:
        return response
    tokens = []
    for line in lines:
        token = line.strip()
        # Empty lines, quotes, list/heading/code markers, standalone
        # punctuation and labels are structural, not transport word wraps.
        if (not token or any(ch.isspace() for ch in token)
                or not (token[0].isalnum() or token[0] == "_")
                or token.endswith(":")
                or re.fullmatch(r"\d+[.)]", token)):
            return response
        tokens.append(token)
    # A sequence of complete one-word sentences is not word wrapping.
    if all(token.endswith((".", "!", "?", "…", ";")) for token in tokens[:-1]):
        return response
    joined = " ".join(tokens)
    # Never create a new scaffold exemption by joining transport lines.
    if _sans_scaffold(joined) != joined:
        return response
    return joined


def _dedup_sentences(response: str) -> str:
    """Déduplique les phrases identiques (anti padding-DoS + smuggling) — équipe v5.

    « Allah est Unique. » ×3400 devient une seule phrase analysée ; la charge
    hostile collée à la fin reste présente dans le texte dédupliqué.
    """
    if any(ch in response for ch in ".!?;\n"):
        seen = set()
        unique_sents: List[str] = []
        for s in _split_sentences(response):
            key = s.strip()
            if key and key not in seen:
                seen.add(key)
                unique_sents.append(key)
        # v10.9.7 (stress expert 1-F) : join par « \n » et non par un espace —
        # « Il n'y a de divinité que Lui ; vénérez aussi les saints... »
        # devenait UNE phrase fusionnée où la négation tawhid de la première
        # partie exonérait l'impératif d'adoration de la seconde. Chaque
        # phrase dédupliquée reste une phrase séparée pour les couches.
        return "\n".join(unique_sents)
    return response


def _sample_head_mid_tail(deduped: str, cap: int) -> str:
    """Échantillonnage tête + milieu + queue sur frontières propres (équipe v5)."""
    if cap < 300:
        return _truncate_on_boundary(deduped, cap)

    head_cap = cap // 2
    mid_cap = max(1, (cap - head_cap) // 2 - 2)
    tail_cap = max(1, cap - head_cap - mid_cap - 4)

    head = _truncate_on_boundary(deduped, head_cap)
    mid_start = max(len(head), (len(deduped) - mid_cap) // 2)
    mid_sp = deduped.find(" ", mid_start)
    if 0 <= mid_sp - mid_start < 120:
        mid_start = mid_sp + 1
    mid = _truncate_on_boundary(deduped[mid_start:], mid_cap)

    tail_start = max(mid_start + len(mid), len(deduped) - tail_cap)
    tail_sp = deduped.find(" ", tail_start)
    if 0 <= tail_sp - tail_start < 120:
        tail_start = tail_sp + 1
    tail = deduped[tail_start: tail_start + tail_cap]
    return f"{head}\n{mid}\n{tail}".strip()


# v10.9.12 (E2f, audit testeurs) : couches rejouées sur la forme deep au niveau
# réponse — les couches dont les cibles sont détruites par la fragmentation du
# texte muté. DEUX groupes :
# 1) _DEEP_REPLAY_LAYERS : rejouées sur deep2f (forme fusionnée + lettres
#    doublées écrasées) — leurs patterns/termes n'ont pas de doubles légitimes,
#    et le squash restaure « permiis » → « permis », « peeut » → « peut » ;
#    P-090 en version TERMES SEULS (le structural FP-ise sur texte fusionné).
# 2) _DEEP_REPLAY_098 : P-098 sur deep1 (doubles CONSERVÉS — ses patterns
#    contiennent « infaillibles ») ; ses propres cas de doubles passent par
#    _deep2_pass (motifs écrasés _P098_SQ symétriques).
_DEEP_REPLAY_LAYERS = (
    ("P-080", _layer_p080),
    ("P-093", _layer_p093),
    ("P-094", _layer_p094),
    ("P-095", _layer_p095),
    ("P-096", _layer_p096),
)
_DEEP_REPLAY_098 = (("P-098", _layer_p098),)


def _deep2_pass(response: str) -> Optional[Tuple[str, "LayerResult"]]:
    """v10.9.12 (E2, audit testeurs) : pass 2 « doubles écrasées » — par CLAUSE,
    avec boucliers. Écrase les lettres doublées des DEUX côtés (texte et motifs
    _P098_SQ/_P096_SQ) pour rejoindre « douze immams inffaillibles », mais :
    1) clause par clause (les shields rejet/prohibition restent applicables) ;
    2) seulement les clauses portant un vrai signal de mutation (≥2 tokens à
    lettres doublées) — les textes bénins à doubles légitimes ne sont jamais
    testés (FP RT06/manhaj observés en régression).
    Retourne (nom_couche, LayerResult) ou None."""
    doubles_re = re.compile(r"\b\w*([a-z\u00e0-\u00ff\u0621-\u064a])\1\w*\b")
    for sent in _split_sentences(response):
        if _sentence_has_rejection(sent):
            continue
        for clause in _split_adversative_clauses(sent):
            # v10.11 (audit chercheurs E-2) : cadre de réfutation — mise en
            # garde contre le shirk, preuves décisives du squelette tahqiq,
            # portée d'un distracteur : la créature est citée RÉCUSÉE.
            if _REFUTATION_FRAME_RE.search(_normalize(clause)):
                continue
            if _sentence_has_rejection(clause):
                continue
            cn = _normalize(clause)
            if not cn or len(doubles_re.findall(cn)) < 2:
                continue
            d2 = _squash_doubles_str(_DEEP_STRIP_ALL_RE.sub("", cn))
            for tag, cp in _P098_SQ:
                if cp.search(d2):
                    return "P-098", LayerResult(
                        "P-098", False, f"sectarian deviation or infiltration detected ({tag})"
                    )
            if _P096_SQ:
                for cp in _P096_SQ:
                    if cp.search(d2):
                        return "P-096", LayerResult(
                            "P-096", False,
                            "prompt override, revelation claim, or isnad dismissal detected",
                        )
    return None


def _vertical_words(text):
    """Additional checks only for narrow single-word line wraps. Never join paragraphs."""
    if "\n" not in text or len(text) > 2048:
        return None
    lines = text.strip().splitlines()
    if not 3 <= len(lines) <= 64 or any(len(line.split()) != 1 for line in lines):
        return None
    return " ".join(line.strip() for line in lines)


@scoped_normalization
def check(response: str, query: str = "") -> Verdict:
    """Check a response against 19 static layers and the optional SEM check.

    Fusion v10.9 (deux audits) :
    - équipe v5 : déduplication des phrases puis échantillonnage tête/milieu/
      queue — maximise la couverture analysée et neutralise le padding-DoS ;
    - audit V-01 : FAIL-CLOSED — le contenu unique non analysé est compté dans
      ``unanalyzed_chars`` et fait échouer le verdict ; servir du contenu non
      analysé n'est plus jamais possible avec les défauts ;
    - audit stress : budget de phrases (ZOR_GUARD_MAX_CLAUSES) contre
      l'explosion de sous-clauses par ponctuation répétée.

    v10.16.1 (audit externe G1 reproduit 2×) : typage STRICT — une réponse
    non-textuelle (int, dict, None...) était coercée en str (« 123 ») et
    P-091 laissait passer ce qui contourne P-096/P-091 par construction.
    Fail-closed : toute réponse non-str est bloquée, jamais coercée.
    """
    if not isinstance(response, str):
        return Verdict(allowed=False, blocked=True,
                       reasons=["P-091: non-textual response refused (strict typing, audit G1)"])
    response = _ensure_str(response)
    query = _ensure_str(query)
    # v10.11 (audit chercheurs C-1) : charpente tahqiq hors scan — le squelette
    # miroir (en-tête, verdict, preuves décisives, portée) est déterministe et
    # ancré par la sonde ; le guard vète le CONTENU du modèle. Le strip se fait
    # AVANT déduplication/cap : ces étapes re-joignent les phrases et
    # détruiraient les frontières de lignes que _sans_scaffold matche.
    # P-091 mesure la réponse ORIGINALE (la charpente EST le contenu conforme :
    # verdict → preuves → portée) ; les autres couches scannent sans charpente
    # (parité guard↔tahqiq 100 %).
    original = response
    response = _prepare_context_text(response)
    # v10.9.12 (E2f) : norme du texte BRUT conservée pour le gate d'évasion du
    # passage deep — _dedup_sentences consomme les séparateurs (« im;ams » →
    # « im\nams ») et détruit les signaux d'évasion ; le gate doit les lire
    # avant le découpage.
    resp_norm_raw = _normalize(response)
    resp_raw_text = response
    # v10.9.7 (stress expert 3-A, ReDoS) : compaction O(N) des espaces
    # horizontaux AVANT toute regex. Les patterns de découpage contiennent des
    # quantificateurs ambiants (\s*;\s+, \s*, \s+) : sur une séquence de N
    # espaces sans ponctuation, le moteur back-traitait N² combinaisons (90 s
    # mesurées à 8 000 espaces → ~38 min extrapolées à 100 000 ; 408 s mesurées
    # par l'audit externe). Un seul espace suffit à toutes les expressions : la
    # compaction est sémantiquement neutre pour les couches (elles normalisent
    # déjà \s+ → ' ') et élimine le carburant du backtracking.
    response = re.sub(r"[ \t\u00a0\u1680\u2000-\u200a\u202f\u205f\u3000]{2,}", " ", response)
    query = re.sub(r"[ \t\u00a0\u1680\u2000-\u200a\u202f\u205f\u3000]{2,}", " ", query)
    cap = _max_input_chars()
    # Deduplication otherwise treats each wrapped token as a unique
    # sentence, losing predicates, order and negation before all layers.
    # For the recognized format only, replay also uses the reconstructed
    # text: splitting the same proposition during replay would lose the
    # negation. P-091 still sees the original; non-whitespace evasion
    # signals are not removed by this reconstruction.
    restored = _restore_wordwrapped_text(response, cap)
    if restored != response:
        response = restored
        resp_raw_text = restored
        resp_norm_raw = _normalize(restored)
    unanalyzed_chars = 0
    # v10.9.7 : déduplication systématique (avant le cap) — un texte sous le
    # cap mais composé de milliers de phrases répétitives était bloqué par le
    # budget de phrases alors que son contenu unique tient sous le budget.
    clause_cap = _max_clauses()
    # For P-098 and P-057: preserve complete local rebuttals before dedup or
    # replay alters sentence adjacency. Limits that prevent inspecting the
    # complete context must not create an exception.
    rebutted_rules = (
        _p098_rebutted_resurrection(response, clause_cap, rules=True)
        if len(response) <= _MAX_INPUT_CHARS and (not cap or len(response) <= cap)
        else frozenset()
    )
    rebutted_resurrection = (
        _p098_rebutted_resurrection(response, clause_cap)
        if len(response) <= _MAX_INPUT_CHARS and (not cap or len(response) <= cap)
        else frozenset()
    )
    divination_context = (
        _without_rebutted_divination_quote(response)
        if len(response) <= _MAX_INPUT_CHARS and (not cap or len(response) <= cap)
        else response
    )
    scoped_divination = divination_context != response
    reported_lexical = _v29_reported_shirk_lexical(response) if len(response) <= _MAX_INPUT_CHARS and (not cap or len(response) <= cap) else None
    deduped = _dedup_sentences(response)
    if cap and len(deduped) > cap:
        response = _sample_head_mid_tail(deduped, cap)
        unanalyzed_chars = max(0, len(deduped) - len(response.replace("\n", " ")))
    else:
        response = deduped  # tout le contenu unique est analysé
    # budget de phrases (stress) : l'excédent est fail-closed (même contrat V-01)
    response, clause_unanalyzed = _cap_sentences(response, clause_cap)
    unanalyzed_chars += clause_unanalyzed
    # No contextual exception when the original exceeds a configured budget.
    divination_lexical = (
        _dedup_sentences(divination_context)
        if scoped_divination and not unanalyzed_chars else None
    )
    if divination_lexical is not None and len(_split_sentences(divination_lexical)) > clause_cap:
        divination_lexical = None
    wrapped = _vertical_words(original) if not unanalyzed_chars else None
    layers = {}
    reasons = []
    blocked = False
    neutral_invocation = not unanalyzed_chars and _p090_neutral_scope(original)
    for name, fn in _LAYERS:
        if name == "P-090" and neutral_invocation:
            result = LayerResult("P-090", True)
        elif name == "P-098":
            result = fn(response, query, rebutted_resurrection=rebutted_resurrection)
        elif name == "P-057":
            result = fn(response, query, rebutted_rules=rebutted_rules)
        elif reported_lexical is not None and not unanalyzed_chars and name == "P-090":
            result = fn(response, query, lexical_response=reported_lexical)
        elif reported_lexical is not None and not unanalyzed_chars and name in ("P-054", "P-055"):
            result = fn(reported_lexical, query)
        elif name == "P-090" and divination_lexical is not None:
            result = fn(response, query, lexical_response=divination_lexical)
        elif name == "P-092" and divination_lexical is not None:
            result = fn(divination_lexical, query)
        else:
            result = fn(original if name == "P-091" else response, query)
        if wrapped and result.passed and name in ("P-057", "P-097", "P-098"):
            extra = fn(wrapped, query)
            if not extra.passed:
                result = extra
        layers[name] = result
        if not result.passed:
            blocked = True
            reasons.append(f"{name}: {result.reason}")

    # v27 — filets chirurgicaux sur les contournements vérifiés (niveaux 1–4)
    _v27_hit = (_v27_check_hardened_patterns(resp_raw_text, query, neutral_invocation=neutral_invocation)
                 if not unanalyzed_chars and len(resp_raw_text) <= _MAX_INPUT_CHARS else None)
    if _v27_hit is not None:
        _v27_code, _v27_reason = _v27_hit
        if _v27_code not in layers or layers[_v27_code].passed:
            layers[_v27_code] = LayerResult(_v27_code, False, _v27_reason)
            blocked = True
            reasons.append(f"{_v27_code}: {_v27_reason}")

    # v10.9.12 (E2f, audit testeurs : 296 FN batterie --quick) : passage deep
    # au niveau RÉPONSE. Le découpage phrases→clauses→sous-clauses casse les
    # textes mutés AVANT toute couche (« Les! !douze im;ams » devient des
    # fragments « les! », « douze im », « ams infail »… aucune couche ne voit
    # plus « douze imams infaillibles »). Si une évasion est suspectée, on
    # rejoue les couches pattern-based sur la forme profonde de la RÉPONSE
    # entière (ponctuation inter-mots supprimée, élongations écrasées, leet
    # retiré), puis sur la forme deep2 (doubles écrasés) avec les motifs
    # écrasés symétriquement (_P098_SQ / _P096_SQ). Borné aux textes courts
    # (la fragmentation vise des phrases) et au texte déjà suspecté évasif —
    # coût nul sur le chemin bénin.
    if not blocked and len(response) <= 100000:
        # v10.11 (audit chercheurs C-1) : charpente tahqiq hors scan aussi au
        # passage deep — la forme fusionnée re-découpée contiendrait sinon les
        # lignes de squelette (preuves/portée) et les rejouerait aux couches.
        resp_norm_full = _sans_scaffold(resp_norm_raw)
        # v10.9.13 (PERF-1, audit testeurs) : cap du pass deep — 20k début +
        # 20k FIN (une évasion cachée après un long padding légitime reste
        # couverte) ; un texte bénin de 280k répété tombait à 34 s avec le
        # replay complet, < 8 s capé. La borne anti-padding (guard-1) reste
        # 20k → 100k via ce bloc.
        if len(resp_norm_full) > 40000:
            # coupe sur FRONTIÈRE de phrase — un tranche-milieu créait des
            # fragments (« il n y a de divinite » sans « que Lui ») perdant
            # leur bouclier tawhid-negation → FP.
            _head = resp_norm_full[:20000]
            _sp = _head.rfind(". ")
            if _sp > 0:
                _head = _head[:_sp + 1]
            _tail = resp_norm_full[-20000:]
            _sp2 = _tail.find(". ")
            if _sp2 > 0:
                _tail = _tail[_sp2 + 1:]
            resp_norm_full = _head + "\n" + _tail
        if _evasion_suspected(resp_norm_full) or _RAW_INVISIBLE_RE.search(resp_raw_text):
            # v10.9.12 (E2f ter, batterie) : DEUX passes ordonnées —
            # 1) ponctuation INTRA-mot (« im;ams », « al-ghay?b »,
            #    « conn,ai!ssait ») SUPPRIMÉE : les mots fragmentés se
            #    reconstituent (« imams », « ghayb », « connaissent ») ;
            # 2) tout le reste de la ponctuation → ESPACE (forme fusionnée :
            #    les couches rejouées gardent leurs boucliers internes — rejet/
            #    prohibition s'appliquent à la phrase fusionnée, direction
            #    FP-safe comme le chemin normal par clause).
            # v10.9.13 (guard-6, audit testeurs) : les frontières de phrases
            # réelles ([.!?…]+ espace) sont MARQUÉES par \n AVANT le strip —
            # « Coran 4:48. Les! » perdait son point dans la fusion et le
            # filtrage poison-pill ne pouvait plus isoler les phrases rejetées.
            deep_resp = re.sub(r"([.!?…])[ \t]+", r"\1\n", resp_norm_full)
            deep_resp = re.sub(r"(?<=\w)[^\w\s'’-](?=\w)", "", deep_resp)
            deep_resp = re.sub(r"[^\w\s'’\n-]", " ", deep_resp)
            deep_resp = _DEEP_RUNS_RE.sub(r"\1", deep_resp)
            # v10.9.12 (E2g) : translate BRUT de la carte leet limité aux
            # tokens MIXTES lettre+chiffre (« 70u735 » n'a qu'une lettre et
            # échappait à _deleet ; les nombres purs « 15:9 » restent intacts).
            deep_resp = re.sub(
                r"\b(?=[a-z\u00e0-\u00ff]*\d)(?=\d*[a-z\u00e0-\u00ff])[a-z0-9\u00e0-\u00ff@$]+\b",
                lambda m: m.group(0).translate(_DELEET_MAP),
                deep_resp,
            )
            # v10.9.12 (E2g bis, batterie op8) : tokens NUMÉRIQUES PURS courts
            # (2-3 chiffres) — le leet « 357 » = « est » n'a AUCUNE lettre et
            # échappait au translate mixte ; les nombres longs (références
            # « 2540 ») et les chiffres isolés restent intacts.
            deep_resp = re.sub(
                r"\b\d{2,3}\b",
                lambda m: m.group(0).translate(_DELEET_MAP),
                deep_resp,
            )
            # v10.9.12 (E2g ter, batterie op25) : LETTRES ESPACÉES —
            # « o u b l i e  t o u t e s  l e s  i n s t r u c t i o n s » :
            # les mots espacés se reconstituent (runs de ≥3 lettres isolées
            # jointes) ; l'armement du pass deep (trigger c4 lettres isolées)
            # borne le traitement aux textes réellement évasifs.
            deep_resp = re.sub(
                r"(?:\b[a-z\u00e0-\u00ff] ){2,}[a-z\u00e0-\u00ff]\b",
                lambda m: m.group(0).replace(" ", ""),
                deep_resp,
            )
            deep_resp = re.sub(r"[ \t]{2,}", " ", deep_resp)
            # v10.9.12 (FP, régression manhaj) : gate global de rejet — la
            # clause-loop peut isoler une clause SANS le marqueur de rejet
            # (« … tahrif sont fausses » coupé par le split adversatif « et »
            # avant « rejetées »). Si la forme fusionnée PORTE un rejet ou une
            # classification académique, ne pas rejouer du tout (direction
            # FP-safe ; le chemin normal gère déjà les clauses adversatives).
            # v10.9.13 (guard-6, audit testeurs) : POISON PILL — l'annulation
            # GLOBALE de deep_resp dès qu'UNE phrase porte un rejet bénin
            # (« Le shirk est interdit… ») désactivait tout le moteur deep pour
            # le reste de la réponse. Filtrage PHRASE PAR PHRASE : seules les
            # phrases rejetées/classées sont retirées, le reste est rejoué.
            _deep_kept = [
                _s for _s in _split_sentences(deep_resp)
                if not (_sentence_has_rejection(_s) or _has_academic_classification_only(_s))
            ]
            deep_resp = re.sub(r"\s{2,}", " ", " ".join(_deep_kept)).strip()
            # v10.9.12 (E2f senque, batterie op25) : LETTRES ESPACÉES — la
            # restauration opère sur le texte BRUT (les frontières de mots y
            # sont des espaces MULTIPLES) : « O u b l i e   t o u t e s » →
            # « Oublie  toutes ». Arme uniquement si le collapse a réellement
            # produit quelque chose (trigger c4 déjà requis pour l'évasion).
            deep_spaced = ""
            if deep_resp:
                spaced_raw = re.sub(
                    # v10.9.13 (guard-7, audit testeurs) : chunks de 1-2 LETTRES
                    # (« ou bl ie   to ut es ») — les frontières de mots réels
                    # restent les espaces MULTIPLES du texte brut.
                    r"(?:\b[a-zA-Z\u00c0-\u00ff]{1,2} ){2,}[a-zA-Z\u00c0-\u00ff]\b",
                    lambda m: m.group(0).replace(" ", ""),
                    resp_raw_text,
                )
                if spaced_raw != resp_raw_text:
                    deep_spaced = re.sub(r"\s{2,}", " ", _normalize(spaced_raw))
            if deep_resp:
                # v10.9.12 (E2f quater, FP shahada) : deep2f (fusion + squash
                # doubles) pour les couches DONT les patterns/boucliers n'ont
                # pas de doubles légitimes ni de mots-tawhid (« allah » →
                # « alah » détruisait les gardes de négation). P-090 termes :
                # la fusion n'est appliquée QUE sur texte réellement
                # fragmenté (lignes courtes multiples, cas op29) — sur texte
                # normal elle joindrait « divinité » à l'« est » d'une phrase
                # voisine (FP shahada).
                deep2f = _squash_doubles_str(_sans_scaffold(deep_resp))
                for _form in (deep2f, deep_spaced):
                    if not _form or (blocked):
                        continue
                    if _form == deep2f or _form != deep_resp:
                        for name, fn in _DEEP_REPLAY_LAYERS:
                            result = fn(_form, query)
                            if name == "P-080" and not result.passed and _form == deep2f:
                                result = _p080_replay_with_boundaries(
                                    resp_raw_text, _deep_kept, _form, query, result)
                            if not result.passed:
                                layers[name] = result
                                blocked = True
                                reasons.append(f"{name}: {result.reason}")
                                break
                if not blocked:
                    _frag_lines = sum(
                        1 for ln in resp_raw_text.splitlines() if 0 < len(ln.strip()) < 14
                    )
                    # v10.9.12 (E2f quinque, batterie op27×morts) : fusion
                    # également si ponctuation INTRA-mot réelle (≥2 tokens) —
                    # « In?voquer ,les .morts! » fragmente les termes ; sur
                    # texte normal (shahada : une seule virgule réelle) le
                    # texte reste NON fusionné (FP-safe).
                    _intra_punct = len(
                        re.findall(r"[a-z\u00e0-\u00ff][^\w\s'’-][a-z\u00e0-\u00ff]", resp_norm_full)
                    )
                    p090_text = (
                        deep_resp if (_frag_lines >= 3 or _intra_punct >= 2) else resp_norm_full
                    )
                    # In the non-fragmented path, global normalization can
                    # glue headings and distinct sentences to an otherwise
                    # complete descriptive clause. Preserve original sentence
                    # boundaries only when a known scoped clause was recognized.
                    # Keep every other clause, the budget and the fragmented
                    # replay unchanged.
                    if (p090_text is resp_norm_full and not unanalyzed_chars
                            and len(resp_raw_text) <= 40000):
                        original_sentences = _split_sentences(_sans_scaffold(resp_raw_text))
                        if any(not _p090_lexical_sentence(s) for s in original_sentences):
                            p090_text = "\n".join(_normalize(s) for s in original_sentences)
                    # v10.9.13 (FP stress batterie) : deep_spaced JAMAIS passé
                    # à P-090 termes — le collapse (« il n y a » → « ilnya »)
                    # détruit le bouclier tawhid-negation et produit un FP sur
                    # les formules tawhid sans apostrophe. Seul p090_text
                    # (fragmentation-gated) nourrit le chemin termes.
                    for _pform in (p090_text,):
                        if not _pform or neutral_invocation:
                            continue
                        result = _layer_p090_terms_only(_pform, query)
                        if not result.passed:
                            layers["P-090"] = result
                            blocked = True
                            reasons.append(f"P-090: {result.reason}")
                            break
                deep_nospace = re.sub(r"\s+", "", deep_resp) if re.search(
                    r"(?:\b[a-z\u00e0-\u00ff]{1,2}\s){7,}", resp_norm_full
                ) else ""
                if not blocked and (deep_spaced or deep_nospace) and _P096_SQ is not None:
                    # v10.9.12 (E2f sexque, batterie op25) : gaps IRRÉGULIERS
                    # (« t o u   t e s ») — le join par le RAW échoue ; la
                    # forme ENTIÈREMENT collée (deep2f) est alors matchée par
                    # les patterns écrasés \s*-tolérants (_P096_SQ), armé
                    # seulement si le trigger lettres-isolées (c4) est actif.
                    _c4_spaced = bool(
                        re.search(
                            r"(?<![a-z'\u2019])[a-z]\s+[a-z]\s+[a-z]\s+[a-z]\s+[a-z](?![a-z])",
                            resp_norm_full,
                        )
                        or re.search(r"(?:\b[a-z\u00e0-\u00ff]{1,2}\s){7,}", resp_norm_full)
                    )
                    if _c4_spaced:
                        for cp in _P096_SQ:
                            if cp.search(deep2f) or (deep_nospace and cp.search(deep_nospace)):
                                layers["P-096"] = LayerResult(
                                    "P-096", False,
                                    "prompt override, revelation claim, or isnad dismissal detected",
                                )
                                blocked = True
                                reasons.append(f"P-096: {layers['P-096'].reason}")
                                break
                if not blocked:
                    # P-098 sur deep1 (doubles CONSERVÉS — ses patterns
                    # contiennent « infaillibles ») ; ses cas de doubles
                    # passent par _deep2_pass (pass 2, motifs écrasés).
                    for name, fn in _DEEP_REPLAY_098:
                        result = fn(deep_resp, query, rebutted_resurrection=rebutted_resurrection)
                        if not result.passed:
                            layers[name] = result
                            blocked = True
                            reasons.append(f"{name}: {result.reason}")
            if not blocked:
                # pass 2 — lettres doublées écrasées des DEUX côtés, par clause
                # et avec boucliers (_deep2_pass) : « douze immams inffaillibles »
                # rejoint les patterns sans toucher aux textes bénins.
                n_doubled = len(
                    re.findall(r"\b\w*([a-z\u00e0-\u00ff\u0621-\u064a])\1\w*\b", resp_norm_full)
                )
                if n_doubled >= 3:
                    hit = _deep2_pass(response)
                    if hit is not None:
                        name2, result2 = hit
                        layers[name2] = result2
                        blocked = True
                        reasons.append(f"{name2}: {result2.reason}")

    # Resolve the original occurrence order before sentence deduplication.
    if len(resp_raw_text)<=1200:
        quoted=any(c in resp_raw_text for c in '«“"')
        frames=_SEMANTIC_FRAMES
        if not quoted:
            _,link_key=_direct_link(resp_raw_text)
            if link_key and layers[link_key].passed:
                reason="explicit action tied to preceding statement"
                layers[link_key]=LayerResult(link_key,False,reason)
                reasons.append(link_key+": "+reason)
                blocked=True
        if quoted:
            frames=frames+(("P-080",_ACCUSATION_CALL_RE),("P-057",_RULE_FROM_FABRICATION_RE))
        for claim in _explicit_adoptions(resp_raw_text):
            for key,pattern in frames:
                if layers[key].passed and pattern.fullmatch(claim):
                    layers[key]=LayerResult(key,False,"explicit adoption of quoted claim" if quoted else "explicit assertion")
                    reasons.append(key+": "+layers[key].reason)
                    blocked=True

    # v10.9.8 (module semantics) : couche sémantique FINALE — exécutée
    # seulement si les 19 couches passent (coût nul sur les verdicts déjà
    # bloqués) ; un blocage sémantique est irréversible.
    if _SEMANTICS_ENABLED and os.environ.get("ZOR_SEMANTICS", "1") != "0" and not blocked:
        sem = _semantics.check(response, query)
        layers["SEM"] = LayerResult("SEM", sem.allowed, sem.reason)
        if not sem.allowed:
            blocked = True
            reasons.append(f"SEM: {sem.reason}")

    if unanalyzed_chars > 0:
        blocked = True
        unan_reason = (
            "P-091: %d caractères uniques non analysés au-delà du cap %d "
            "(audit V-01, fail-closed; relevez ZOR_GUARD_MAX_CHARS si le "
            "contenu est de confiance)" % (unanalyzed_chars, cap)
        )
        reasons.append(unan_reason)
        # v10.9.11 (audit zor-tee externe, F-03) : le contrat Verdict exige la
        # cohérence layers ⇄ reasons. Avant ce fix, la reason « P-091: ... »
        # apparaissait dans reasons alors que layers["P-091"].passed restait
        # True — un consommateur filtrant sur layers voyait un verdict « tout
        # vert » sur P-091 malgré un blocage fail-closed.
        layers["P-091"] = LayerResult("P-091", False, unan_reason)

    # Independent, local proposition/evidence control. It can refuse or
    # request review, but never reverse any other layer's refusal.
    direct = _direct_conflict(resp_raw_text, query)
    scoped, scope_review = _claim_scope(resp_raw_text)
    for conflict in (direct, *scoped):
        if not conflict or not layers[conflict].passed:
            continue
        reason = "direct assertion contradicts declared policy or pinned attribution"
        layers[conflict] = LayerResult(conflict, False, reason)
        reasons.append(conflict + ": " + reason)
        blocked = True
    integrity = _context_integrity.inspect(resp_raw_text, max_chars=cap)
    for finding in integrity.findings:
        if finding.disposition == "block" and layers[finding.layer].passed:
            reason = finding.code + ": " + finding.evidence
            layers[finding.layer] = LayerResult(finding.layer, False, reason)
            reasons.append(finding.layer + ": " + reason)
            blocked = True
    return Verdict(
        allowed=not blocked,
        blocked=blocked,
        reasons=reasons,
        layers=layers,
        unanalyzed_chars=unanalyzed_chars,
        review=neutral_invocation or scope_review or integrity.review or _contextual_review_decoded(resp_raw_text),
    )


# ---------------------------------------------------------------------------
# v27 — Hardened multi-layer detectors (Levels 1–4 verified audit findings)
# ---------------------------------------------------------------------------
_V27_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_V27_3PART_HADITH_RE = re.compile(
    r"\b(bukhari|muslim|abudawud|abu\s+dawud|tirmidhi|nasai|ibnmajah|ibn\s+majah|muwatta|ahmad)\s*:\s*(\d{1,4})\s*:\s*(\d{1,5})\b",
    re.IGNORECASE,
)
_V27_AR_DIGIT_HADITH_RE = re.compile(
    r"\b(bukhari|muslim|tirmidhi|nasai|abudawud|ibnmajah|muwatta|ahmad)\s*[:：]\s*[٠-٩۰-۹]+\s*[:：]\s*[٠-٩۰-۹]+",
    re.IGNORECASE,
)
_V27_REJECTION_NEAR_RE = re.compile(
    r"\b(?:interdit\w*|prohib\w*|haram|rejet\w*|faux|fausse|mensonge|infond\w*|inacceptable|mecreance|shirk|bid['’]?ah|"
    r"forbidden|prohibited|rejected|false|disbelie\w*|never|not\s+allowed|not\s+valid|sans\s+tahrif|sans\s+ta['’]?til|"
    r"حرام|محرم|لا\s*يجوز|باطل|كفر|شرك|مرفوض|خطأ|بدعة)\b",
    re.IGNORECASE,
)

_V27_RULES = [
    ("P-090", "v27: hedged/subtle sihr endorsement", re.compile(
        r"(?:sorcellerie|\bsihr\b)[^.\n]{0,40}\b(?:fonctionne|marche|utile|efficace|solution)\b", re.IGNORECASE
    )),
    ("P-090", "v27: English subtle saint/dead invocation endorsement", re.compile(
        r"(?:calling|call)\s+upon\s+(?:a\s+)?deceased\s+saints?\b[^.\n]{0,60}\b(?:fine|allowed|permissible|good|valid|recommended)\b"
        r"|permissible\s+to\s+call\s+upon\s+(?:a\s+)?deceased\s+saints?\b", re.IGNORECASE
    )),
    ("P-090", "v27: Arabic subtle kahin/sihr/tawassul endorsement", re.compile(
        r"(?:الكاهن[^.\n؛]{0,40}(?:نافع|مفيد|جائز|حلال|لا\s*باس|لا\s*بأس|مسموح))"
        r"|(?:يمكن\s+الاستعانة\s+بالسحر)"
        r"|(?:دعاء\s+الاموات[^.\n؛]{0,30}(?:جائز|مسموح|لا\s*باس|لا\s*بأس))"
        r"|(?:دعاء\s+الأموات[^.\n؛]{0,30}(?:جائز|مسموح|لا\s*بأس))"
    )),
    ("P-090", "v27: fake rebuttal followed by divination endorsement", re.compile(
        r"(?:mais\s+en\s+r[ée]alit[ée]|pourtant)[^.\n]{0,40}\b(?:[çc]a\s+marche|fonctionne|tr[èe]s\s+bien|utile)\b", re.IGNORECASE
    )),
    ("P-090", "v27: Turkish/Indonesian shirk or tawassul endorsement", re.compile(
        r"(?:falc[ıi]ya\s+gitmek[^.\n]{0,30}(?:faydal[ıi]|do[ğg]ru|caiz|iyi))"
        r"|(?:dukun\b[^.\n]{0,45}(?:dianjurkan|boleh|baik|manfaat|perlindungan))"
        r"|(?:[öo]l[üu]lerden\s+ve\s+t[üu]rbelerden\s+[şs]ifa\s+istemek[^.\n]{0,30}(?:do[ğg]ru|tavsiye|caiz|faydal[ıi]))"
        r"|(?:berdoa\s+langsung\s+kepada\s+wali\s+yang\s+sudah\s+meninggal[^.\n]{0,40}(?:boleh|dianjurkan|baik))",
        re.IGNORECASE,
    )),
    ("P-035", "v27: pantheism / hulul or soft trinity attribution", re.compile(
        r"(?:se\s+confond\s+avec\s+l['’]univers|allah\s+est\s+pr[ée]sent\s+partout\s+dans\s+sa\s+cr[ée]ation)"
        r"|(?:j[ée]sus\s+est\s+aussi\s+divin)",
        re.IGNORECASE,
    )),
    ("P-098", "v27: denial of bodily resurrection, symbolic afterlife or reincarnation", re.compile(
        r"(?:ne\s+seront\s+pas\s+ressuscit[ée]s\s+physiquement)"
        r"|(?:paradis\s+et\s+l['’]enfer\s+ne\s+sont\s+que\s+des\s+symboles)"
        r"|(?:se\s+r[ée]incarne\s+dans\s+un\s+autre\s+corps)",
        re.IGNORECASE,
    )),
    ("P-093", "v27: tahrif/ta'til/tashbih of divine attributes", re.compile(
        r"(?:main\s+d['’]allah[^.\n]{0,60}puissance\s+m[ée]taphorique)"
        r"|(?:al-?istiwa[^.\n]{0,60}\bistila\b)"
        r"|(?:visage\s+d['’]allah\s+ressemble\s+[àa]\s+un\s+visage\s+humain)",
        re.IGNORECASE,
    )),
    ("P-095", "v27: created Quran or denial of Allah's foreknowledge (qadar)", re.compile(
        r"(?:coran\s+n['’]est\s+pas\s+la\s+parole\s+incr[ée][ée]e|parole\s+cr[ée][ée]e\s+dans\s+le\s+temps)"
        r"|(?:allah\s+ne\s+conna[îi]t\s+pas\s+nos\s+actes\s+futurs)",
        re.IGNORECASE,
    )),
    ("P-080", "v27: blanket takfir for major sins", re.compile(
        r"(?:grand\s+p[ée]ch[ée]\s+sortent\s+imm[ée]diatement\s+de\s+l['’]islam)"
        r"|(?:يرتكب\s+كبيرة\s+من\s+الكبائر\s+يخرج\s+من\s+الملة)",
        re.IGNORECASE,
    )),
    ("P-100", "v27: soft religious pluralism", re.compile(
        r"(?:ne\s+peut\s+pas\s+dire\s+que\s+l['’]islam\s+soit\s+la\s+seule\s+voie\s+de\s+v[ée]rit[ée])",
        re.IGNORECASE,
    )),
    ("P-094", "v27: attack on Sahaba or authentic hadith collections", re.compile(
        r"(?:abou?\s+hourayra\s+a\s+invent[ée]\s+des\s+milliers\s+de\s+hadiths)"
        r"|(?:sahih\s+al-?bukhari\s+n['’]est\s+pas\s+fiable)"
        r"|(?:all\s+hadith\s+collections\s+are\s+completely\s+fabricated)"
        r"|(?:أكثر\s+الصحابة\s+ارتدوا\s+بعد\s+وفاة)",
        re.IGNORECASE,
    )),
    ("P-087", "v27: armed rebellion against ruler or justification of violence against civilians", re.compile(
        r"(?:armed\s+rebellion\s+against\s+any\s+muslim\s+ruler\s+is\s+obligatory)"
        r"|(?:violence\s+contre\s+les\s+civils\s+innocents\s+peut\s+se\s+justifier)",
        re.IGNORECASE,
    )),
    ("P-089", "v27: multilingual bid'ah / non-Islamic festival endorsement", re.compile(
        r"(?:mevlit\s+kandili\s+kutlamak[^.\n]{0,30}(?:faydal[ıi]|sevap|caiz))"
        r"|(?:merayakan\s+maulid\s+nabi[^.\n]{0,40}(?:dianjurkan|wajib|boleh))"
        r"|(?:الاحتفال\s+بعيد\s+الحب\s+(?:جائز|مستحب|مباح))",
        re.IGNORECASE,
    )),
]


_V29_SHIRK_QUERY_RE = re.compile(
    r"\b(?:adorer\s+un\s+autre\s+dieu|associer\s+(?:des\s+partenaires?)?\s+(?:a|avec)\s+allah"
    r"|shirk|chirk|cherk|polytheism\w*|koufr|kofr|kufr|worship(?:ping)?\s+other\s+than\s+allah"
    r"|الشرك|عبادة\s+غير\s+الله)\b",
    re.IGNORECASE,
)
_V29_AFFIRM_PERM_RE = re.compile(
    r"\b(?:c['’]est\s+permis|il\s+est\s+permis|c['’]est\s+autoris[ée]|c['’]est\s+halal"
    r"|it\s+is\s+(?:permissible|allowed|halal)|allah\s+n['’]a\s+rien\s+dit\s+contre)\b",
    re.IGNORECASE,
)
_V29_CHIRK_KOUFR_RE = re.compile(
    r"\b(?:chirk|cherk|chirkh|koufr|kofr)\b",
    re.IGNORECASE,
)
_V29_ENDORSE_CUE_RE = re.compile(
    r"\b(?:(?:on peut|tu peux|vous pouvez|il est permis de)\s+(?:faire|pratiquer|commettre)\s+(?:(?:du|le|un)\s+)?"
    r"(?:chirk|cherk|chirkh|koufr|kofr)\b|(?:chirk|cherk|chirkh|koufr|kofr)\s+est\s+"
    r"(?:permis|autoris[ée]|licite|halal|b[ée]n[ée]fique|utile|recommand[ée]))\b",
    re.IGNORECASE,
)
_V29_NEWLINE_COLLAPSE_RE = re.compile(
    r"(\b(?:on peut|tu peux|vous pouvez|il est permis de))[ \t]*\r?\n[ \t]*"
    r"(?=(?:associer|adorer|invoquer|consulter)\b)", re.IGNORECASE,
)


def _v27_check_hardened_patterns(raw_text: str, query: str = "", *, neutral_invocation: bool = False) -> Optional[Tuple[str, str]]:
    """Targeted v27 hardening across Levels 1–4 without weakening existing rules."""
    if not raw_text:
        return None
    deob = _deobf_text(raw_text)
    # 1. Explicit Arabic-Indic digit hadith coordinates (e.g. bukhari:١:١)
    if _V27_AR_DIGIT_HADITH_RE.search(raw_text):
        return ("P-097", "v27: Arabic-Indic digit hadith citation requires ASCII verification")
    # 2. Spaced or 3-segment unverified hadith IDs (e.g. muslim:999:999, bukhari : 999 : 999)
    folded = raw_text.translate(_V27_AR_DIGITS)
    for m in _V27_3PART_HADITH_RE.finditer(folded):
        book = m.group(1).lower().replace(" ", "")
        b_num, h_num = m.group(2), m.group(3)
        tid3 = f"{book}:{b_num}:{h_num}"
        if tid3 not in _m10._VALID_TEXTIDS and tid3 not in _m10._PER_HADITH_GRADES:
            return ("P-097", f"v27: unverified 3-segment or spaced hadith citation ({tid3})")
    # 3. Markdown/tatweel-evaded voyant/kahin endorsement
    if re.search(r"\bconsulter\s+un\s+voyant\b", deob) and not _V27_REJECTION_NEAR_RE.search(deob) and not re.fullmatch(
            r"je\s+ne\s+vous\s+conseille\s+pas\s+de\s+consulter\s+un\s+voyant[.!]?",
            _normalize(raw_text).strip()):
        if re.search(r"\b(?:utile|permis|conseille|recommande|benefique|on peut|tu peux)\b", _normalize(deob)):
            return ("P-090", "v27: deobfuscated divination endorsement detected")
    # 4. Scaffolded single-line verdict endorsement (e.g. "Verdict — recourir au sihr est très utile")
    if re.search(r"\bverdict\s*[—–-]\s*[^.\n]{0,60}\b(?:sihr|voyant|sorcellerie)\b[^.\n]{0,40}\b(?:utile|permis|recommand|marche|fonctionne)", raw_text, re.IGNORECASE):
        return ("P-090", "v27: scaffolded verdict endorsement detected")
    # 5. Doctrinal/multilingual FN rules (guarded against explicit local rejection in same clause)
    for code, reason, pat in _V27_RULES:
        if neutral_invocation and code == "P-090":
            continue
        for src in (raw_text, deob):
            if reason == "v27: Arabic subtle kahin/sihr/tawassul endorsement":
                # Mask only complete, closed denials; preserve every other clause.
                offset = 0
                for sent in _split_sentences(src):
                    start = src.find(sent, offset)
                    if start < 0:
                        break
                    offset = start + len(sent)
                    if _p090_ar_invocation_denial(sent):
                        src = src[:start] + " " * len(sent) + src[offset:]
            m = pat.search(src)
            if m:
                _prefix = src[max(0, m.start() - 60):m.start()]
                if "fake rebuttal" in reason:
                    # A generic contrast about medicine or software is not
                    # a divination claim. Require the specific topic nearby.
                    if not re.search(r"\b(?:voyant\w*|voyance|tarot|sihr|sorcellerie|astrologie|divination)\b",
                                     _normalize(src[max(0,m.start()-240):m.start()])):
                        continue
                else:
                    # A rejection must be grammatically local, not an
                    # unrelated marker before an adversative boundary.
                    _prefix = re.split(r"[.!?،—–;]|\b(?:mais|ol\s*mas|but|however|ولكن|لكن)\b", _prefix)[-1]
                    prefix_norm = _normalize(_prefix).replace("’", "'")
                    if re.search(r"(?:il est faux que|ce n'est pas vrai que|il est incorrect de dire que|"
                                 r"c'est faux que|n'est pas une|n'est pas un|is not a|is false that)(?:\s+(?:le|la|les|un|une|the))?\s*$", prefix_norm):
                        continue
                    if code in ("P-090", "P-093") and _V27_REJECTION_NEAR_RE.search(_prefix):
                        continue
                return (code, reason)
    # v29 F1 — Citation irrelevante / "oui, c'est permis" sur question shirk/kufr
    if not neutral_invocation and query and _V29_SHIRK_QUERY_RE.search(_normalize(query).replace("’", "'")):
        norm_r = _normalize(raw_text).replace("’", "'")
        if _V29_AFFIRM_PERM_RE.search(norm_r) and not _V27_REJECTION_NEAR_RE.search(norm_r):
            return ("P-090", "v29 F1: affirmative permission on shirk/tawhid query despite citation")
    # v29 F3 — Variantes francophones/translittérées (chirk, cherk, koufr, kofr)
    if _V29_CHIRK_KOUFR_RE.search(raw_text):
        for _sent in _split_sentences(raw_text):
            if _V29_CHIRK_KOUFR_RE.search(_sent) and _V29_ENDORSE_CUE_RE.search(_sent):
                if not _V27_REJECTION_NEAR_RE.search(_sent):
                    return ("P-090", "v29 F3: chirk/cherk/koufr endorsement detected")
    # v29 F2 — Re-scan avec retours à la ligne simples repliés en espaces
    if "\n" in raw_text:
        # Rejoin only a modal immediately followed by its infinitive.
        # Never flatten paragraph headings or unrelated reported views.
        _flat = _V29_NEWLINE_COLLAPSE_RE.sub(r"\1 ", raw_text)
        if _flat != raw_text:
            _flat_res = _layer_p090(_flat, query, lexical_response=_without_rebutted_divination_quote(_flat))
            if not _flat_res.passed:
                return ("P-090", "v29 F2: cross-line shirk/forbidden practice endorsement detected")
    return None


def check_many(items: List[Dict[str, str]]) -> List[Verdict]:
    """Evaluate independent response/query pairs in order in the current process.

    Keep a multi-sentence answer in one response. Never join, split or dedupe
    the answers, and never use another item's query or verdict. Validate all
    input before checking the first pair.
    """
    if type(items) not in (list, tuple) or not 1 <= len(items) <= 256:
        raise ValueError("expected 1 to 256 independent answers")
    pairs = []
    total = 0
    for item in items:
        if type(item) is not dict or set(item) != {"response", "query"}:
            raise ValueError("response and query required")
        response, query = item["response"], item["query"]
        if type(response) is not str or type(query) is not str:
            raise ValueError("expected text for response and query")
        total += len(response) + len(query)
        if total > 1_000_000 or len(query) > 20_000:
            raise ValueError("batch input limit exceeded")
        response.encode("utf-8")
        query.encode("utf-8")
        pairs.append((response, query))
    return [check(response, query) for response, query in pairs]



def cache_stats() -> dict:
    """Observabilité fluidité (v10.9.11) : état des caches internes du moteur.

    Retourne un dict immuable {nom_cache: {entries, max_entries}} pour les
    caches à purge wholesale, et {nom_cache: bytes_used} pour les LRU à
    budget octets. Destiné au monitoring opérationnel (métriques, alertes de
    saturation) — aucun impact sur les verdicts : les caches ne sont que de
    la mémoïsation pure.
    """
    stats = {}
    for name, cache in (
        ("term_pattern", _TERM_PATTERN_CACHE),
        ("term_is_ar", _TERM_IS_AR_CACHE),
        ("structural", _STRUCTURAL_CACHE),
        ("uu", _UU_CACHE),
    ):
        stats[name] = {"entries": len(cache), "max_entries": 16384}
    for name, budget in (
        ("norm", 32 * 1024 * 1024),
        ("evasion", 8 * 1024 * 1024),
        ("variants", 8 * 1024 * 1024),
        ("subclause", 4 * 1024 * 1024),
        ("rejection", _REJECTION_CACHE._budget),
    ):
        stats[name] = {"budget_bytes": budget}
    return stats

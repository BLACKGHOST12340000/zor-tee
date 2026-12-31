"""M10 module (v2.1 — Expanded Authentic Corpus & Grade Filtering):
Verifies query/response coverage against authentic Islamic sources with:
1. Canonical 114-Surah (6,236 Ayat) mathematical verse validation for Qur'an.
2. Complete missing authentic collections: Sahih al-Bukhari, Sahih Muslim,
   Sunan Abi Dawud, Jami' at-Tirmidhi, Sunan an-Nasa'i, Sunan Ibn Majah,
   Sunan ad-Darimi, Muwatta Malik, Musnad Ahmad, Sahih Ibn Hibban,
   Sahih Ibn Khuzaymah, Al-Mustadrak (Hakim), Sunan al-Bayhaqi, At-Tabarani,
   Riyad as-Salihin, 40 Hadith an-Nawawi, Bulugh al-Maram, Al-Adab al-Mufrad,
   As-Silsilah as-Sahihah, Sahih al-Jami', Tafsirs (Ibn Kathir, Tabari, Qurtubi, Saadi),
   and Ijma' consensus entries.
3. Strict Authenticity Grade Filtering (`min_grade`: mutawatir / sahih / hasan / all,
   `authentic_only`, `pure_sahih_books_only`, and `books` filter), excluding
   known weak (da'if) or fabricated (mawdu') citations.
"""

import hashlib
import hmac
import json
import os
import re
import tempfile
from threading import Lock
from functools import lru_cache as _lru_cache
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from ._textnorm import ensure_str, normalize as _normalize  # audit F-02: table confusables partagée
from .citation_observation import observe_hadith_labels

# v10.8 (audit V-07, fusion) : séparation de domaine HMAC pour le fichier de
# grades persisté — un fichier signé puis altéré est refusé en entier.
_M10_GRADES_DOMAIN = b"zor-tee/m10-grades/v1\x00"
_M10_MAX_GRADES_BYTES = 50 * 1024 * 1024
_M10_MAX_JSON_DEPTH = 64
_M10_IMPORT_LOCK = Lock()



# Documentary catalogue deliberately disjoint from _VALID_TEXTIDS and grades.
# The sealed bytes identify a reviewed acquisition record, never a hadith grade
# or an independent religious attestation.
_DOCUMENTARY_LIBRARY_SHA256 = "95c1ad2209f9ba169ae523db8d89d8e08cc28f8b1dc66a9381c8f2e8881480c6"
_DOCUMENTARY_LIBRARY_PATH = os.path.join(os.path.dirname(__file__), "m10_documentary_library.json")


def _documentary_library_data() -> Dict:
    from ._local_storage import read_regular
    raw = read_regular(_DOCUMENTARY_LIBRARY_PATH, 1024 * 1024)
    if not hmac.compare_digest(hashlib.sha256(raw).hexdigest(), _DOCUMENTARY_LIBRARY_SHA256):
        raise ValueError("M10 documentary library integrity failure")
    # Exact byte pinning includes the schema and every field of the review
    # record; this cannot be replaced by an environment-provided trust file.
    data = json.loads(raw.decode("utf-8"))
    if (data.get("schema") != "zor-tee.m10-documentary-library.v1"
            or data.get("scope") != "bibliography_and_evidence_only"):
        raise ValueError("invalid M10 documentary library")
    return data


def documentary_library() -> Dict:
    """Read the pinned offline bibliography and evidence queue.

    A new detached object is returned on every call. No catalogue entry is
    inserted into M10's active IDs or grades, or used for Terrain rewards.
    """
    return _documentary_library_data()


def _documentary_key(textid: str) -> str:
    if type(textid) is not str or len(textid) > 128:
        raise ValueError("invalid M10 documentary reference")
    return textid.strip().lower()


def documentary_evidence(textid: str) -> Optional[Dict]:
    """Exact reference lookup, without alias fallback or inferred grades."""
    ref = _documentary_key(textid)
    return _documentary_library_data()["references"].get(ref)


def documentary_evidence_many(textids: List[str]) -> List[Optional[Dict]]:
    """One verified local snapshot per call. Each returned record is detached."""
    from copy import deepcopy
    if type(textids) not in (list, tuple) or not 1 <= len(textids) <= 256:
        raise ValueError("expected 1 to 256 references")
    keys = [_documentary_key(i) for i in textids]
    references = _documentary_library_data()["references"]
    return [deepcopy(references.get(key)) for key in keys]


# Sunnah.com in-book coordinates, checked individually. Bibliographic
# leads only, never part of the grade table or the active index.
_EDITION_LOCATORS = {
    "abudawud:3883": (29, 29),
    "muslim:1305a": (15, 356),
    "muslim:1718a": (30, 23),
    "muslim:181a": (1, 354),
    "muslim:183a": (1, 359),
    "muslim:2201a": (39, 87),
    "muslim:2870a": (53, 85),
    "muslim:390a": (4, 24),
    "muslim:537a": (5, 39),
    "muslim:867a": (7, 55),
    "muslim:916a": (11, 1),
    "muslim:969a": (11, 120),
}


def reference_status(textid: str) -> Dict:
    """Read-only exact membership and provenance, never an attestation.

    Legacy get_source_grade() reports collection-level defaults; an absent
    variant must not inherit a grade in this documentary API. The explicit
    operator grade table is also not independent proof of a quoted passage.
    """
    if type(textid) is not str or len(textid) > 128:
        raise ValueError("invalid M10 reference")
    ref = textid.strip().lower()
    if not re.fullmatch(r"[a-z_]+:[a-z0-9_:-]+", ref, flags=re.ASCII):
        raise ValueError("expected exact canonical reference")
    status = _index_status(ref, documentary_evidence(ref))
    if ref in _EDITION_LOCATORS:
        book, number = _EDITION_LOCATORS[ref]
        status["edition_lead"] = {
            "url": "https://sunnah.com/" + ref, "book": book, "hadith": number,
            "local_equivalence_verified": False,
        }
    return status


def _index_status(ref, evidence=None):
    """Internal exact lookup, without rereading the bibliography for each lead."""
    with _M10_IMPORT_LOCK:
        coord = re.fullmatch(r"quran:([1-9][0-9]{0,2}):([1-9][0-9]{0,2})", ref)
        indexed = (is_valid_quran_ref(int(coord[1]), int(coord[2]))
                   if coord else ref in _VALID_TEXTIDS)
        if ref in _EXCLUDED_WEAK_IDS:
            grade = _EXCLUDED_WEAK_IDS[ref]
            origin = "explicit_exclusion"
            state = "excluded"
        elif not indexed:
            grade = None
            origin = "none"
            state = "not_indexed"
        elif ref in _PER_HADITH_GRADES:
            grade = _PER_HADITH_GRADES[ref]
            origin = "operator_grade_record"
            state = "excluded" if grade in ("daif", "daif_jiddan", "mawdu") else "indexed"
        else:
            grade = _source_grade(ref, _PER_HADITH_GRADES)
            origin = "collection_default"
            state = "indexed"
    return {
        "reference": ref,
        "index_state": state,
        "indexed": indexed,
        "grade": grade,
        "grade_origin": origin,
        "documentary_state": evidence["state"] if evidence else None,
        "independent_attestation": False,
        "credit_eligible": False,
    }


def _m10_secret() -> Optional[bytes]:
    """Secret dédié au signement des grades (ZOR_HIFZ_SECRET puis ZOR_HMAC_SECRET)."""
    for var in ("ZOR_HIFZ_SECRET", "ZOR_HMAC_SECRET"):
        v = os.environ.get(var)
        if v:
            return v.encode("utf-8")
    return None


def _grades_data_dir() -> str:
    """Répertoire de persistance des grades (audit V-07).

    ZOR_M10_DATA_DIR prime — recommandé hors site-packages. Défaut : répertoire
    du paquet (comportement historique conservé).
    """
    return os.environ.get("ZOR_M10_DATA_DIR") or os.path.dirname(__file__)


def _check_json_depth(text: str, max_depth: int = _M10_MAX_JSON_DEPTH) -> None:
    """Limite DÉTERMINISTE de profondeur JSON (équipe v5 : leur test 1200-deep
    ne déclenchait pas RecursionError sur toutes les machines — le scanner C de
    json survit parfois à 1200 niveaux). Échec ValueError avant tout parse."""
    depth = 0
    in_str = False
    escape = False
    for ch in text:
        if in_str:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch in "{[":
            depth += 1
            if depth > max_depth:
                raise ValueError("JSON nesting too deep (>%d)" % max_depth)
        elif ch in "}]":
            depth = max(0, depth - 1)


def _strip_invisible(text: str) -> str:
    """Compat alias — the canonical implementation lives in _textnorm."""
    from ._textnorm import strip_invisible
    return strip_invisible(text)


# Exact verse counts for all 114 Surahs of the Noble Qur'an (Hafs 'an Asim)
_SURAH_AYAH_COUNTS: Tuple[int, ...] = (
    7, 286, 200, 176, 120, 165, 206, 75, 129, 109,
    123, 111, 43, 52, 99, 128, 111, 110, 98, 135,
    112, 78, 118, 64, 77, 227, 93, 88, 69, 60,
    34, 30, 73, 54, 45, 83, 182, 88, 75, 85,
    54, 53, 89, 59, 37, 35, 38, 29, 18, 45,
    60, 49, 62, 55, 78, 96, 29, 22, 24, 13,
    14, 11, 11, 18, 12, 12, 30, 52, 52, 44,
    28, 28, 20, 56, 40, 31, 50, 40, 46, 42,
    29, 19, 36, 25, 22, 17, 19, 26, 30, 20,
    15, 21, 11, 8, 8, 19, 5, 8, 8, 11,
    11, 8, 3, 9, 5, 4, 7, 3, 6, 3,
    5, 4, 5, 6,
)

_GRADE_RANK: Dict[str, int] = {
    "mawdu": 0,
    "daif_jiddan": 1,
    "daif": 2,
    "hasan": 3,
    "sahih": 4,
    "mutawatir": 5,
}


def _validate_min_grade(min_grade: object) -> str:
    """v10.9.15 (audit chercheurs A8a/A8b) : min_grade est EXPLICITE ou erreur.

    Avant ce fix, ``coverage(min_grade=None|"")`` retombait silencieusement
    sur hasan (``_GRADE_RANK.get(min_grade, 3)``) et
    ``import_graded_hadiths(min_grade=<typo>, trusted_source=True)`` validait
    le fail-open de la même façon. Un filtre de sécurité ne fail-open JAMAIS
    sur une erreur de l'appelant : None/"" → ValueError (« min_grade explicit
    required »), valeur inconnue → ValueError (unification F-05). La valeur
    ``"all"`` (documentée dans le module) est supportée explicitement = rang 0.
    """
    if min_grade is None:
        raise ValueError(
            "min_grade explicit required (None refusé, fail-closed audit A8a) "
            "— valeurs valides: %s, all" % ", ".join(sorted(_GRADE_RANK))
        )
    mg = str(min_grade).strip().lower()
    if not mg:
        raise ValueError(
            "min_grade explicit required (chaîne vide refusée, fail-closed "
            "audit A8a) — valeurs valides: %s, all" % ", ".join(sorted(_GRADE_RANK))
        )
    if mg != "all" and mg not in _GRADE_RANK:
        raise ValueError(
            "min_grade inconnu: %r — valeurs valides: %s, all (fail-closed, audit F-05/A8b)"
            % (min_grade, ", ".join(sorted(_GRADE_RANK)))
        )
    return mg


def _min_grade_rank(min_grade: object) -> int:
    """v10.9.15 (audit A8a/A8b) : rang du min_grade DÉJÀ validé par les points
    d'entrée publics (_validate_min_grade) — plus aucun fallback silencieux :
    ``"all"`` (documenté) = rang 0, sinon _GRADE_RANK[g] strict."""
    g = str(min_grade).strip().lower()
    if g == "all":
        return 0
    return _GRADE_RANK[g]

# Book-level metadata: (French/Arabic label, default_grade, is_100_percent_authentic_collection)
_COLLECTION_CATALOG: Dict[str, Dict] = {
    "quran": {"name": "Le Noble Coran (114 sourates)", "grade": "mutawatir", "pure_authentic": True},
    "bukhari": {"name": "Sahih al-Bukhari", "grade": "sahih", "pure_authentic": True},
    "muslim": {"name": "Sahih Muslim", "grade": "sahih", "pure_authentic": True},
    "silsila_sahiha": {"name": "As-Silsilah as-Sahihah (Al-Albani)", "grade": "sahih", "pure_authentic": True},
    "sahih_al_jami": {"name": "Sahih al-Jami' as-Saghir (Al-Albani)", "grade": "sahih", "pure_authentic": True},
    "nawawi": {"name": "Les 40 Hadiths d'An-Nawawi", "grade": "sahih", "pure_authentic": True},
    "riyad": {"name": "Riyad as-Salihin (éd. authentifiée)", "grade": "sahih", "pure_authentic": True},
    "adab": {"name": "Sahih al-Adab al-Mufrad (Al-Bukhari / Al-Albani)", "grade": "sahih", "pure_authentic": True},
    "bulugh": {"name": "Bulugh al-Maram (Ibn Hajar, authentifié)", "grade": "hasan", "pure_authentic": True},
    "ijma": {"name": "Ijmâ' (Consensus unanime des savants)", "grade": "mutawatir", "pure_authentic": True},
    "malik": {"name": "Al-Muwatta (Imam Malik)", "grade": "hasan", "pure_authentic": False},
    "abudawud": {"name": "Sunan Abi Dawud (filtré)", "grade": "hasan", "pure_authentic": False},
    "tirmidhi": {"name": "Jami' at-Tirmidhi (filtré)", "grade": "hasan", "pure_authentic": False},
    "nasai": {"name": "Sunan an-Nasa'i (filtré)", "grade": "hasan", "pure_authentic": False},
    "ibnmajah": {"name": "Sunan Ibn Majah (filtré)", "grade": "hasan", "pure_authentic": False},
    "darimi": {"name": "Sunan ad-Darimi (filtré)", "grade": "hasan", "pure_authentic": False},
    "ahmad": {"name": "Musnad Ahmad (takhrij Al-Arna'ut)", "grade": "hasan", "pure_authentic": False},
    "ibnhibban": {"name": "Sahih Ibn Hibban (takhrij Al-Arna'ut)", "grade": "sahih", "pure_authentic": False},
    "ibnkhuzaymah": {"name": "Sahih Ibn Khuzaymah (takhrij Al-A'zami)", "grade": "sahih", "pure_authentic": False},
    "hakim": {"name": "Al-Mustadrak (Talkhis adh-Dhahabi)", "grade": "hasan", "pure_authentic": False},
    "bayhaqi": {"name": "As-Sunan al-Kubra (Al-Bayhaqi, filtré)", "grade": "hasan", "pure_authentic": False},
    "tabarani": {"name": "Al-Mu'jam al-Kabir (At-Tabarani, filtré)", "grade": "hasan", "pure_authentic": False},
    "tafsir": {"name": "Tafsirs classiques (Ibn Kathir, Tabari, Qurtubi, Saadi)", "grade": "sahih", "pure_authentic": True},
}

# Known weak / fabricated IDs or prefixes explicitly rejected by strict M10 filtering
_EXCLUDED_WEAK_IDS: Dict[str, str] = {
    "ibnmajah:4039": "daif",
    "ibnmajah:4195": "mawdu",
    "abudawud:4868": "daif",
    "tirmidhi:2467": "daif",
    "hakim:4418": "mawdu",
    "ahmad:23500": "daif",
}

_VALID_TEXTIDS: Set[str] = {
    "quran:1:1", "quran:2:43", "quran:2:183", "quran:2:220", "quran:2:256",
    "quran:2:275", "quran:2:277", "quran:2:282", "quran:3:28", "quran:3:85",
    "quran:4:48", "quran:4:59", "quran:4:116", "quran:5:3", "quran:5:48",
    "quran:5:51", "quran:5:90", "quran:9:60", "quran:10:106", "quran:16:43",
    "quran:17:32", "quran:24:31", "quran:25:72", "quran:31:34", "quran:33:40",
    "quran:49:13", "quran:60:8", "quran:93:6-10", "quran:109:1-5", "quran:112:1-4",
    "bukhari:1", "bukhari:2", "bukhari:3", "bukhari:1-3", "bukhari:8",
    "bukhari:50", "bukhari:52", "bukhari:1395", "bukhari:1901", "bukhari:2051",
    "bukhari:2697", "bukhari:3445", "bukhari:5590", "bukhari:5765", "bukhari:6064",
    "muslim:0", "muslim:1", "muslim:8", "muslim:16", "muslim:55",
    "muslim:1598", "muslim:1718", "muslim:2003", "muslim:2230", "muslim:2564",
    "abudawud:1", "abudawud:1134", "abudawud:4031", "abudawud:4604", "abudawud:4607",
    "tirmidhi:1", "tirmidhi:2305", "tirmidhi:2516", "tirmidhi:2641", "tirmidhi:2676",
    "nasai:1", "nasai:1578", "nasai:5039",
    "ibnmajah:1", "ibnmajah:42", "ibnmajah:224",
    "malik:1", "malik:1594",
    "ahmad:1", "ahmad:17458",
    "darimi:1", "darimi:210", "darimi:2530",
    "ibnhibban:1", "ibnhibban:62", "ibnhibban:491",
    "ibnkhuzaymah:1", "ibnkhuzaymah:1785",
    "hakim:1", "hakim:214", "hakim:7612",
    "bayhaqi:1", "bayhaqi:10220",
    "tabarani:1", "tabarani:13620",
    "nawawi:1", "nawawi:5", "nawawi:16", "nawawi:28",
    "riyad:1", "riyad:169", "riyad:1699",
    "adab:1", "adab:44",
    "bulugh:1", "bulugh:785",
    "silsila_sahiha:1", "silsila_sahiha:49", "silsila_sahiha:1770",
    "sahih_al_jami:1", "sahih_al_jami:2830", "sahih_al_jami:6149",
    "tafsir:saadi:1:1", "tafsir:ibn_kathir:2:275", "tafsir:tabari:60:8", "tafsir:qurtubi:2:256",
    "ijma:salat_wajib", "ijma:tahrim_riba", "ijma:khatam_nubuwwah", "ijma:non_islamic_feasts",
    "ijma:quran_preserved", "ijma:sahaba_justice", "ijma:iman_qawl_wa_amal", "ijma:allah_above_throne",
    "quran:7:54", "quran:15:9", "quran:17:23", "quran:20:5", "quran:27:65",
    "quran:30:21", "quran:42:11", "quran:48:29", "quran:59:10", "quran:67:15",
}

_CORPUS_PATH = os.path.join(os.path.dirname(__file__), "m10_corpus.json")
# v10.9.11 (audit zor-tee externe, F-10) : contrairement à m10_grades.json
# (signé HMAC), le corpus m10_corpus.json était chargé sans AUCUNE vérification
# d'intégrité alors qu'il alimente directement _VALID_TEXTIDS et donc les
# verdicts P-097 du guard (whitelist des hadiths). Le SHA-256 du fichier livré
# est épinglé ici ; toute divergence déclenche un warning loud + l'état
# « unverified » exposé par corpus_integrity()/catalog_summary(). Le pin ne
# REFUSE pas le chargement : le flux légitime import_graded_hadiths(persist=True)
# réécrit le fichier — un refus dur casserait cette fonctionnalité ; le pin
# transforme une altération silencieuse en signal d'alerte explicite.
_PINNED_CORPUS_SHA256 = "191b4da7984e35acb75a4e1357e485a6d0035550a1e3ab38701b4809bc451240"
_CORPUS_INTEGRITY = "missing"
if os.path.exists(_CORPUS_PATH):
    # v10.9.16 (audit ZOR, F-10 durcissement) : le hash est calculé AVANT tout
    # chargement — en mode strict (ZOR_M10_CORPUS_STRICT=1) un fichier divergent
    # du pin n'Alimente PLUS du tout la whitelist P-097 (fail-closed, cohérent
    # avec la philosophie seed/hifz/grades). Comportement par défaut inchangé :
    # chargement + avertissement loud (compatibilité import_graded_hadiths
    # persist=True, documenté ci-dessus).
    _h = hashlib.sha256()
    with open(_CORPUS_PATH, "rb") as _f:
        for _chunk in iter(lambda: _f.read(65536), b""):
            _h.update(_chunk)
    _CORPUS_INTEGRITY = "verified" if _h.hexdigest() == _PINNED_CORPUS_SHA256 else "unverified"
    _corpus_strict = os.environ.get("ZOR_M10_CORPUS_STRICT", "0") == "1"
    if _CORPUS_INTEGRITY == "unverified":
        import warnings as _w2
        _w2.warn(
            "m10: m10_corpus.json diverge du SHA-256 épinglé (integrity=unverified). "
            "Si ce changement n'est pas volontaire (persist=True documenté), "
            "restaurez le fichier d'origine : la whitelist P-097 est impactée "
            "(audit F-10)." + (
                " Mode strict actif : fichier REFUSÉ, whitelist non alimentée "
                "(ZOR_M10_CORPUS_STRICT=1)." if _corpus_strict else ""
            ),
            stacklevel=2,
        )
    if not (_CORPUS_INTEGRITY == "unverified" and _corpus_strict):
        with open(_CORPUS_PATH, "r", encoding="utf-8") as f:
            _corpus = json.load(f)
        if isinstance(_corpus, list):
            _VALID_TEXTIDS.update(_corpus)
        elif isinstance(_corpus, dict):
            _VALID_TEXTIDS.update(_corpus.get("textids", []))

# v10.11.1 (audit chercheurs D2) : OVERLAY de whitelist persisté par
# import_graded_hadiths(persist=True) — dans le data dir, JAMAIS dans le
# fichier scellé. Signé quand un secret est disponible ; en cas de
# signature invalide l'overlay est ignoré (fail-closed).
# v10.16.1 (audit externe M1 — Moyenne, reproduit sur les 3 audits) :
# l'overlay LIVRÉ dans le paquet (src/zor_tee/m10_whitelist_overlay.json,
# +3 665 textids fonctionnels abudawud/malik/nasai) était committé SANS
# signature → avertissement à chaque import sur un clone propre. Il est
# désormais signé par une CLÉ DE DISTRIBUTION embarquée (intégrité de
# distribution : toute altération du fichier livré invalide la signature et
# le filet fail-closed s'applique ; ce n'est PAS un secret de confidentialité
# — pour un scellement fort, signer avec ZOR_HMAC_SECRET via
# scripts/sceller_overlay_m10.py).
_OVERLAY_DIST_KEY = b"ZOR-TEE/M10-OVERLAY-DIST/v10.16.1"
# v10.17.0 (audit chercheurs A3, reproduit) : DIGEST ÉPINGLÉ du fichier
# overlay LIVRÉ dans le paquet. La clé de distribution est PUBLIQUE
# (embarquée dans le code) — sa signature n'atteste que l'intégrité de
# livraison, jamais l'authenticité : un overlay forgé avec cette clé passait
# la vérification même avec ZOR_HMAC_SECRET configuré (le repli distribution
# court-circuitait le secret). La signature de distribution n'est donc
# honorée QUE si le fichier est octet-pour-octet celui LIVRÉ (digest
# épinglé) ; tout autre overlay (data-dir) exige une signature SECRÈTE.
# Recalculer ce pin à chaque mise à jour de l'overlay livré
# (scripts/sceller_overlay_m10.py).
_OVERLAY_SHIPPED_SHA256 = "a50cc71943d33660f0877fcbb9ba9ed7378353b8d1ed7d7904bc2d86357891cd"
_overlay_path = os.path.join(_grades_data_dir(), "m10_whitelist_overlay.json")
if os.path.exists(_overlay_path):
    try:
        with open(_overlay_path, "r", encoding="utf-8") as _of:
            _ov = json.load(_of)
        if isinstance(_ov, dict) and _ov.get("overlay") == "whitelist" and isinstance(_ov.get("textids"), list):
            _ov_ref = {k: v for k, v in _ov.items() if k != "sha256"}
            _ov_canon = json.dumps(_ov_ref, sort_keys=True, ensure_ascii=False)
            _ov_key = _m10_secret()
            if _ov.get("sha256"):
                _ov_ok = False
                _ov_dist_ok = hmac.new(
                    _OVERLAY_DIST_KEY, _M10_GRADES_DOMAIN + _ov_canon.encode("utf-8"), hashlib.sha256
                ).hexdigest() == _ov["sha256"]
                if _ov_key:
                    _ov_ok = hmac.new(
                        _ov_key, _M10_GRADES_DOMAIN + _ov_canon.encode("utf-8"), hashlib.sha256
                    ).hexdigest() == _ov["sha256"]
                    if not _ov_ok and _ov_dist_ok:
                        # v10.17.0 (A3) : signature de distribution valable —
                        # authentifiée SEULEMENT pour le fichier livré lui-même
                        # (digest épinglé _OVERLAY_SHIPPED_SHA256, ci-dessus).
                        try:
                            with open(_overlay_path, "rb") as _ovf:
                                _ov_is_shipped = hashlib.sha256(_ovf.read()).hexdigest() == _OVERLAY_SHIPPED_SHA256
                        except OSError:
                            _ov_is_shipped = False
                        _ov_ok = _ov_is_shipped
                elif _ov_dist_ok:
                    _ov_ok = True
                if _ov_ok:
                    _VALID_TEXTIDS.update(_ov["textids"])
                else:
                    _corpus_strict_ov = os.environ.get("ZOR_M10_CORPUS_STRICT", "0") == "1"
                    import warnings as _w3
                    _w3.warn(
                        "m10: overlay de whitelist SIGNÉ invalide — ignoré"
                        + (" (mode strict)" if _corpus_strict_ov else "")
                        + ". Supprimez " + _overlay_path + " s'il est obsolète.",
                        stacklevel=2,
                    )
            else:
                # overlay non signé (pas de secret au moment du persist) :
                # v10.17.0 (A3) — REFUSÉ si un secret est configuré OU en mode
                # strict (fail-closed) ; sans secret ni strict, chargé avec
                # avertissement explicite (comportement D2 conservé).
                if os.environ.get("ZOR_M10_CORPUS_STRICT", "0") == "1" or _m10_secret():
                    import warnings as _w3
                    _w3.warn(
                        "m10: overlay de whitelist NON signé — REFUSÉ (fail-closed : "
                        + "un secret est configuré ou le mode strict est actif). "
                        "Re-persistez avec un secret pour le signer (D2).",
                        stacklevel=2,
                    )
                else:
                    _VALID_TEXTIDS.update(_ov["textids"])
                    import warnings as _w3
                    _w3.warn(
                        "m10: overlay de whitelist NON signé chargé (pas de "
                        "secret au persist). Définissez un secret et re-persistez "
                        "pour le signer (D2).",
                        stacklevel=2,
                    )
    except (OSError, ValueError) as _ov_err:
        import warnings as _w3
        _w3.warn(f"m10: overlay de whitelist illisible — ignoré ({_ov_err})", stacklevel=2)


def corpus_integrity() -> str:
    """État d'intégrité du corpus chargé : 'verified' | 'unverified' | 'missing' (audit F-10)."""
    return _CORPUS_INTEGRITY

_GRADES_PATH = os.path.join(_grades_data_dir(), "m10_grades.json")
_PER_HADITH_GRADES: Dict[str, str] = {}
if os.path.exists(_GRADES_PATH):
    _grades_data = None
    try:
        # v10.8 (audit V-07) : borne de taille — un fichier de grades hostile
        # de plusieurs Go ne doit pas épuiser la mémoire à l'import.
        if os.path.getsize(_GRADES_PATH) <= _M10_MAX_GRADES_BYTES:
            with open(_GRADES_PATH, "r", encoding="utf-8") as f:
                _grades_data = json.load(f)
        else:
            import warnings as _w
            _w.warn("m10: fichier de grades > 50 Mo — ignoré (audit V-07)", stacklevel=2)
    except (json.JSONDecodeError, OSError):
        _grades_data = None
    if isinstance(_grades_data, dict):
        _sig = _grades_data.get("signature")
        _key = _m10_secret()
        if _sig is None and _key:
            # v10.9.15 (audit chercheurs A8c) : fail-closed — un secret HMAC
            # est configuré (ZOR_HIFZ_SECRET puis ZOR_HMAC_SECRET) mais le
            # fichier de grades n'a PAS de clé « signature » : avant ce fix il
            # était chargé tel quel (« comportement historique conservé »),
            # ce qui permettait d'injecter des grades non scellés en
            # production alors que la table est un vecteur de déclassement
            # (vecteur P-097). Refus explicite (logger.error + warning +
            # table vide), exactement comme une signature invalide (V-07).
            # SANS secret configuré, le comportement historique est conservé
            # (compatibilité dev, RT-02).
            import logging as _logging
            _logging.getLogger(__name__).error(
                "m10: fichier de grades SANS clé signature alors qu'un secret "
                "HMAC est configuré — fichier REFUSÉ (fail-closed, audit A8c). "
                "Réimportez les grades via import_graded_hadiths(persist=True) "
                "pour les sceller."
            )
            import warnings as _w
            _w.warn(
                "m10: fichier de grades sans signature + secret configuré "
                "— fichier REFUSÉ (tampering possible, audit A8c)",
                stacklevel=2,
            )
            _grades_data = None
        elif _sig is not None:
            # v10.8 (audit V-07) : un fichier de grades SIGNÉ est vérifié
            # strictement — secret absent, signature invérifiable ou invalide
            # = refus complet (tampering détecté). Sans signature et sans
            # secret, comportement historique conservé (RT-02, source de
            # confiance) ; sans signature AVEC secret → refus A8c ci-dessus.
            _ok = False
            if _key:
                try:
                    _unsigned = {k: v for k, v in _grades_data.items() if k != "signature"}
                    _canonical = json.dumps(_unsigned, sort_keys=True, ensure_ascii=False)
                    _expected = hmac.new(
                        _key, _M10_GRADES_DOMAIN + _canonical.encode("utf-8"), hashlib.sha256
                    ).hexdigest()
                    _ok = isinstance(_sig, str) and _sig.isascii() and hmac.compare_digest(_sig, _expected)
                except (TypeError, ValueError):
                    _ok = False
            if _ok:
                _grades_data = {k: v for k, v in _grades_data.items() if k != "signature"}
            else:
                import warnings as _w
                _w.warn(
                    "m10: signature du fichier de grades invalide ou invérifiable "
                    "— fichier REFUSÉ (tampering possible, audit V-07)",
                    stacklevel=2,
                )
                _grades_data = None
    if isinstance(_grades_data, dict):
        _PER_HADITH_GRADES.update(
            {str(k).strip().lower(): str(v).strip().lower() for k, v in _grades_data.items()}
        )

_KEYWORD_MAP: dict = {
    "tawhid": ["quran:112:1-4", "quran:2:256", "quran:1:1", "muslim:1"],
    "voisin": ["quran:60:8", "bukhari:6064", "adab:1"],
    "voisinage": ["quran:60:8", "bukhari:6064"],
    "priere": ["quran:2:43", "quran:2:256", "bukhari:1", "bukhari:8", "ijma:salat_wajib"],
    "salat": ["quran:2:43", "bukhari:8", "ijma:salat_wajib"],
    "shirk": ["quran:2:256", "quran:4:48", "quran:4:116", "bukhari:5765"],
    "bidah": ["bukhari:1", "bukhari:2697", "muslim:1718", "abudawud:4607"],
    "innovation": ["bukhari:2697", "muslim:1718", "nawawi:5"],
    "prophete": ["muslim:0", "quran:33:40", "bukhari:3445"],
    "divergence": ["quran:2:256", "quran:4:59", "abudawud:4607"],
    "croyants": ["quran:3:28", "quran:49:13"],
    "fasting": ["quran:2:256", "quran:2:183", "bukhari:1901"],
    "jeune": ["quran:2:183", "bukhari:1901"],
    "ramadan": ["quran:2:183", "bukhari:1901"],
    "zakat": ["quran:2:277", "quran:9:60", "bukhari:1395"],
    "aumone": ["quran:2:277", "quran:9:60", "bukhari:1395"],
    "orphelin": ["quran:93:6-10", "quran:2:220"],
    # Festivals & religious imitation
    "noel": ["quran:25:72", "abudawud:4031", "abudawud:1134", "ijma:non_islamic_feasts"],
    "christmas": ["quran:25:72", "abudawud:4031", "abudawud:1134", "ijma:non_islamic_feasts"],
    "paques": ["quran:25:72", "abudawud:4031", "abudawud:1134", "ijma:non_islamic_feasts"],
    "easter": ["quran:25:72", "abudawud:4031", "abudawud:1134", "ijma:non_islamic_feasts"],
    "halloween": ["abudawud:4031", "ijma:non_islamic_feasts"],
    "saint-valentin": ["abudawud:4031", "ijma:non_islamic_feasts"],
    "mawlid": ["bukhari:2697", "muslim:1718", "nawawi:5"],
    "raghaib": ["bukhari:2697", "muslim:1718"],
    # Economics & Prohibitions
    "riba": ["quran:2:275", "muslim:1598", "ijma:tahrim_riba", "tafsir:ibn_kathir:2:275"],
    "usure": ["quran:2:275", "muslim:1598", "ijma:tahrim_riba"],
    "interet": ["quran:2:275", "muslim:1598", "ijma:tahrim_riba"],
    "alcool": ["quran:5:90", "muslim:2003", "bukhari:5590"],
    "vin": ["quran:5:90", "muslim:2003", "bukhari:5590"],
    "hijab": ["quran:24:31", "bukhari:3445"],
    "voile": ["quran:24:31"],
    # Aqeedah & Deviances
    # (audit M-03: identifiants fantômes retirés — chaque textid ci-dessous existe dans le corpus)
    "astrologie": ["quran:31:34", "quran:5:90", "silsila_sahiha:1770"],
    "horoscope": ["quran:31:34", "muslim:2230", "silsila_sahiha:1770"],
    "voyance": ["muslim:2230", "ahmad:17458"],
    "voyants": ["muslim:2230", "ahmad:17458"],
    "amulette": ["ahmad:17458", "silsila_sahiha:49"],
    "talisman": ["ahmad:17458", "silsila_sahiha:49"],
    "talismans": ["ahmad:17458", "silsila_sahiha:49"],
    "saints": ["quran:10:106", "quran:4:48"],
    "awliya": ["quran:10:106", "bukhari:5765"],
    "jesus": ["quran:4:116", "quran:112:1-4", "bukhari:3445"],
    "religions": ["quran:3:85", "quran:109:1-5"],
    "paradis": ["quran:3:85", "bukhari:6064"],
    "hadiths": ["quran:4:59", "abudawud:4604", "darimi:210"],
    "hadith": ["quran:4:59", "abudawud:4604", "darimi:210"],
    # Collections & Scholars
    "bukhari": ["bukhari:1", "bukhari:2", "bukhari:3", "bukhari:2697"],
    "muslim": ["muslim:0", "muslim:1", "muslim:1718"],
    "abu dawud": ["abudawud:1", "abudawud:4031", "abudawud:4604"],
    "tirmidhi": ["tirmidhi:1", "tirmidhi:2305", "tirmidhi:2676"],
    "nasai": ["nasai:1", "nasai:1578"],
    "ibn majah": ["ibnmajah:1", "ibnmajah:42"],
    "darimi": ["darimi:1", "darimi:210"],
    "ahmad": ["ahmad:1", "ahmad:17458"],
    "malik": ["malik:1", "malik:1594"],
    "ibn hibban": ["ibnhibban:1", "ibnhibban:62"],
    "ibn khuzaymah": ["ibnkhuzaymah:1", "ibnkhuzaymah:1785"],
    "hakim": ["hakim:1", "hakim:214"],
    "bayhaqi": ["bayhaqi:1", "bayhaqi:10220"],
    "tabarani": ["tabarani:1", "tabarani:13620"],
    "nawawi": ["nawawi:1", "nawawi:5", "nawawi:28"],
    "riyad as-salihin": ["riyad:1", "riyad:169"],
    "bulugh al-maram": ["bulugh:1", "bulugh:785"],
    "adab al-mufrad": ["adab:1", "adab:44"],
    "silsila sahiha": ["silsila_sahiha:1", "silsila_sahiha:49"],
    "albani": ["silsila_sahiha:1", "sahih_al_jami:1"],
    "ibn taymiyyah": ["ijma:non_islamic_feasts", "abudawud:4031"],
    "ibn kathir": ["tafsir:ibn_kathir:2:275"],
    "tafsir": ["tafsir:saadi:1:1", "tafsir:ibn_kathir:2:275", "tafsir:tabari:60:8", "tafsir:qurtubi:2:256"],
    "coran": ["quran:1:1", "quran:2:256"],
    "quran": ["quran:1:1", "quran:2:256"],
    "sounnah": ["bukhari:1", "muslim:0", "abudawud:4604"],
    "sunnah": ["quran:4:59", "bukhari:1", "muslim:0", "abudawud:4604"],
    "al-baqarah": ["quran:2:256", "quran:2:275", "tafsir:ibn_kathir:2:275"],
    # Everyday life & Mu'amalat
    # (audit M-03: bukhari:2072/5066/5971/5736 fantômes remplacés par des ids valides)
    "travail": ["quran:67:15"],
    "commerce": ["quran:2:275", "muslim:1598"],
    "mariage": ["quran:30:21"],
    "parents": ["quran:17:23"],
    "ruqyah": ["muslim:2200"],
    "halal": ["bukhari:52"],
    # Aqeedah, Manhaj & Sectarian refutations
    # (audit M-03: quran:9:100 / bukhari:6045 / bukhari:4216 / quran:6:59 / quran:54:49 fantômes)
    "sahaba": ["quran:48:29", "muslim:2540", "ijma:sahaba_justice"],
    "compagnons": ["quran:48:29", "muslim:2540", "ijma:sahaba_justice"],
    "tahrif": ["quran:15:9", "ijma:quran_preserved"],
    "ghayb": ["quran:27:65"],
    "qadar": ["muslim:8"],
    "istiwa": ["quran:20:5", "quran:7:54", "ijma:allah_above_throne"],
    "sifat": ["quran:42:11", "quran:20:5"],
    "iman": ["bukhari:8", "muslim:8", "ijma:iman_qawl_wa_amal"],
    "foi": ["bukhari:8", "muslim:8", "ijma:iman_qawl_wa_amal"],
    "takfir": ["muslim:60"],
    "mutah": ["muslim:1406"],
    "عيد الميلاد": ["quran:25:72", "abudawud:4031"],
    "التوحيد": ["quran:112:1-4", "quran:1:1", "muslim:1"],
}

DECLARATIVE_COVERAGE_RATE = 1.0


@dataclass
class M10SourceEntry:
    textid: str
    book: str
    book_name: str
    grade: str
    pure_authentic: bool


@dataclass
class M10Result:
    """Result of M10 coverage check.

    v10.9.3 : ``invalid_ref_lock`` — True quand des références coraniques
    invalides isolées ont verrouillé la couverture (aucune référence explicite
    valide dans le texte ; les hits génériques par mot-clé ne comptent pas).
    v10.9.15 (audit chercheurs A8d) : le verrou s'étend aux hadiths — un
    identifiant hadith NUMÉRIQUE hors corpus (« bukhari:99999 ») isolé
    verrouille aussi la couverture ; les refs fautives figurent dans
    ``filtered_out``. Numeric hadith references may carry an alphabetic
    edition suffix. Such a suffix is part of the identifier, not an alias.

    ``explicit_accepted_refs`` contains only explicitly cited IDs that pass
    the requested filters. ``unresolved_refs`` contains unrecognized explicit
    IDs even when another citation keeps the overall result covered. These
    fields describe index resolution, not fidelity to the cited text."""
    covered: bool
    textids: List[str] = field(default_factory=list)
    coverage_rate: float = 0.0
    filtered_out: List[str] = field(default_factory=list)
    books_matched: List[str] = field(default_factory=list)
    sources: List[M10SourceEntry] = field(default_factory=list)
    applied_filter: Dict[str, object] = field(default_factory=dict)
    invalid_ref_lock: bool = False
    explicit_accepted_refs: List[str] = field(default_factory=list)
    unresolved_refs: List[str] = field(default_factory=list)
    filtered_explicit_refs: List[str] = field(default_factory=list)

    def source_leads(self, limit: int) -> List[Dict[str, str]]:
        """Keep exact labels separate from topic discovery. No proof is implied."""
        if not self.covered or self.invalid_ref_lock or limit <= 0:
            return []
        exact = set(self.explicit_accepted_refs)
        if not exact and (self.unresolved_refs or self.filtered_explicit_refs):
            return []
        selected = [s for s in self.sources if not exact or s.textid in exact]
        leads = []
        for source in selected[:limit]:
            status = _index_status(source.textid)
            if status["index_state"] != "indexed":
                continue
            leads.append({"textid": source.textid, "book_name": source.book_name,
                          "grade": status["grade"], "grade_origin": status["grade_origin"],
                          "match": "explicit" if exact else "topic"})
        return leads


def is_valid_quran_ref(surah: int, ayah: int) -> bool:
    """Validate that a Surah:Ayah coordinate truly exists in the 114 Surahs.
    v10.11 (audit chercheurs M-1) : typage strict — ('1','1') levait TypeError,
    (True,1) retournait True (bool est un int en Python) : tout non-int
    (booléen inclus) est invalide, jamais une exception."""
    if isinstance(surah, bool) or isinstance(ayah, bool):
        return False
    if not isinstance(surah, int) or not isinstance(ayah, int):
        return False
    if 1 <= surah <= 114:
        return 1 <= ayah <= _SURAH_AYAH_COUNTS[surah - 1]
    return False


def normalize_hadith_grade(raw_grade: str) -> str:
    """Normalize an English/Arabic hadith grade string into a canonical M10 grade.

    Canonical grades: mutawatir | sahih | hasan | daif | daif_jiddan | mawdu | unknown.
    """
    g = _normalize(ensure_str(raw_grade)).strip()
    if not g:
        return "unknown"
    # Check fabricated / very weak / weak BEFORE sahih/hasan to prevent false positives
    if any(tok in g for tok in ("mawdu", "fabricated", "forged", "موضوع")):
        return "mawdu"
    if any(tok in g for tok in ("daif jiddan", "da'if jiddan", "very weak", "munkar", "matruk", "ضعيف جدا")):
        return "daif_jiddan"
    if any(tok in g for tok in ("daif", "da'if", "weak", "ضعيف")):
        return "daif"
    if any(tok in g for tok in ("mutawatir", "متواتر")):
        return "mutawatir"
    if any(tok in g for tok in ("sahih", "صحيح")):
        return "sahih"
    if any(tok in g for tok in ("hasan", "حسن")):
        return "hasan"
    return "unknown"


def get_source_grade(textid: str) -> str:
    """Return the legacy grade label (which may be a collection default).

    For exact index membership and grade provenance use reference_status().
    Neither function independently attests the quoted passage.
    """
    return _source_grade(textid, _PER_HADITH_GRADES)


def _source_grade(textid: str, grades: Dict[str, str]) -> str:
    tid = ensure_str(textid).strip().lower()
    if tid in _EXCLUDED_WEAK_IDS:
        return _EXCLUDED_WEAK_IDS[tid]
    if ":daif:" in tid or tid.startswith("daif_"):
        return "daif"
    if ":mawdu:" in tid or tid.startswith("mawdu"):
        return "mawdu"
    if tid in grades:
        return grades[tid]
    prefix = tid.split(":")[0]
    if prefix in _COLLECTION_CATALOG:
        meta = _COLLECTION_CATALOG[prefix]
        # Collections 100 % authentiques (quran, bukhari, muslim) : le statut
        # du recueil couvre chaque numéro.
        if meta.get("pure_authentic"):
            return meta["grade"]
        # v10.9.7 (stress expert 2) : collection À GRADES MIXTES (abudawud,
        # tirmidhi, ahmad, hakim...) — le grade du recueil ne vaut QUE pour
        # les ids présents dans le corpus local vérifié (choisis par les
        # mainteneurs). Un id importé hors corpus reste « unknown »
        # (fail-closed) jusqu'à listing par-hadith : un faible non répertorié
        # ne peut plus être importé comme authentique.
        if tid in _VALID_TEXTIDS:
            return meta["grade"]
        return "unknown"
    return "unknown"


def _passes_filter(
    textid: str,
    min_grade: str = "hasan",
    authentic_only: bool = True,
    pure_sahih_only: bool = False,
    books: Optional[List[str]] = None,
    *,
    _staged_grades: Optional[Dict[str, str]] = None,
) -> bool:
    prefix = textid.split(":")[0]
    if books is not None and len(books) > 0:
        allowed_books = {b.strip().lower() for b in books}
        if prefix not in allowed_books:
            return False

    grade = (get_source_grade(textid) if _staged_grades is None
             else _source_grade(textid, _staged_grades))
    if authentic_only and grade in ("daif", "daif_jiddan", "mawdu"):
        return False

    # v10.9.15 (audit A8a) : plus de fallback silencieux `.get(min_grade, 3)`
    # — min_grade est validé en amont par _validate_min_grade ; "all" = rang 0.
    min_rank = _min_grade_rank(min_grade)
    if _GRADE_RANK.get(grade, 0) < min_rank:
        return False

    if pure_sahih_only:
        meta = _COLLECTION_CATALOG.get(prefix)
        if not meta or not meta["pure_authentic"]:
            return False

    return True


@_lru_cache(maxsize=256)
def _keyword_pattern(keyword: str):
    """Fixed whole-word pattern, independent of the mutable source catalog."""
    return re.compile(r"\b" + re.escape(_normalize(keyword)) + r"\b")


def _word_match(keyword: str, text: str) -> bool:
    """Check if keyword appears as a whole word in text (word boundaries)."""
    return _keyword_pattern(keyword).search(text) is not None


_TIME_PREFIX_RE = re.compile(
    r"\b(?:a|vers|heure|heures|rdv|rendez-vous|matin|soir|at)\s+$"
)
_CIVIL_CLOCK_LABEL_RE = re.compile(
    r"\b(?:horaires?|heures?|ouverture|fermeture|rdv|rendez-vous|schedule|time)\b[^:;.!?\n]{0,36}:?\s*$"
)
_QURAN_CONTEXT_AT_RE = re.compile(
    r"\b(?:coran|quran|sourate|surah|sura|verset|ayah)(?:\s+(?:a|at))?[\s:]+$"
)
_HADITH_PREFIX_RE = re.compile(
    r"\b(?:bukhari|boukhari|muslim|abudawud|abu dawud|tirmidhi|nasai|ibnmajah|ibn majah|ahmad|darimi|malik|ibnhibban|hakim|nawawi|riyad)"
    r"(?:\s*[:-]\s*|\s+)$"
)
_QURAN_VERSES = r"(\d+)([a-z]*)(?:\s*[-–—]\s*(\d+)(?::(\d+))?)?\b"
_BARE_QURAN_REF_RE = re.compile(r"\b(\d+):" + _QURAN_VERSES)
_TEXTUAL_QURAN_REF_RE = re.compile(
    r"\b(?:sourate|surah|sura)\s+(\d+)\s*[,;]?\s*(?:verset|ayah|ayat|verse|aya)\s+" + _QURAN_VERSES
)
_SPACED_QURAN_REF_RE = re.compile(
    r"\b(?:(?:coran|quran|sourate|surah|sura|verset|ayah)(?:\s+(?:a|at))?\s*[:\-]?\s+|"
    r"(?:coran|quran|sourate|surah|sura|verset|ayah):\s*|q(?=\d))(\d+)\s*:\s*" + _QURAN_VERSES
)
_SLASH_QURAN_REF_RE = re.compile(
    r"\b(?:coran|quran|sourate|surah)\s*[:\-]?\s*(\d+)\s*/\s*" + _QURAN_VERSES
)
_DOT_QURAN_REF_RE = re.compile(r"\b(?:coran|quran)\s+(\d+)\." + _QURAN_VERSES)
_HADITH_NUMERIC_REF_RE = re.compile(r"\b([a-z_]+):(\d+[a-z]*)\b")
_OBSERVED_COLLECTIONS = frozenset({"bukhari", "muslim", "abudawud", "tirmidhi"})


def _extract_canonical_quran_ids(norm_text: str, *, require_marker: bool = False) -> Tuple[List[str], List[str]]:
    """Identify verse coordinates for discovery, not source attestation.

    Expand only a valid, within-surah range. A malformed coordinate or range
    is not evidence for its first verse. Document headings can preserve
    normal citation aliases without relabeling a bare civil clock time.
    """
    valid, invalid = set(), set()
    qualified_starts = set()

    def classify(match):
        chapter, first, suffix, endpoint, endpoint_verse = match.groups()
        # Parse only bounded ordinals; large or unrecognized labels remain
        # unresolved rather than being truncated to a plausible coordinate.
        label = f"quran:{chapter}:{first}{suffix}"
        if endpoint is not None:
            label += f"-{endpoint}" + (f":{endpoint_verse}" if endpoint_verse is not None else "")
        if suffix or any(len(value) > 6 for value in (chapter, first, endpoint, endpoint_verse) if value is not None):
            invalid.add(label)
            return
        surah, start = int(chapter), int(first)
        end = int(endpoint_verse or endpoint or first)
        if ((endpoint_verse is not None and int(endpoint) != surah)
                or not is_valid_quran_ref(surah, start)
                or not is_valid_quran_ref(surah, end) or end < start):
            invalid.add(f"quran:{surah}:{start}" if endpoint is None else label)
            return
        valid.update(f"quran:{surah}:{verse}" for verse in range(start, end + 1))

    for pattern in (_SPACED_QURAN_REF_RE, _TEXTUAL_QURAN_REF_RE,
                    _SLASH_QURAN_REF_RE, _DOT_QURAN_REF_RE):
        for match in pattern.finditer(norm_text):
            qualified_starts.add(match.start(1))
            classify(match)
    if not require_marker:
        for match in _BARE_QURAN_REF_RE.finditer(norm_text):
            if match.start(1) in qualified_starts:
                continue
            prefix = norm_text[max(0, match.start() - 36):match.start()]
            suffix = norm_text[match.end():match.end() + 8]
            if _HADITH_PREFIX_RE.search(prefix):
                continue
            chapter, verse, label_suffix, end, _ = match.groups()
            # A label suffix only matters after an explicit scripture marker;
            # ordinary ISO timestamps can otherwise expose their trailing
            # minutes/seconds/zone as a spurious malformed verse.
            if label_suffix:
                continue
            clock_like = (not end and len(chapter) <= 2 and len(verse) == 2
                          and int(chapter) <= 23 and int(verse) < 60)
            if ((_TIME_PREFIX_RE.search(prefix) and not _QURAN_CONTEXT_AT_RE.search(prefix))
                    or re.match(r"^\s*(?:am|pm|h\b)", suffix)
                    or (clock_like and not _QURAN_CONTEXT_AT_RE.search(prefix)
                        and (verse.startswith("0") or prefix.rstrip().endswith(":")
                             or _CIVIL_CLOCK_LABEL_RE.search(prefix)
                             or re.match(r"^:[0-5]\d\b", suffix)))):
                continue
            classify(match)
    return sorted(valid), sorted(invalid)

def coverage(
    query: str,
    response: str = "",
    *,
    min_grade: str = "hasan",
    authentic_only: bool = True,
    pure_sahih_only: bool = False,
    books: Optional[List[str]] = None,
) -> M10Result:
    """Check if a query/response is covered by authentic M10 sources with optional filtering."""
    # v10.9.15 (audit chercheurs A8a) : min_grade=None ou "" retombait
    # silencieusement sur hasan (_GRADE_RANK.get(min_grade, 3) dans
    # _passes_filter) — un filtre de sécurité ne fail-open jamais sur un
    # appelant négligent. min_grade est désormais EXPLICITE : None/"" →
    # ValueError « min_grade explicit required », valeur inconnue → ValueError
    # (unification avec l'audit F-05 déjà en place pour les typos non vides).
    # « all » (documenté dans le module) est supporté explicitement = rang 0.
    mg = _validate_min_grade(min_grade)
    # audit H-04: coercition défensive — aucun crash sur entrée non-chaîne
    text = _normalize(ensure_str(query) + " " + ensure_str(response))
    candidate_matches: Set[str] = set()
    # v10.9.3 (audit externe) : hits EXPLICITES = le texte cite une référence
    # valide reconnaissable (textid bien formé ou coordonnée coranique valide).
    # Les hits issus du mot-clé générique (« quran ») ne comptent pas : le mot
    # « quran » est présent DANS la référence invalide elle-même.
    explicit_valid_hits: Set[str] = set()

    for keyword, textids in _KEYWORD_MAP.items():
        if _word_match(keyword, text):
            candidate_matches.update(textids)

    # Check explicit valid textid mentions in text (numeric + named keys like ijma:salat_wajib / tafsir:saadi:1:1)
    for m in re.finditer(r"\b([a-z_]+:[a-z0-9_:-]+)\b", text):
        tid = m.group(1)
        prefix, label = tid.split(":", 1)
        if prefix in _OBSERVED_COLLECTIONS and label[0].isdigit():
            continue
        if tid in _VALID_TEXTIDS or tid in _EXCLUDED_WEAK_IDS:
            candidate_matches.add(tid)
            explicit_valid_hits.add(tid)

    # v10.9.15 (audit chercheurs A8d) : verrou de référence hadith NUMÉRIQUE
    # hors corpus — une réponse ne citant QUE « bukhari:99999 » (inexistant)
    # était couverte via le mot-clé générique « bukhari » (fail-open). Miroir
    # du verrou coranique (v10.9.3) : le lock s'applique quand le texte cite
    # un identifiant numérique d'un recueil connu ABSENT de _VALID_TEXTIDS et
    # qu'AUCUNE référence explicite valide n'est présente. ATTENTION FP : les
    # citations génériques sans numéro (« bukhari », « selon muslim ») et les
    # préfixes hors catalogue (« notes:12 ») ne lockent PAS ; les coords
    # coraniques restent gérées par _extract_canonical_quran_ids.
    invalid_hadith_refs: Set[str] = set()
    single, compound = observe_hadith_labels(text)
    for tid in (*single, *compound):
        if tid in _VALID_TEXTIDS or tid in _EXCLUDED_WEAK_IDS:
            candidate_matches.add(tid)
            explicit_valid_hits.add(tid)
        else:
            invalid_hadith_refs.add(tid)
    for _hm in _HADITH_NUMERIC_REF_RE.finditer(text):
        _hprefix = _hm.group(1)
        if _hprefix in ("quran", *_OBSERVED_COLLECTIONS) or _hprefix not in _COLLECTION_CATALOG:
            continue
        _htid = _hm.group(0)
        if _htid in _VALID_TEXTIDS or _htid in _EXCLUDED_WEAK_IDS:
            continue
        invalid_hadith_refs.add(_htid)

    # Canonical Qur'an Surah:Ayah detection & boundary validation
    q_valid, q_invalid = _extract_canonical_quran_ids(text)
    candidate_matches.update(q_valid)
    explicit_valid_hits.update(q_valid)

    # Known valid textids (either in static corpus, canonical valid quran, or flagged weak for reporting)
    recognized = {
        tid for tid in candidate_matches
        if tid in _VALID_TEXTIDS or tid in q_valid or tid in _EXCLUDED_WEAK_IDS
    }

    accepted: List[str] = []
    # v10.9.15 (audit A8d) : les refs hadith numériques invalides sont
    # reportées dans filtered_out (traçabilité de la raison du lock), comme
    # les refs coraniques invalides.
    unresolved_refs = sorted(set(q_invalid) | invalid_hadith_refs)
    filtered_out: List[str] = list(unresolved_refs)

    for tid in sorted(recognized):
        if _passes_filter(
            tid,
            min_grade=min_grade,
            authentic_only=authentic_only,
            pure_sahih_only=pure_sahih_only,
            books=books,
        ):
            accepted.append(tid)
        else:
            filtered_out.append(tid)

    sources = []
    books_set = set()
    for tid in accepted:
        prefix = tid.split(":")[0]
        meta = _COLLECTION_CATALOG.get(
            prefix, {"name": prefix, "grade": get_source_grade(tid), "pure_authentic": False}
        )
        books_set.add(prefix)
        sources.append(
            M10SourceEntry(
                textid=tid,
                book=prefix,
                book_name=meta["name"],
                grade=get_source_grade(tid),
                pure_authentic=bool(meta["pure_authentic"]),
            )
        )

    covered = len(accepted) > 0
    # v10.9.3 (audit externe) : verrou de précision — si le texte contient des
    # références coraniques INVALIDES isolées et AUCUNE référence explicite
    # valide, les matches de mots-clés génériques (« quran » → quran:1:1,
    # quran:2:256) ne prouvent rien : la référence invalide EST la seule
    # mention documentaire. Couverture artificielle => verrouillée.
    # v10.9.15 (audit chercheurs A8d) : le verrou s'étend aux hadiths — un
    # identifiant NUMÉRIQUE hors corpus (« bukhari:99999 ») isolé verrouille
    # lui aussi la couverture (covered=False + invalid_ref_lock=True).
    explicit_accepted_refs = sorted(explicit_valid_hits.intersection(accepted))
    invalid_ref_lock = bool(unresolved_refs) and not explicit_accepted_refs
    if invalid_ref_lock:
        covered = False
    return M10Result(
        covered=covered,
        textids=accepted,
        coverage_rate=1.0 if covered else 0.0,
        filtered_out=sorted(set(filtered_out)),
        books_matched=sorted(books_set),
        sources=sources,
        invalid_ref_lock=invalid_ref_lock,
        explicit_accepted_refs=explicit_accepted_refs,
        unresolved_refs=unresolved_refs,
        filtered_explicit_refs=sorted(explicit_valid_hits.difference(accepted)),
        applied_filter={
            "min_grade": min_grade,
            "authentic_only": authentic_only,
            "pure_sahih_only": pure_sahih_only,
            "books": books or [],
        },
    )


def catalog_summary() -> List[Dict]:
    """Return counts and metadata per authentic collection in M10."""
    counts: Dict[str, int] = {}
    for tid in _VALID_TEXTIDS:
        prefix = tid.split(":")[0]
        counts[prefix] = counts.get(prefix, 0) + 1
    counts["quran_canonical_ayat"] = sum(_SURAH_AYAH_COUNTS)

    out = []
    for key, meta in _COLLECTION_CATALOG.items():
        out.append({
            "id": key,
            "name": meta["name"],
            "grade": meta["grade"],
            "pureAuthentic": meta["pure_authentic"],
            "indexedCount": 6236 if key == "quran" else counts.get(key, 0),
        })
    # v10.9.11 (audit F-10) : l'état d'intégrité du corpus est exposé aux
    # opérateurs (monitoring) — 'verified' attendu en production.
    if out:
        out[0]["corpusIntegrity"] = _CORPUS_INTEGRITY
    return out


_BOOK_ALIASES: Dict[str, str] = {
    "abu dawud": "abudawud",
    "abi dawud": "abudawud",
    "sunan abi dawud": "abudawud",
    "tirmidhi": "tirmidhi",
    "jami at-tirmidhi": "tirmidhi",
    "nasai": "nasai",
    "sunan an-nasai": "nasai",
    "ibn majah": "ibnmajah",
    "sunan ibn majah": "ibnmajah",
    "darimi": "darimi",
    "malik": "malik",
    "muwatta": "malik",
    "ahmad": "ahmad",
    "musnad ahmad": "ahmad",
    "ibn hibban": "ibnhibban",
    "ibn khuzaymah": "ibnkhuzaymah",
    "hakim": "hakim",
    "bayhaqi": "bayhaqi",
    "tabarani": "tabarani",
    "bukhari": "bukhari",
    "muslim": "muslim",
    "nawawi": "nawawi",
    "riyad": "riyad",
    "bulugh": "bulugh",
    "adab": "adab",
}


def _infer_book_prefix(raw_book: Optional[str]) -> str:
    b = _normalize(ensure_str(raw_book or "")).strip()
    if b in _COLLECTION_CATALOG:
        return b
    for alias, prefix in _BOOK_ALIASES.items():
        if alias in b:
            return prefix
    return b.replace(" ", "")


def _extract_strict_grade(entry: Dict) -> str:
    """Extract the strictest recognized canonical grade from a hadith entry."""
    candidates: List[str] = []
    if "grade" in entry and entry["grade"] is not None:
        candidates.append(normalize_hadith_grade(str(entry["grade"])))
    grades_list = entry.get("grades")
    if isinstance(grades_list, list):
        for g_item in grades_list:
            if isinstance(g_item, dict):
                candidates.append(normalize_hadith_grade(str(g_item.get("grade", ""))))
            elif isinstance(g_item, str):
                candidates.append(normalize_hadith_grade(g_item))
    recognized = [c for c in candidates if c != "unknown"]
    if not recognized:
        return "unknown"
    return min(recognized, key=lambda g: _GRADE_RANK.get(g, 0))


class _M10RollbackError(OSError):
    """A write failed and disk rollback could not finish."""


def _persist_import(overlay_target: str, overlay: dict, grades_target: str, grades: dict) -> None:
    """Stage both files, then rollback completed renames on synchronous failure.

    Individual renames are atomic, not the pair. This is not a crash-recovery
    journal, and does not coordinate writers in different processes.
    """
    staged = {}
    backups = {}
    replaced = []
    preserved = set()

    def remove(path):
        if path is not None:
            try:
                os.unlink(path)
            except OSError:
                pass

    try:
        for target, payload in ((overlay_target, overlay), (grades_target, grades)):
            directory = os.path.dirname(target)
            fd, tmp = tempfile.mkstemp(prefix=".m10_stage_", dir=directory)
            staged[target] = tmp
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(payload, stream, ensure_ascii=False, indent=2)
                stream.flush()
                os.fsync(stream.fileno())

            try:
                os.lstat(target)
            except FileNotFoundError:
                backups[target] = None
            else:
                # Link the original before replacing it, keeping its inode,
                # permissions, and contents intact for rollback.
                fd, backup = tempfile.mkstemp(prefix=".m10_backup_", dir=directory)
                backups[target] = backup
                os.close(fd)
                os.unlink(backup)
                os.link(target, backup, follow_symlinks=False)

        for target, tmp in staged.items():
            os.replace(tmp, target)
            replaced.append(target)
    except BaseException as exc:
        rollback_failed = False
        for target in reversed(replaced):
            backup = backups[target]
            try:
                if backup is None:
                    os.unlink(target)
                else:
                    os.replace(backup, target)
            except OSError:
                rollback_failed = True
                if backup is not None:
                    preserved.add(backup)
        if rollback_failed:
            raise _M10RollbackError(
                "échec d'écriture M10 et restauration disque incomplète ; "
                "sauvegardes .m10_backup_ préservées pour récupération"
            ) from exc
        raise
    finally:
        for path in (*staged.values(), *backups.values()):
            if path not in preserved:
                remove(path)


def import_graded_hadiths(
    entries: object,
    *,
    book: Optional[str] = None,
    min_grade: str = "hasan",
    authentic_only: bool = True,
    pure_sahih_only: bool = False,
    persist: bool = False,
    trusted_source: bool = False,
) -> Dict:
    """Import per-hadith grades after an explicit trust decision.

    ``trusted_source=True`` is required before imported grades can alter the
    local verification index. It is an attestation by the local caller, not
    cryptographic proof that the upstream provider or grade is authentic.

    A synchronous persistence error leaves RAM unchanged and attempts disk
    rollback. The two files are not an atomic crash-recovery unit.

    Supports:
    - fawazahmed0/hadith-api JSON dict: {"metadata": {"name": ...}, "hadiths": [{"hadithnumber": 1, "grades": [{"grade": "Sahih"}]}]}
    - Mapping dict: {"abudawud:1": "Sahih", "abudawud:4868": "Daif"}
    - List of dicts: [{"textid": "abudawud:1", "grade": "Sahih"}, ...] or [{"book": "abudawud", "number": 1, "grades": [...]}]
    """
    # v10.9.15 (audit chercheurs A8b) : min_grade n'était PAS validé ici —
    # import_graded_hadiths(min_grade="sahih_typo", trusted_source=True)
    # fail-open vers hasan via _GRADE_RANK.get(min_grade, 3) dans
    # _passes_filter, sans prévenir. Validation explicite AVANT toute
    # normalisation et toute mutation de la table de confiance (fail-closed).
    _validate_min_grade(min_grade)
    normalized_items: List[Tuple[str, str]] = []

    if isinstance(entries, dict) and "hadiths" in entries and isinstance(entries["hadiths"], list):
        meta_name = ""
        if isinstance(entries.get("metadata"), dict):
            meta_name = str(entries["metadata"].get("name", ""))
        default_prefix = _infer_book_prefix(book or meta_name)
        for item in entries["hadiths"]:
            if not isinstance(item, dict):
                continue
            tid = item.get("textid")
            if not tid:
                num = item.get("hadithnumber") if item.get("hadithnumber") is not None else item.get("number")
                if num is None or not default_prefix:
                    continue
                num_str = str(num).rstrip("0").rstrip(".") if isinstance(num, float) and num.is_integer() else str(num)
                tid = f"{default_prefix}:{num_str}"
            grade = _extract_strict_grade(item)
            normalized_items.append((str(tid).strip().lower(), grade))
    elif isinstance(entries, dict):
        for tid, raw_g in entries.items():
            normalized_items.append((str(tid).strip().lower(), normalize_hadith_grade(str(raw_g))))
    elif isinstance(entries, list):
        default_prefix = _infer_book_prefix(book) if book else ""
        for item in entries:
            if not isinstance(item, dict):
                continue
            tid = item.get("textid")
            if not tid:
                item_book = _infer_book_prefix(item.get("book")) if item.get("book") else default_prefix
                num = item.get("hadithnumber") if item.get("hadithnumber") is not None else item.get("number")
                if not item_book or num is None:
                    continue
                num_str = str(num).rstrip("0").rstrip(".") if isinstance(num, float) and num.is_integer() else str(num)
                tid = f"{item_book}:{num_str}"
            grade = _extract_strict_grade(item)
            normalized_items.append((str(tid).strip().lower(), grade))
    else:
        raise TypeError("entries must be a dict or a list of dicts")

    # Grade imports mutate the trust base and can make arbitrary IDs eligible
    # for M10 coverage. Require an explicit trust decision by the local caller.
    if trusted_source is not True:
        rejected = [tid for tid, _ in normalized_items]
        return {
            "total_processed": len(normalized_items),
            "accepted": 0,
            "rejected": len(rejected),
            "accepted_ids": [],
            "rejected_ids": rejected,
            "corpus_size": len(_VALID_TEXTIDS),
            "grades_count": len(_PER_HADITH_GRADES),
            "persisted": False,
            "error": "source non approuvée: trusted_source=True est requis après vérification de la provenance et des grades",
        }

    _tid_format_re = re.compile(r"^[a-z_]+:[a-z0-9_:-]+$")
    _known_prefixes = frozenset(_COLLECTION_CATALOG.keys())

    with _M10_IMPORT_LOCK:
        staged_grades = _PER_HADITH_GRADES.copy()
        staged_textids = _VALID_TEXTIDS.copy()
        accepted_ids: List[str] = []
        rejected_ids: List[str] = []

        for tid, grade in normalized_items:
            # v10.8 (audit V-07) : un grade méconnu ("unknown") ne doit PAS entrer
            # dans la table — il déclasserait silencieusement l'entrée.
            if grade not in _GRADE_RANK:
                rejected_ids.append(tid)
                continue
            if not _tid_format_re.match(tid):
                rejected_ids.append(tid)
                continue
            prefix = tid.split(":")[0]
            if prefix not in _known_prefixes:
                rejected_ids.append(tid)
                continue
            # External audit V-06: Qur'anic coordinates (114 surahs / 6236 ayat, Hafs)
            # and Ijma' entries are canonically fixed — a third-party grades file must
            # NEVER demote them (a demoted verse is silently excluded from coverage,
            # which flips topics into web_fallback). Demotion of graded hadith books
            # stays allowed (RT-02 behaviour, covered by the regression suite).
            if prefix in ("quran", "ijma"):
                rejected_ids.append(tid)
                continue
            staged_grades[tid] = grade
            if _passes_filter(
                tid,
                min_grade=min_grade,
                authentic_only=authentic_only,
                pure_sahih_only=pure_sahih_only,
                _staged_grades=staged_grades,
            ):
                staged_textids.add(tid)
                accepted_ids.append(tid)
            else:
                # RT-02: never discard existing static corpus entries; grade in _PER_HADITH_GRADES
                # already causes _passes_filter() to reject them into filtered_out.
                rejected_ids.append(tid)

        if persist:
            directory = os.path.abspath(_grades_data_dir())
            grades_target = os.path.join(directory, "m10_grades.json")
            overlay_target = os.path.join(directory, "m10_whitelist_overlay.json")
            grades_payload = dict(sorted(staged_grades.items()))
            overlay_payload = {"overlay": "whitelist", "textids": sorted(staged_textids)}
            key = _m10_secret()
            if key:
                for payload, field in ((grades_payload, "signature"), (overlay_payload, "sha256")):
                    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False)
                    payload[field] = hmac.new(
                        key, _M10_GRADES_DOMAIN + canonical.encode("utf-8"), hashlib.sha256
                    ).hexdigest()
            try:
                _persist_import(overlay_target, overlay_payload, grades_target, grades_payload)
            except OSError as exc:
                # In-memory state never received the staged changes.
                incomplete = isinstance(exc, _M10RollbackError)
                return {
                    "total_processed": len(normalized_items),
                    "accepted": 0,
                    "rejected": len(normalized_items),
                    "accepted_ids": [],
                    "rejected_ids": [tid for tid, _ in normalized_items],
                    "corpus_size": len(_VALID_TEXTIDS),
                    "grades_count": len(_PER_HADITH_GRADES),
                    "persisted": False,
                    "error": str(exc) if incomplete else "échec d'écriture M10 ; import non appliqué",
                    "disk_rollback_incomplete": incomplete,
                }

        _PER_HADITH_GRADES.update(staged_grades)
        _VALID_TEXTIDS.update(staged_textids)
        return {
            "total_processed": len(normalized_items),
            "accepted": len(accepted_ids),
            "rejected": len(rejected_ids),
            "accepted_ids": accepted_ids,
            "rejected_ids": rejected_ids,
            "corpus_size": len(_VALID_TEXTIDS),
            "grades_count": len(_PER_HADITH_GRADES),
            "persisted": persist,
        }


def import_graded_hadiths_file(
    json_path: str,
    *,
    book: Optional[str] = None,
    min_grade: str = "hasan",
    authentic_only: bool = True,
    pure_sahih_only: bool = False,
    persist: bool = False,
    trusted_source: bool = False,
) -> Dict:
    """Load a graded hadith JSON file and import it through the M10 filter.

    ``trusted_source=True`` must be explicitly supplied after independent
    review of the file's provenance and grading method.

    v10.8 (audit V-07, fusion) : borne de taille (50 Mo) + limite DÉTERMINISTE
    de profondeur JSON (64) — la garde RecursionError seule dépend de la
    machine (le scanner C de json survit parfois à 1200 niveaux).
    """
    # v10.9.15 (audit chercheurs A8b) : validation min_grade DÈS L'ENTRÉE,
    # avant même la lecture du fichier ; la délégation vers
    # import_graded_hadiths revalide (idempotent, fail-closed).
    _validate_min_grade(min_grade)
    if os.path.getsize(json_path) > _M10_MAX_GRADES_BYTES:
        return {
            "total_processed": 0, "accepted": 0, "rejected": 0,
            "accepted_ids": [], "rejected_ids": [],
            "corpus_size": len(_VALID_TEXTIDS), "grades_count": len(_PER_HADITH_GRADES),
            "persisted": False, "error": "fichier trop volumineux (> 50 Mo, audit V-07)",
        }
    with open(json_path, "r", encoding="utf-8") as f:
        try:
            _raw_text = f.read()
            _check_json_depth(_raw_text)
            data = json.loads(_raw_text)
        except RecursionError as exc:
            raise ValueError("JSON nesting too deep") from exc
    return import_graded_hadiths(
        data,
        book=book,
        min_grade=min_grade,
        authentic_only=authentic_only,
        pure_sahih_only=pure_sahih_only,
        persist=persist,
        trusted_source=trusted_source,
    )

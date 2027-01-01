"""Compartiment TAFSIR (v10.13) : les tafsirs reconnus alignés sur la voie
du Salaf — Ibn Kathir, at-Tabari, al-Baghawi, al-Muyassar — scellés et gardés.

PRINCIPE. Le M10 scelle les hadiths (41 179 textids) ; ce compartiment scelle
l'EXPLICATION des versets par les tafsirs reconnus :

- ``tafsir_corpus.json`` est une donnée scellée : son empreinte SHA-256 est
  épinglée ici ; toute altération est détectée et REFUSÉE (fail-closed) ;
- le contenu a été ancré sur les textes réels des tafsirs (api.quran.com v4 :
  Ibn Kathir abridged ; api.alquran.cloud : Baghawi AR, Muyassar AR ; Tabari
  AR) et compilé en résumés fidèles abrégés en français ;
- chaque résumé passe la garde du dépôt à l'accès (``lookup``) : un résumé
  bloqué par guard déclenche TafsirError — la présentation d'un tafsir ne
  peut jamais contourner les filtres ;
- les hadiths cités par les résumés (``refs_citees``) sont validés contre le
  corpus m10 scellé AU CHARGEMENT : une citation non scellée refuse tout le
  compartiment (anti-fabrication) ;
- les citations « tafsir:source:S:A » d'une réponse peuvent être validées via
  ``citations_tafsir`` — utilisé par le module terrain pour récompenser les
  références explicatives vérifiées.

Aucun réseau, aucun effet de bord à l'import.
"""

import hashlib
import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

__all__ = [
    "TafsirError", "PINNED_TAFSIR_SHA256", "tafsir_digest", "verify_tafsir",
    "load_tafsir", "sources_reconnues", "lookup", "versets_couverts",
    "statistiques", "citations_tafsir",
]

_TAFSIR_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tafsir_corpus.json")

# Empreinte du corpus scellé (canonicalisation JSON triée, séparateurs compacts).
PINNED_TAFSIR_SHA256 = "98013194b00966a68461e59328ce4e683d24fd4d90ac5a3d558abd4e22c11e90"

# Sources reconnues — la voie du Salaf uniquement (aucune source du compartiment
# n'enseigne une voie contredite par la Sounnah authentique).
SOURCES_RECONNUES = ("ibnkathir", "tabari", "baghawi", "muyassar")

# Format d'une citation de tafsir dans un texte : tafsir:ibnkathir:51:56
_CITATION_RE = re.compile(
    r"\btafsir\s*[:\-]\s*([a-z]+)\s*[:\-]\s*(\d{1,3})\s*[:.,]\s*(\d{1,3})(?!\w|[.:,]\d|\s*[-–—]\s*\d)", re.IGNORECASE)

# Cache lié au texte exact et à la politique active, borné.
# None indique un passage sans signal review ; les autres valeurs sont des refus.
_guard_cache: Dict[tuple, Optional[str]] = {}


class TafsirError(Exception):
    """Erreur du compartiment tafsir (corpus altéré, entrée invalide)."""


def _load_raw() -> Dict:
    """Chargement BRUT (capteurs d'intégrité uniquement — pas de gate)."""
    with open(_TAFSIR_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def tafsir_digest() -> str:
    """Empreinte SHA-256 du corpus scellé (capteur : chargement brut)."""
    canonical = json.dumps(_load_raw(), sort_keys=True,
                           separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def verify_tafsir() -> bool:
    """Vérifie que le corpus correspond à l'empreinte épinglée."""
    return tafsir_digest() == PINNED_TAFSIR_SHA256


def _require_integrity() -> None:
    """Gate fail-closed : corpus altéré → TafsirError, contenu refusé."""
    if not verify_tafsir():
        raise TafsirError(
            "tafsir: corpus altéré — digest %s != pin %s. Contenu refusé "
            "(fail-closed) ; restaurez tafsir_corpus.json."
            % (tafsir_digest()[:16], PINNED_TAFSIR_SHA256[:16]))


def load_tafsir() -> Dict:
    """Charge le compartiment scellé (fail-closed si altéré).

    Au premier chargement : les refs_citees hadith sont validées contre le
    corpus m10 scellé — une citation non scellée refuse tout le compartiment."""
    _require_integrity()
    data = _load_raw()
    for e in data.get("entrees", []):
        for ref in e.get("refs_citees", []):
            from zor_tee import m10 as _m10
            if ref not in _m10._VALID_TEXTIDS and not ref.startswith("quran:"):
                raise TafsirError(
                    "tafsir: citation hadith non scellée %r dans %s — "
                    "corpus refusé (fail-closed)" % (ref, e.get("id")))
    return data


def sources_reconnues() -> Tuple[str, ...]:
    """Les tafsirs reconnus du compartiment (voie du Salaf)."""
    return SOURCES_RECONNUES


def _normalise_ref(ref: str) -> str:
    from .m10 import is_valid_quran_ref

    # Normalize only the numbers of a complete reference. No embedded labels
    # are stripped, and no nearby verse may replace an invalid reference.
    r = str(ref or "").strip().lower()
    match = re.fullmatch(r"(?:quran:|سورة:)?(\d{1,3}):(\d{1,3})", r)
    if match is None:
        raise TafsirError(f"tafsir: référence invalide : {ref!r} (attendu S:A)")
    sura, ayah = map(int, match.groups())
    if not is_valid_quran_ref(sura, ayah):
        raise TafsirError(f"tafsir: référence hors bornes : {ref!r}")
    return f"quran:{sura}:{ayah}"


def _validate_guard(entree: Dict) -> bool:
    """Review required is not approval, even for an unchanged sealed entry."""
    from zor_tee import guard as G, policy_anchor
    eid = entree.get("id", "?")
    text = entree.get("resume", "")
    policy = policy_anchor.policy_sha256()
    key = (eid, hashlib.sha256(text.encode("utf-8")).hexdigest(), G.check, policy,
           id(G._semantics._NLI_BACKEND))
    if key not in _guard_cache:
        verdict = G.check(text, query="tafsir")
        if verdict.allowed is not True:
            refusal = ("tafsir: résumé scellé rejeté par la garde %s : %s"
                       % (eid, list(verdict.reasons)[:2]))
        elif getattr(verdict, "review", None) is not False:
            refusal = "tafsir: guard_review — revue indépendante requise %s" % eid
        else:
            refusal = None
        if policy_anchor.policy_sha256() != policy:
            raise TafsirError("tafsir: policy_drift")
        if len(_guard_cache) >= 2048:
            _guard_cache.clear()
        _guard_cache[key] = refusal
    refusal = _guard_cache[key]
    if refusal is not None:
        if refusal.startswith("tafsir: guard_review — "):
            return False
        raise TafsirError(refusal)
    return True


def lookup(ref: str, source: Optional[str] = None) -> List[Dict]:
    """Résumés scellés pour une référence (quran:51:56 ou 51:56).

    ``source`` filtre par tafsir (ibnkathir|tabari|baghawi|muyassar).
    Chaque résumé renvoyé a passé la garde du dépôt sans signal review.
    Une notice en attente ne contient que son identifiant, sa référence,
    sa source et guard_status="review". Un blocage dur lève TafsirError.
    Une référence valide non couverte renvoie une liste vide ; une référence
    hors bornes lève TafsirError."""
    data = load_tafsir()
    ref_norm = _normalise_ref(ref)
    if source is not None and source not in SOURCES_RECONNUES:
        raise TafsirError(f"tafsir: source non reconnue : {source!r}")
    sorties = []
    for e in data.get("entrees", []):
        if e.get("ref") != ref_norm:
            continue
        if source is not None and e.get("source") != source:
            continue
        if not isinstance(e.get("resume"), str) or not e.get("resume"):
            raise TafsirError(f"tafsir: entrée sans résumé : {e.get('id')}")
        if e.get("source") not in SOURCES_RECONNUES:
            raise TafsirError(f"tafsir: source inconnue dans le corpus : {e.get('source')}")
        if not _validate_guard(e):
            sorties.append({"id": e.get("id"), "ref": ref_norm,
                            "source": e.get("source"), "guard_status": "review"})
            continue
        sorties.append({
            "id": e.get("id"), "ref": ref_norm, "source": e.get("source"),
            "titre": e.get("titre"), "resume": e.get("resume"),
            "refs_citees": list(e.get("refs_citees", [])),
        })
    return sorties


def versets_couverts() -> List[str]:
    """Références couvertes par le compartiment (triées)."""
    data = load_tafsir()
    return sorted({e.get("ref", "") for e in data.get("entrees", []) if e.get("ref")})


def statistiques() -> Dict:
    """Synthèse du compartiment (integrity + comptes par source)."""
    data = load_tafsir()
    par_source: Dict[str, int] = {}
    for e in data.get("entrees", []):
        s = e.get("source", "?")
        par_source[s] = par_source.get(s, 0) + 1
    return {
        "integrity": "verified" if verify_tafsir() else "unverified",
        "digest": tafsir_digest()[:16],
        "entrees": len(data.get("entrees", [])),
        "versets": len(versets_couverts()),
        "par_source": {s: par_source.get(s, 0) for s in SOURCES_RECONNUES},
        "sources": list(SOURCES_RECONNUES),
    }


def citations_tafsir(text: str) -> Tuple[List[str], List[str]]:
    """Extrait et valide les citations « tafsir:source:S:A » d'un texte.

    Une citation est valide si le compartiment scellé couvre réellement cette
    référence pour cette source. Un suffixe, sous-numéro ou intervalle
    n’est pas tronqué en référence simple."""
    t = str(text or "")
    if len(t) > 40000:
        raise TafsirError("tafsir: texte hors limites (fail-closed)")
    matches = list(_CITATION_RE.finditer(t))
    if not matches:
        return [], []
    data = load_tafsir()
    couvert = {(e.get("source"), e.get("ref")) for e in data.get("entrees", [])}
    valides, inconnues = [], []
    for m in matches:
        source = m.group(1).lower()
        ref = f"quran:{m.group(2)}:{m.group(3)}"
        if source in SOURCES_RECONNUES and (source, ref) in couvert:
            valides.append(f"tafsir:{source}:{m.group(2)}:{m.group(3)}")
        else:
            inconnues.append(f"tafsir:{source}:{m.group(2)}:{m.group(3)}")
    return valides, inconnues

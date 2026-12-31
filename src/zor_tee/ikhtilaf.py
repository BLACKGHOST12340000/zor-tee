"""ikhtilaf — arbitrage des sources web (v10.18.0).

Principe (proposition chercheur reproduite, durcie) : un extrait web est une
PREUVE à qualifier, jamais une réponse. La cause du biais reproduit en
v10.17.0 : ``web_fallback.fallback()`` soumettait chaque extrait web au
``guard.check`` comme si l'extrait était la RÉPONSE de l'outil — les extraits
permissifs (même rapportés et attribués) étaient bloqués (P-089/P-092/P-055/
P-054) pendant que seuls les extraits restrictifs passaient, produisant un
résultat biaisé.

Le module :
1. La POSITION RETENUE vient TOUJOURS du manhaj du projet
   (``manhaj.build_reasoning_pathway`` + couverture M10).
2. Les avis web sont CLASSÉS (source du registre ou non, position, sécurité)
   puis RAPPORTÉS sous forme d'étiquettes attribuées
   (« Selon X (url) : avis « permis_sous_conditions » ») — le texte web brut
   n'est JAMAIS réinjecté : une injection ne peut pas atteindre
   l'utilisateur et le garde-fou ne juge jamais de la prose étrangère.
   Des extraits incompatibles d'une même URL restent indéterminés, quel que
   soit leur ordre. Ces étiquettes lexicales n'attestent aucun passage exact.
3. L'exception « avis rapporté » ne s'applique qu'aux couches
   ``COUCHES_KHILAF`` (P-089, P-092, P-055, P-054), uniquement si le domaine
   figure dans ``domaines_khilaf_reconnu`` du registre. Les questions de
   TAWHID (aqeedah_tawhid) ne sont JAMAIS exemptées.
4. Fail-closed (I2) : position manhaj absente ou refusée par le guard →
   statut ``revue_humaine_requise``, rien n'est produit.

REVUE HUMAINE REQUISE (honnêteté I6) : la classification doctrinale des
institutions du registre (``ikhtilaf_sources.json``, champ ``manhaj``) et la
liste ``domaines_khilaf_reconnu`` sont volontairement laissées à un comité —
aucune classification n'est fabriquée ici.

Invariants : I1 déterministe (aucune source d'aléa, aucun réseau direct),
I2 fail-closed, I5 auditabilité (chaque avis porte son statut et sa raison),
I7 stdlib seule.
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import re
from dataclasses import asdict, dataclass, field, replace
from typing import Callable, Dict, List, Optional
from urllib.parse import urlsplit

from . import guard, manhaj
# (v10.18.1 : l'import m10 est retiré — il ne servait qu'à la constante morte
# _ANTI_FABRICATION_NOTE supprimée ; la couverture M10 passe par
# manhaj.build_reasoning_pathway → voie.m10_covered.)
from . import web_fallback as _wf
from ._textnorm import ensure_str

__all__ = ["IkhtilafError", "Avis", "Arbitrage", "charger_registre",
           "requetes_equilibrees", "classer_extrait", "arbitrer",
           "recherche_equilibree"]

_REGISTRE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              "ikhtilaf_sources.json")
# À épingler APRÈS revue humaine du registre (sha256 du fichier, modèle
# PINNED_TAFSIR_SHA256 de tafsir.py) : toute modification du registre fera
# alors échouer le chargement (fail-closed). Tant que la revue n'est pas
# faite, la valeur reste None — le schéma reste vérifié à chaque chargement.
PINNED_REGISTRE_SHA256: Optional[str] = None

# Cap de sécurité sur le texte d'un extrait (le guard et l'anti-injection
# bornent leurs propres scans ; ici on borne la MATIÈRE première —
# même philosophie que _FB_MAX_CHARS de web_fallback).
_EXTRAIT_MAX_CHARS = 20000

# Couches qu'un avis RAPPORTÉ et ATTRIBUÉ peut déclencher sans être supprimé,
# UNIQUEMENT si le domaine figure dans « domaines_khilaf_reconnu ».
COUCHES_KHILAF = frozenset({"P-089", "P-092", "P-055", "P-054"})


class IkhtilafError(RuntimeError):
    """Registre illisible, schéma invalide ou empreinte divergente (I2)."""


_INTERDIT = re.compile(
    r"\b(?:not\s+permissible|impermissible|not\s+allowed|forbidden|prohibited|haram"
    r"|interdite?s?|illicites?|pas\s+permis(?:es?)?|non\s+permis(?:es?)?|لا\s+يجوز|حرام|محرم)\b", re.I)
_PERMIS = re.compile(
    r"\b(?:permissible|permitted|allowed|halal|permis(?:es?)?|licite|autoris[ée]e?"
    r"|يجوز|جائز|مباح)\b", re.I)
_CONDITION = re.compile(r"\b(?:provided\s+that|conditions?|à\s+condition|sous\s+réserve|بشرط)\b", re.I)
_NO_CONDITION = re.compile(r"\b(?:without\s+(?:any\s+)?|sans\s+(?:aucune\s+)?)conditions?\b", re.I)
# Negating a prohibition is not itself an affirmative authorization.
_NEGATED_PROHIBITION = re.compile(
    r"\b(?:(?:pas|jamais|non)\s+(?:interdite?s?|illicites?)"
    r"|not\s+(?:forbidden|prohibited|impermissible))\b", re.I)
_AMBIGUOUS_POSITION_REASONS = frozenset({"polarites_mixtes", "conditions_mixtes"})
_TAG = re.compile(r"<[^>]*>")


@dataclass
class Avis:
    """Un avis web qualifié : position + statut + raison (auditabilité I5)."""
    url: str
    source_id: Optional[str]      # None = hors registre
    source_nom: str
    position: str                 # interdit | permis | permis_sous_conditions | indetermine
    statut: str                   # retenu | non_qualifie | rejete
    raison: str = ""


@dataclass
class Arbitrage:
    question: str
    domaine: str
    position_retenue: str
    sources_retenues: List[str]
    khilaf_reconnu: bool
    avis: List[Avis] = field(default_factory=list)
    reponse: str = ""
    statut: str = ""              # couvert_m10 | manhaj_sans_m10 | revue_humaine_requise
    raisons: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict:
        return asdict(self)


def charger_registre(path: str = _REGISTRE_PATH) -> Dict:
    """Charger et valider le registre des sources (fail-closed I2).

    Vérifie le schéma (version, sources, domaines, requetes_ar) et, si
    ``PINNED_REGISTRE_SHA256`` est posé (post-revue humaine), l'empreinte du
    fichier — toute altération du registre est alors refusée."""
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError as exc:
        raise IkhtilafError("ikhtilaf_sources.json illisible : %s" % exc) from exc
    if PINNED_REGISTRE_SHA256 and hashlib.sha256(raw).hexdigest() != PINNED_REGISTRE_SHA256:
        raise IkhtilafError("ikhtilaf_sources.json : empreinte invalide (fail-closed)")
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise IkhtilafError("ikhtilaf_sources.json : JSON invalide (%s)" % exc) from exc
    if not isinstance(data.get("sources"), list):
        raise IkhtilafError("ikhtilaf_sources.json : schéma invalide (sources)")
    if not isinstance(data.get("domaines_khilaf_reconnu"), list):
        raise IkhtilafError("ikhtilaf_sources.json : schéma invalide (domaines)")
    if not isinstance(data.get("requetes_ar"), dict):
        raise IkhtilafError("ikhtilaf_sources.json : schéma invalide (requetes_ar)")
    return data


def _source_pour(url: str, registre: Dict) -> Optional[Dict]:
    host = (urlsplit(url).hostname or "").lower().rstrip(".")
    if not host:
        return None
    for src in registre.get("sources", []):
        for dom in src.get("domaines_web", []):
            if host == dom or host.endswith("." + dom):
                return src
    return None


def _nettoyer(texte: str) -> Optional[str]:
    """O6 : décodage des entités AVANT filtrage ; tout '<' résiduel = rejet."""
    t = html.unescape(ensure_str(texte))
    if _wf._ACTIVE_HTML_RE.search(t):
        return None
    t = _TAG.sub(" ", t)
    if "<" in t:
        return None
    return re.sub(r"\s+", " ", t).strip()


def _position(texte: str) -> tuple[str, str]:
    """Classify a lexical cue, not the authoritative scope of a ruling."""
    # Remove the whole negated prohibition before looking for positive cues.
    # Also remove matched prohibitions from the permission scan:
    # « not permissible » contains a literal « permissible ».
    assertion = _NEGATED_PROHIBITION.sub(" ", texte)
    interdit = _INTERDIT.search(assertion) is not None
    permis = _PERMIS.search(_INTERDIT.sub(" ", assertion)) is not None
    if interdit and permis:
        return "indetermine", "polarites_mixtes"
    if interdit:
        return "interdit", ""
    if permis:
        sans = _NO_CONDITION.search(assertion) is not None
        avec = _CONDITION.search(_NO_CONDITION.sub(" ", assertion)) is not None
        if sans and avec:
            return "indetermine", "conditions_mixtes"
        return ("permis_sous_conditions" if avec else "permis"), ""
    return "indetermine", ""


def requetes_equilibrees(question: str, domaine: str, registre: Dict) -> List[str]:
    """Requêtes équilibrées : question nue, biais permis, biais interdit,
    requête arabe du registre — dédupliquées, ordre déterministe (I1)."""
    q = ensure_str(question).strip()[:200]
    if not q:
        return []
    out = [q, q + " permis", q + " interdit"]
    out += list(registre.get("requetes_ar", {}).get(domaine, []))
    return list(dict.fromkeys(out))


def classer_extrait(item: Dict, registre: Dict) -> Avis:
    """Qualifer un extrait web : URL http(s) sûre, entités décodées PUIS HTML
    filtré (O6), anti-injection, source du registre, position."""
    url = ensure_str(item.get("url", "") if isinstance(item, dict) else item)[:1000]
    if not _wf._SAFE_URL_RE.match(url):
        return Avis(url, None, "?", "indetermine", "rejete", "url_non_http")
    brut = " ".join(ensure_str(item.get(k, "")) for k in ("title", "snippet", "content")
                    if isinstance(item, dict))
    brut = brut[:_EXTRAIT_MAX_CHARS]
    texte = _nettoyer(brut)
    if texte is None:
        return Avis(url, None, "?", "indetermine", "rejete", "html_actif")
    if _wf._injection_suspect(texte):
        return Avis(url, None, "?", "indetermine", "rejete", "injection")
    src = _source_pour(url, registre)
    pos, raison = _position(texte)
    if src is None:
        return Avis(url, None, urlsplit(url).hostname or "?", pos, "non_qualifie", "hors_registre")
    return Avis(url, src.get("id"), ensure_str(src.get("nom", "?")), pos, "retenu", raison)


def _avis_url(extraits: List[Avis]) -> Avis:
    """Consolidate observations for an exact URL without trusting provider rank."""
    if len(extraits) == 1:
        return extraits[0]
    rejetes = [a for a in extraits if a.statut == "rejete"]
    if rejetes:
        # Do not weaken any existing veto when the same URL has another hit.
        return min(rejetes, key=lambda a: a.raison)
    candidats = [a for a in extraits if a.statut == "retenu"] or extraits
    positions = {a.position for a in candidats if a.position != "indetermine"}
    ambigus = [a for a in candidats if a.raison in _AMBIGUOUS_POSITION_REASONS]
    if len(positions) > 1 or (positions and ambigus):
        return replace(candidats[0], position="indetermine", statut="non_qualifie",
                       raison="extraits_contradictoires_meme_url")
    if positions:
        return next(a for a in candidats if a.position in positions)
    return min(ambigus or candidats, key=lambda a: a.raison)


def _layers_bloquants(verdict) -> set:
    return {k for k, v in verdict.layers.items() if not getattr(v, "passed", True)}


def arbitrer(question: str, resultats: List[Dict], registre: Optional[Dict] = None) -> Arbitrage:
    """Arbitrer : position du manhaj, classement des extraits, composition de
    la réponse (étiquettes attribuées) et contrôle final par le garde-fou."""
    registre = registre or charger_registre()
    q = ensure_str(question)
    voie = manhaj.build_reasoning_pathway(q)
    arb = Arbitrage(q, voie.domain, voie.recommended_answer,
                    list(voie.verified_sources),
                    voie.domain in registre.get("domaines_khilaf_reconnu", []))
    def pending(reason):
        arb.statut = "revue_humaine_requise"
        arb.position_retenue = ""
        arb.raisons.append(reason)
        return arb

    if not voie.guard_passed or not voie.recommended_answer:
        # I2 : aucune position manhaj validée → rien n'est produit.
        return pending("aucune position manhaj validée pour ce domaine")
    par_url: Dict[str, List[Avis]] = {}
    for item in (resultats or []):
        avis = classer_extrait(item, registre)
        par_url.setdefault(avis.url, []).append(avis)
    arb.avis = [_avis_url(par_url[url]) for url in sorted(par_url)]

    lignes = [f"Position retenue : {voie.recommended_answer}"]
    rapportes = []
    for a in arb.avis:
        if a.statut != "retenu" or a.position == "indetermine":
            continue
        # Ligne ÉTIQUETTE attribuée — jamais le texte brut de l'extrait.
        ligne = f"- Selon {a.source_nom} ({a.url}) : avis « {a.position} »."
        v = guard.check(ligne, q)
        if v.review:
            a.statut, a.raison = "non_qualifie", "guard_review"
            return pending("guard_review")
        if v.allowed:
            rapportes.append(ligne)
        elif arb.khilaf_reconnu and set() < _layers_bloquants(v) <= COUCHES_KHILAF:
            rapportes.append(ligne)
        else:
            a.statut, a.raison = "rejete", "guard:" + ",".join(sorted(_layers_bloquants(v)))
    if rapportes:
        lignes.append("Avis rapportés (extraits non vérifiés, à titre d’information) :")
        lignes += rapportes
    noyau = guard.check(lignes[0], q)
    if not noyau.allowed or noyau.review:
        arb.raisons.extend(noyau.reasons)
        return pending("guard_review" if noyau.allowed else "guard_blocked")
    response = "\n".join(lignes)
    if rapportes:
        final = guard.check(response, q)
        if not final.allowed or final.review:
            return pending("guard_review" if final.allowed else "guard_blocked")
    arb.reponse = response
    arb.statut = "couvert_m10" if voie.m10_covered else "manhaj_sans_m10"
    return arb


def recherche_equilibree(question: str, search_fn: Callable[[str], List[Dict]],
                         registre: Optional[Dict] = None) -> Arbitrage:
    """Générer des requêtes équilibrées, interroger le backend, arbitrer.

    Un backend en panne n'interrompt pas le traitement (I2) : l'arbitrage
    se fait sur les résultats obtenus ; sans aucun résultat, la position du
    manhaj reste la réponse (les avis divergents sont simplement absents)."""
    registre = registre or charger_registre()
    q = ensure_str(question)
    domaine = manhaj.build_reasoning_pathway(q).domain
    resultats: List[Dict] = []
    for requete in requetes_equilibrees(q, domaine, registre):
        try:
            resultats += list(search_fn(requete) or [])
        except Exception:
            # un backend en panne ne doit pas tout faire tomber
            continue
    return arbitrer(q, resultats, registre)

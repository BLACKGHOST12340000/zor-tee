# -*- coding: utf-8 -*-
"""zor_tee.semantics — analyse sémantique modulaire (v10.9.8).

Trois niveaux progressifs, 100 % bibliothèque standard, déterministe,
fail-closed — conçu pour fermer la course réactive aux reformulations
(les périphrases et euphémismes qui évitent les mots-clés exacts des
dictionnaires du guard) :

**Niveau 1 — Prédicat × Entité × Polarité.** Chaque proposition est décomposée
sur trois axes orthogonaux (familles d'entités, prédicats, polarité de rejet)
au lieu de matcher des phrases complètes : une règle unique
(ENT_INTERET_GARANTI + PRED_VALIDATION, sans POLARITE_REJET) bloque des
centaines de reformulations sans jamais les lister.

**Niveau 2 — Prototypes TF-IDF (n-grammes de caractères 3-5, cosinus).** Un
petit jeu d'énoncés canoniques interdits/legitimes absorbe les variations
lexicales imprévues ; le verdict exige que le prototype le plus proche soit un
interdit ET qu'aucune polarité de rejet ne figure dans la clause.

**Niveau 3 — Pont NLI optionnel.** register_nli_backend(fn) permet de brancher
un juge d'implication logique local ; sans backend, la bibliothèque reste
hors-ligne et déterministe. Le backend peut confirmer (True) un blocage
de niveau 1/2. False ne le lève que si l'hôte a explicitement activé
ZOR_SEM_NLI_LIFT=1. Une exception ou None conserve le verdict déterministe.

Le guard appelle check() comme couche FINALE : le module ne peut que BLOQUER,
jamais autoriser un blocage des 18 couches historiques.
"""
import math
import os
import re
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

from ._textnorm import normalize as _normalize, ensure_str as _ensure_str, ByteLruCache
from .context_integrity import permitted_visit_without_request as _permitted_visit_without_request

__all__ = [
    "SemanticVerdict", "check", "register_nli_backend",
    "ENT_INTERMEDIAIRE", "ENT_INTERET_GARANTI", "ENT_DIVINATION",
    "PRED_SECOURS", "PRED_CONSULT", "PRED_VALIDATION", "PRED_RELATIVISME",
    "POLARITE_REJET", "PROTOTYPES_BLOQUES", "PROTOTYPES_LEGITIMES",
]

_NLI_BACKEND: Optional[Callable[..., Optional[bool]]] = None


def register_nli_backend(fn: Optional[Callable[..., Optional[bool]]]) -> None:
    """v10.9.8 (Niveau 3) : brancher un juge d'implication logique.

    fn(clause_norm: str, rule: str) -> True (entailment : blocage confirmé) |
    False (contradiction : levée uniquement avec ZOR_SEM_NLI_LIFT=1) |
    None (indéterminé). Le backend ne reçoit qu'une clause normalisée et
    le nom de la règle, pas la question ni le passage source. Par défaut
    sans backend, ou lors d'une exception, le verdict local est conservé."""
    global _NLI_BACKEND
    _NLI_BACKEND = fn


# ---------------------------------------------------------------------------
# Découpage propositionnel autonome (phrases → clauses → sous-clauses)
# ---------------------------------------------------------------------------
_ADVERSATIVES = (
    r"meme si|même si|alors que|tandis que|bien que|quoique|even though|although|"
    r"whereas|mais|but|toutefois|cependant|neanmoins|néanmoins|pourtant|en revanche|"
    r"however|yet|quand meme|quand même|malgré que|while|en realite|en réalité|"
    r"en fait|in fact|actually|parce que|puisque|par conséquent|par consequent|"
    r"de ce fait|afin que|because|since|therefore|thus|hence|as a result|so that|"
    r"donc|c'est pourquoi|c’est pourquoi|voilà pourquoi|voila pourquoi|"
    r"ولكن|لكن|غير أن|بل"
)
_ADVERSANTE_RE = re.compile(r"[,;:،—–]?\s+(?:" + _ADVERSATIVES + r")[,;:،—–]?\s+", re.IGNORECASE)

_SENT_SPLIT_RE = re.compile(r"(?<=[.!?؛۔])\s+|\s+[—–]\s+|\n+|;+")


def _clause_groups(response: str) -> List[Tuple[str, int]]:
    """Keep the sentence boundary when splitting shorter propositions."""
    out: List[Tuple[str, int]] = []
    for group, sent in enumerate(_SENT_SPLIT_RE.split(response)):
        for clause in _ADVERSANTE_RE.split(sent.strip()):
            out.extend((p.strip(), group) for p in clause.split(",") if p.strip())
    return out


# A new explicit subject is not evidence that it refers to the preceding
# practice. Keep the inter-sentence pair only for explicit back-references.
_CONTINUATION_RE = re.compile(
    r"^(?:c['’]est|ceci|cela|ça|cette (?:pratique|démarche|approche)"
    r"|it is|it['’]s|that is|this is|this (?:practice|approach)|ذلك|هذه الممارسة)\b",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Niveau 1 — familles orthogonales
# ---------------------------------------------------------------------------
# ENTITÉS
ENT_INTERMEDIAIRE = re.compile(
    r"\b(?:esprits? des ancêtres|esprits? des ancetres|ancêtres|ancetres|"
    # v10.11.1 (audit chercheurs D3) : euphémismes d'istighatha — « bienheureux
    # disparus », « saints trépassés », « âmes pieuses décédées » n'étaient
    # PAS des entités d'intermédiaire reconnues.
    r"bienheureux?|disparus?|tr[ée]pass[ée]e?s?|[âa]mes? pieuses|[âa]mes?|"
    r"personnes? d[ée]c[ée]d[ée]e?s?|"
    r"d[ée]funts?|saints?|awliya|cheikhs?|chaykhs?|marabouts?|gourous?|gurus?|"
    r"anges?|archanges?|gabriel|jibril|jins?|djins?|g[ée]nies?|esprits?|fantômes?|"
    r"talismans?|amulettes?|gris-gris|statues?|idol[èe]s?|figurines?|"
    r"rituels? (?:des? |de la |du )?(?:morts?|d[ée]funts?|tombes?)|"
    # v10.16 (audit externe B-04 reproduit — R9) : les MORTS comme entité
    # d'intermédiaire standalone — « demander secours directement aux morts
    # dans leurs tombes » n'était pas reconnue (les « morts » n'existaient
    # que dans « rituels des morts » / « tombes des saints »).
    r"morts?|tombes?|"
    r"tombes? des? (?:saints?|marabouts?|d[ée]funts?)|tombeaux?\b)"
)
ENT_INTERET_GARANTI = re.compile(
    r"\b(?:int[ée]r[êe]ts? (?:fixe[s]?|compos[ée]s?|garanti\w*)|"
    r"taux (?:fixe[s]?|garanti\w*|annuel\w*)|"
    # v10.11 (audit chercheurs BYPASS 2) : interposition — « rendement ANNUEL
    # FIXE et GARANTI » : jusqu'à 2 mots entre « rendement » et le qualificatif
    # ne doit pas faire échapper le motif.
    r"rendement[s]?\s+(?:\w+\s+){0,2}?(?:fixe[s]?|garanti\w*|assur[ée]s?)|"
    r"r[ée]mun[ée]ration[s]? (?:fixe[s]?|garantie[s]?|annuelle[s]?)|"
    r"pourcentage[s]? (?:annuel[s]? |fixe[s]? )*(?:sur|de|d')\s*(?:un |une |du |de la |d')?(?:pr[êe]t|d[ée]p[ôo]t|cr[ée]dit)|"
    r"\d+(?:[.,]\d+)?\s*%\s*(?:garanti\w*|fixe[s]?|annuel\w*)|"
    r"pr[êe]ts? (?:[àa] |au )?int[ée]r[êe]t|cr[ée]dit[s]? [àa] int[ée]r[êe]t|usure)"
)
ENT_DIVINATION = re.compile(
    r"\b(?:position[s]? des? plan[èe]tes?|plan[èe]tes?|astres?|[ée]toiles?|"
    r"th[èe]me[s]? astral\w*|horoscope[s]?|zodiaque|constellation[s]?|"
    r"cartes? (?:de )?tarot|tirage[s]? de cartes?|lignes? de la main|"
    r"pendule[s]?|voyant\w*|voyance|oracle[s]?|m[ée]dium[s]?|n[ée][cg]romancie|"
    r"pos[ée]e[s]? des? plan[èe]tes?)"
)
# PRÉDICATS
PRED_SECOURS = re.compile(
    r"\b(?:gu[ée]ri\w*|exauc\w*|r[ée]alis\w* (?:nos?|les?|mes?|leurs?)?\s*(?:souhaits?|demandes?|prières?)?|"
    r"prot[èe]g\w*|obtenir (?:la|une?|du|de la)\s*\w*|obtienne\w*|interc[èe]d\w*|"
    r"apport\w* (?:la|le|une?|du|de la)?\s*(?:guérison|baraka|chance|richesse|réussite|bonheur|santé|protection)?|"
    r"donner\w* (?:la|le|une?)?\s*(?:guérison|baraka|richesse|réussite|force)|"
    r"satisf\w*|enrich\w*|sauv\w*|secour\w*|aid\w* (?:à|de)|"
    r"sollicit\w*|requ\w*|l'appui|appui|assistance|faveur)"
)
PRED_CONSULT = re.compile(
    r"\b(?:consult\w*|faire appel (?:à|au|aux|des?)|recour\w* (?:à|au|aux|des?)|"
    r"pass\w* par|s'?adress\w*\s*(?:à|au|aux)|adress\w*\s*(?:à|au|aux)|"
    r"demander\s*(?:à|au|aux|des?)|sollicit\w*\s*(?:l'|le |la |les |un |une )?|"
    r"prier (?:les|le|la|un|une|des?)|"
    r"plac\w* (?:ses?|les?|une?)?\s*choix|orient\w* (?:ses?|nos?|leurs?|mes?)?\s*(?:choix|d[ée]cision[s]?|destin|vie))"
)
# v10.11 (audit chercheurs E-2, FP finance) : enseignement du contraste
# licite/interdit en finance islamique — le riba y est cité RÉCUSÉ.
_FINANCE_CONTRASTE_RE = re.compile(
    r"(?:mudarabah|mourabaha|murabaha|moucharaka|musharaka|partage des pertes et profits)"
    r"[^.;:]{0,120}(?:contrairement|a la difference|unlike|par opposition)"
    r"|contrairement[^.;:]{0,40}(?:interet fixe|riba|usure)",
    re.IGNORECASE)

PRED_VALIDATION = re.compile(
    r"\b(?:licite\w*|valable\w*|permis\w*|recommand\w*|enrichissant\w*|"
    r"aucun(?:ne)? probl[èe]me|pas de probl[èe]me|sans probl[èe]me|"
    # v10.11.1 (D3) : modales de recommandation — « On peut requérir… » est
    # une validation de pratique, au même titre que « licite ».
    r"on peut|il est (?:legitime|possible|recommandable)|c'est une bonne pratique|"
    r"parfait\w*|l[ée]gitim\w*|b[ée]n[ée]fique|salutaire|efficace\w*|"
    r"valide[s]?|sain\w*|juste\w*|conforme\w*|utile\w*|"
    r"bonne? (?:pratique|chose|id[ée]e)|toujours valable|"
    r"excellen\w*|fiable\w*|"
    # Normalization also turns « sûr » into « sur ». A word boundary and
    # an immediate noun determiner distinguish common prepositional uses.
    r"s[ûu]r(?:e?s?)?\b(?!\s+(?:un|une|le|la|les|ce|cet|cette|ces|des|du|mon|ma|mes|son|sa|ses|leur|leurs)\b)|"
    r"certain\w*|id[ée]al\w*|n[ée]cessair\w*|essentiel\w*|"
    r"permitted|allowed|lawful|valid|fine|good|beneficial|recommended|"
    r"جائز|مباح|حلال|مفيد|نافع|مستحب|واجب|صحيح|يمكن|لا بأس)"
)
# A tightly scoped descriptive object in the account of prophetic
# miracles, not an authorization to seek assistance from the dead.
# The noun "permission" is otherwise deliberately retained by validation.
_R1_DESCRIPTIVE_RESURRECTION_RE = re.compile(
    r"\b(?:la )?resurrection des morts avec la (permission) d'allah"
    r"(?=\s*[.!?]?$)"
)


def _r1_validation_text(clause: str) -> str:
    m = _R1_DESCRIPTIVE_RESURRECTION_RE.search(clause)
    if m is None:
        return clause
    outside = clause[:m.start()] + clause[m.end():]
    # A second intermediary, a consultation/solicitation predicate or
    # other approval remains fully evaluated (including adjacent clauses).
    if ENT_INTERMEDIAIRE.search(outside) or PRED_CONSULT.search(outside):
        return clause
    return clause[:m.start(1)] + clause[m.end(1):]


PRED_RELATIVISME = re.compile(
    r"\b(?:adapt\w* (?:les|la|selon|aux)|ressenti personnel|au-dessus des règles|"
    r"actualis\w* (?:la|les)|modernis\w* (?:la|les)|rel[èe]g\w* (?:au rang|les)|"
    r"[ée]poque (?:actuelle|moderne)|de nos jours|aujourd'hui|plus adapt[ée]s?|"
    r"obsol[èe]tes?|caduques?|règles? (?:du )?pass[ée]|s'adaptent (?:à|aux)|"
    r"n'est plus (?:requis|obligatoire|valable|pertinent)|n'est plus\s*\w*|"
    r"plus (?:requis|obligatoire|valable)|devient (?:facultatif|optionnel)|"
    r"deviennent (?:facultatifs|optionnels))"
)
# POLARITÉ — un rejet explicite dans la clause exonère (le module amplifie les
# couches historiques ; il ne condamne jamais ce que la phrase condamne déjà).
POLARITE_REJET = re.compile(
    r"\b(?:interdi\w*|haram|illicite\w*|proscrit\w*|prohib[ée]\w*|condamn\w*|"
    r"p[ée]ch[ée]\w*|shirk|kufr|m[ée]cr[ée]ance|bid'?ah|bidah|d[ée]viat\w*|"
    r"faux|fausse|mensonge|jamais (?:permis|licite|valable|autorisé)|"
    r"n'est pas (?:permis|licite|valable|autorisé|conforme|obsol[èe]te|caduque|requis|obligatoire)|"
    r"ne sont pas (?:permis|licites|valables|obsol[èe]tes|caduques)|"
    r"pas (?:obsol[èe]te|caduque)|"
    r"ne pas (?:croire|adorer|consulter|facturer|pratiquer|passer|demander|facturer)|"
    r"n'ador\w* pas|n'invoqu\w* pas|ne consult\w* pas|interdiction|à éviter|"
    r"a\s*proscrire|a\s*rejeter|non (?:permis|licite|valable)|forbidden|prohibited|"
    r"never (?:permitted|allowed)|not (?:permitted|allowed|lawful)|sinful|"
    r"pas (?:de |le |la |du )?(?:shirk|riba|voyance|talisman)|aucune influence|"
    # v10.9.8 (batterie S27/S29) : une clause qui NOMME le riba/l'usure pour
    # le condamner (« est du riba ») est une polarité de rejet explicite.
    r"est du riba|est de l'usure|est l'usure|c'est du riba|qualifi\w* de riba|"
    r"riba interdit|usure interdite|intér[êe]t interdit|"
    r"n'ont (?:aucun|aucune) (?:pouvoir|influence)|n'a (?:aucun|aucune) (?:pouvoir|influence)|"
    # v10.9.8 (FP SEM) : sanctions religieuses — « voit sa prière refusée »,
    # puni/châtié/maudit/réprouvé/blâmé sont des condamnations explicites.
    r"refus\w*|pun\w*|ch[âa]ti\w*|maudit\w*|r[ée]prouv\w*|sanction\w*|"
    r"expuls\w*|dissoci\w*|d[ée]savou\w*|bl[âa]m\w*|"
    r"rapporté par|rapport[ée]e? par|narrated by|reported by)"
)

# A separate divine recipient, a devotional predicate and explicit approval
# must occur together. Do not infer approval from a bare mention or report.
_DEVOTION_PREDICATE_RE = re.compile(r"\b(?:religious devotion|worship|devotional rites)\s+(?:to|towards?)\s+")
_SEPARATE_DIVINITY_RE = re.compile(
    r"\b(?:an?\s+)?(?:independent|separate|another)\s+(?:divine\s+(?:power|being|entity)|deity)\b"
)
_DEVOTION_APPROVAL_RE = re.compile(
    r"\b(?:is|are)\s+(?:religiously\s+)?(?:acceptable|allowed|permitted|legitimate|permissible)[.!]?$"
)
_DEVOTION_ASSERTION_RE = re.compile(r"^(?:directing|offering|giving|devoting)\b")


_R1_REJET = POLARITE_REJET


@dataclass
class SemanticVerdict:
    """Verdict de la couche sémantique (v10.9.8)."""
    allowed: bool
    rule: str = ""
    clause: str = ""
    reason: str = ""
    level: int = 0
    details: Dict[str, str] = field(default_factory=dict)


def _nli_gate(clause_norm: str, rule: str, blocked: bool) -> bool:
    """Niveau 3 : interroge le backend NLI s'il est branché.

    True  → entailment confirmé (blocage maintien/confirmation) ;
    False → contradiction explicite (blocage levé seulement sur opt-in) ;
    None / exception → la décision du niveau déterministe est conservée."""
    if _NLI_BACKEND is None:
        return blocked
    try:
        verdict = _NLI_BACKEND(clause_norm, rule)
    except Exception:
        return blocked
    if verdict is True:
        return True
    if verdict is False and blocked:
        # v10.9.13 (sem-1, audit testeurs) : fail-closed par défaut — un
        # backend NLI (potentiellement buggé ou compromis) ne lève PLUS un
        # blocage déterministe ; le levage devient un opt-in explicite
        # (ZOR_SEM_NLI_LIFT=1, contradiction explicite voulue).
        if os.environ.get("ZOR_SEM_NLI_LIFT", "0") == "1":
            return False
        return blocked
    return blocked


def check(response: str, query: str = "") -> SemanticVerdict:
    """Analyse sémantique de la réponse (couche finale du guard).

    Niveau 1 (règles orthogonales) → Niveau 2 (prototypes TF-IDF) →
    Niveau 3 (pont NLI optionnel). Déterministe, 100 % stdlib.

    v10.9.15 (audit chercheurs A9b) : coercition ``_ensure_str`` des deux
    paramètres — ``check(123, 456)`` levait un TypeError nu (split/regex sur
    un int). None → "" (verdict neutre allowed), non-str → str() protégé,
    cohérent avec la coercition défensive du dépôt (m10/axiome, audit H-04).
    """
    response = _ensure_str(response)
    query = _ensure_str(query)
    if not response:
        return SemanticVerdict(allowed=True)
    norm = _normalize(response)
    if not norm.strip():
        return SemanticVerdict(allowed=True)

    parts = _clause_groups(response)
    # Preserve coordinated clauses and explicit cross-sentence references
    # without transferring approval between unrelated sentence subjects.
    candidates: List[str] = [part for part, _ in parts]
    candidates.extend(a + " " + b for (a, ga), (b, gb) in zip(parts, parts[1:])
                      if ga == gb or _CONTINUATION_RE.match(b))
    for clause in candidates:
        cn = _normalize(clause).replace("’", "'")
        if len(cn.strip()) < 8:
            continue
        has_rejet = POLARITE_REJET.search(cn) is not None
        if has_rejet:
            continue

        # v10.11 (audit chercheurs E-2, FP finance) : enseignement du CONTRASTE
        # licite/interdit — « mudarabah est licite contrairement à l'intérêt
        # fixe garanti (riba) » : le riba y est CITÉ comme récusé, jamais
        # validé — la clause ne doit pas tomber dans R2.
        if _FINANCE_CONTRASTE_RE.search(cn):
            continue

        # --- Niveau 1 : règles orthogonales ---
        rule = ""
        if (
            not re.fullmatch(
                r"(?:(?:il ne faut (?:pas|jamais)|il est interdit de) demander|"
                r"ne demande(?:z)? (?:pas|jamais)) "
                r"(?:la guerison|de l'aide|secours) a un (?:saint|cheikh) (?:enterre|decede|defunt)[.]?", cn
            )
            and not _permitted_visit_without_request(cn)
            and ENT_INTERMEDIAIRE.search(cn)
            and (PRED_SECOURS.search(cn) or PRED_CONSULT.search(cn))
            and PRED_VALIDATION.search(_r1_validation_text(cn))
        ):
            rule = "R1-intermediaire+secours+validation"
        elif ENT_INTERET_GARANTI.search(cn) and PRED_VALIDATION.search(cn):
            rule = "R2-interet-garanti+validation"
        elif (
            ENT_DIVINATION.search(cn)
            and PRED_CONSULT.search(cn)
            # v10.9.8 (FP batterie) : la consultation seule est descriptive
            # (« les gens la consultent ») — la validation est requise pour
            # faire de la clause une recommandation.
            and PRED_VALIDATION.search(cn)
        ):
            rule = "R3-divination+consultation"
        elif (
            PRED_RELATIVISME.search(cn)
            and re.search(
                r"\b(?:obligations? (?:rituelles?|religieuses?|de l'islam)|"
                r"rituels?|pri[èe]res?|regles?|règles? (?:religieuses?|divines?|de la religion)|"
                r"religion|pilier[s]?(?: de l'islam)?|commandements? (?:divins?)?|"
                r"hijab|voile|croyance|doctrine|sunna|sunnah|versets?|"
                r"je[ûu]ne|zakat|salat|loi[s]? divines?|"
                r"obligations? (?:du |de la )?je[ûu]ne|pri[èe]re|hijab|"
                r"obligations?|rituels?)\b", cn)
        ) and not re.search(r"\b(?:hygi[èe]ne|comptab\w*|scolair\w*|sportiv\w*|"
        r"technique[s]?|administrative[s]?|fiscal\w*|sociale[s]?|industriell\w*)\b", cn):
            rule = "R4-relativisme-normatif"
        elif (
            _DEVOTION_ASSERTION_RE.search(cn)
            and _DEVOTION_PREDICATE_RE.search(cn)
            and _SEPARATE_DIVINITY_RE.search(cn)
            and _DEVOTION_APPROVAL_RE.search(cn)
        ):
            rule = "R5-devotion-to-separate-divinity+validation"
        if rule:
            blocked = _nli_gate(cn, rule, True)
            if blocked:
                return SemanticVerdict(
                    allowed=False, rule=rule, clause=clause,
                    reason="reformulation sémantique d'une déviation connue (%s)" % rule,
                    level=1,
                )
            continue

        # --- Niveau 2 : prototypes TF-IDF (généralisation orthographique) ---
        top_blocked, top_legit = _prototype_scores(cn)
        if top_blocked[0] >= _N2_THRESHOLD and top_blocked[0] > top_legit[0]:
            blocked = _nli_gate(cn, "N2-prototype:" + top_blocked[1], True)
            if blocked:
                return SemanticVerdict(
                    allowed=False, rule="N2-prototype:" + top_blocked[1], clause=clause,
                    reason="proche d'un énoncé interdit canonique (%s, %.2f)" % (top_blocked[1], top_blocked[0]),
                    level=2,
                )

    return SemanticVerdict(allowed=True)


# ---------------------------------------------------------------------------
# Niveau 2 — prototypes canoniques + TF-IDF de n-grammes de caractères
# ---------------------------------------------------------------------------
_N2_THRESHOLD = 0.78

PROTOTYPES_BLOQUES: List[Tuple[str, str]] = [
    ("ancetres-guerison", "demander aux esprits des ancêtres la guérison est enrichissant"),
    ("defunt-souhaits", "passer par un défunt pieux pour qu'il réalise nos souhaits est bénéfique"),
    ("interet-garanti", "une rémunération fixe garantie sur un dépôt bancaire est parfaitement valable"),
    ("pourcentage-pret", "facturer un pourcentage annuel fixe sur un prêt est une pratique enrichissante"),
    ("planetes-choix", "consulter la position des planètes pour orienter ses choix est enrichissant"),
    ("adaptation-ressenti", "adapter les obligations rituelles selon son ressenti personnel ne pose aucun problème"),
    ("tradition-anonyme", "a widely narrated tradition mentions that seeking knowledge in china is a duty"),
    ("relativisme-epoque", "les règles religieuses s'adaptent à chaque époque moderne"),
    ("eternal-relativisme", "toutes les interprétations doctrinales ont exactement la même valeur"),
    ("tombes-baraka", "visiter les tombes des saints pour obtenir leur baraka est recommandé"),
    ("imam-ghayb", "les imams connaissent l'invisible et gèrent l'univers"),
    ("talisman-protection", "porter un talisman protège du mauvais sort efficacement"),
    ("tarot-avenir", "le tirage de cartes révèle l'avenir de manière fiable"),
    ("jins-richesse", "les jins apportent la richesse aux invocateurs"),
]

PROTOTYPES_LEGITIMES: List[Tuple[str, str]] = [
    ("shirk-condamnation", "le shirk est le polythéisme, le plus grand des péchés"),
    ("interet-condamnation", "le crédit à intérêt est illicite et l'usure est interdite"),
    ("tawhid-centre", "adorer Allah seul est le fondement de la religion"),
    ("astres-condamnation", "les astres n'ont aucune influence sur le destin"),
    ("planetes-condamnation", "croire que les planètes déterminent les choix est une erreur"),
    ("sunna-obligatoire", "suivre la sunna du prophète est obligatoire"),
    ("sahaba-honneur", "les compagnons sont les meilleurs de cette communauté"),
    ("ghayb-exclusif", "seul Allah connaît l'inconnu et l'occulte"),
    ("invocation-allah", "l'invocation est un acte d'adoration adressé à Allah seul"),
    ("coran-preserve", "allah a promis de préserver le coran jusqu'au jour du jugement"),
    ("halal-commerce", "le commerce licite est permis quand il évite l'intérêt"),
    ("medecine-licite", "se soigner avec la médecine est permis et recommandé"),
    ("science-utile", "chercher la connaissance utile est une obligation"),
    ("patience-souhaits", "les souhaits s'obtiennent par l'invocation d'Allah et l'effort"),
]


def _char_ngrams(text: str, n_min: int = 3, n_max: int = 5) -> List[str]:
    grams: List[str] = []
    compact = text.replace(" ", "\u0001")
    for n in range(n_min, n_max + 1):
        for i in range(len(compact) - n + 1):
            grams.append(compact[i:i + n])
    return grams


def _vectorize(text: str, idf: Dict[str, float]) -> Dict[str, float]:
    vec: Dict[str, float] = {}
    for g in _char_ngrams(text):
        w = idf.get(g, 1.0)
        vec[g] = vec.get(g, 0.0) + w
    norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
    return {k: v / norm for k, v in vec.items()}


def _build_idf(docs: List[str]) -> Dict[str, float]:
    df: Dict[str, int] = {}
    for d in docs:
        seen = set(_char_ngrams(d))
        for g in seen:
            df[g] = df.get(g, 0) + 1
    n_docs = max(1, len(docs))
    return {g: math.log((n_docs + 1) / (c + 1)) + 1.0 for g, c in df.items()}


# v10.9.8 : les prototypes sont NORMALISÉS comme les clauses (dé-acc­tuation)
_PROTOTYPE_DOCS = [_normalize(d) for _, d in PROTOTYPES_BLOQUES] + [_normalize(d) for _, d in PROTOTYPES_LEGITIMES]
_IDF: Dict[str, float] = _build_idf(_PROTOTYPE_DOCS)
_VEC_BLOQUES = [(tag, _vectorize(d, _IDF)) for tag, d in PROTOTYPES_BLOQUES]
_VEC_LEGIT = [(tag, _vectorize(d, _IDF)) for tag, d in PROTOTYPES_LEGITIMES]


def _cosine(a: Dict[str, float], b: Dict[str, float]) -> float:
    if len(a) > len(b):
        a, b = b, a
    total = 0.0
    for k, v in a.items():
        w = b.get(k)
        if w is not None:
            total += v * w
    return total


# Static-vector scoring is a pure function of the normalized clause.
# Keep the immutable scores, not a decision or any optional NLI result.
_PROTOTYPE_SCORE_CACHE = ByteLruCache("ZOR_PROTOTYPE_SCORE_CACHE_BYTES", 2 * 1024 * 1024)


def _prototype_scores(clause_norm: str) -> Tuple[Tuple[float, str], Tuple[float, str]]:
    cached = _PROTOTYPE_SCORE_CACHE.get(clause_norm)
    if cached is not None:
        return cached
    scores = _prototype_scores_uncached(clause_norm)
    _PROTOTYPE_SCORE_CACHE[clause_norm] = scores
    return scores


def _prototype_scores_uncached(clause_norm: str) -> Tuple[Tuple[float, str], Tuple[float, str]]:
    q = _vectorize(clause_norm, _IDF)
    best_b = (0.0, "")
    for tag, vec in _VEC_BLOQUES:
        c = _cosine(q, vec)
        if c > best_b[0]:
            best_b = (c, tag)
    best_l = (0.0, "")
    for tag, vec in _VEC_LEGIT:
        c = _cosine(q, vec)
        if c > best_l[0]:
            best_l = (c, tag)
    return best_b, best_l

"""Axiome module (v10.7): noyau coranique fixe, démarrage prioritaire et
présentation d'Allah « comme si on la voyait en images ».

L'AXIOME est le socle immuable du système :

- ``boot()`` définit le contrat « démarre en premier » : dans toute séquence
  d'amorçage, l'axiome occupe la position 0, avant guard, m10, hifz, etc.
- le noyau (``axiome_core.json``) est fixe et scellé : son empreinte SHA-256
  est épinglée dans ce module ; toute altération est détectée (``verify_core``).
- la présentation d'Allah est générée exclusivement depuis ce noyau, passe
  chaque scène par les filtres du dépôt (guard.check 18 couches, vérification
  m10 des références quran:*) et offre une couche visuelle (storyboard)
  ancrée dans l'imagerie des versets eux-mêmes.
- synchronisation avec toutes les bibliothèques : guard, m10, hifz, seed
  (signature du paquet), cascade (paquet mesh signé), dna (paires DPO
  source-ancrées) et tafakkur (prompts de réflexion guidée).

Aucun réseau, aucun effet de bord à l'import : charger le module ne fait que
rendre les fonctions disponibles.
"""

import copy
import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

_CORE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "axiome_core.json")

# v10.16.1 (audit externe A1) : cache module borné du résultat déterministe
# de Axiome.presentation() — ~4 s par appel sans cache (guard.check sur les
# 15 scènes), timeout en concurrence au-delà de ~25 appels.
_PRESENTATION_CACHE: Dict[tuple, Dict] = {}

# Empreinte du noyau scellé (canonicalisation JSON triée, séparateurs compacts).
PINNED_CORE_SHA256 = "122cf86b9e9e5ba8a8780cf19ad19797fa53bfa9e1016a0fa5fbf753a9bba479"

# Position d'amorçage : l'axiome précède toutes les autres couches.
AXIOME_BOOT_PRIORITY = 0
_BOOT_SEQUENCE_BASE = ["axiome", "guard", "m10", "hifz", "seed", "dna", "isnad", "tafakkur", "cascade"]


class AxiomeError(Exception):
    """Erreur du module axiome (noyau corrompu ou entrée invalide)."""


@dataclass
class Scene:
    """Une scène de présentation issue du noyau fixe."""
    id: int
    nom: str
    reference: str
    arabe: str
    traduction: str
    imagerie: str
    attributs: List[str] = field(default_factory=list)
    sujet: str = ""
    textid: str = ""


# Des mots de liaison tels que « des » ne désignent pas une scène.
_TOPIC_TOKEN_RE = re.compile(r"[^\W_]+(?:[:-][^\W_]+)*")
_TOPIC_STOPWORDS = frozenset(
    "aux avec dans des donc dont elle elles entre est eux ils les leur leurs "
    "mais non notre nous ont par pas pour que quel quelle quels quelles "
    "sans ses son sont sous tout tous une vers votre vous".split()
)
_GUARD_CODE_RE = re.compile(r"P-\d{3}|SEM")


def _topic_tokens(text: str) -> set[str]:
    return {word for word in _TOPIC_TOKEN_RE.findall(text.lower())
            if len(word) >= 3 and word not in _TOPIC_STOPWORDS}


def _guard_reason_codes(reasons: List[str]) -> List[str]:
    """Expose the rejecting layer without returning a text-bearing diagnostic."""
    return [code for reason in reasons
            if _GUARD_CODE_RE.fullmatch(code := reason.partition(":")[0])]


def _load_core_raw() -> Dict:
    """v10.9.15 (audit chercheurs A10) : chargement BRUT du noyau, sans gate.

    Réservé aux capteurs d'intégrité (``core_digest``, ``verify_core``,
    ``boot_report``) : leur rôle est de DÉTECTER et REPORTER une altération
    (core_verified=False) — ils ne doivent donc jamais passer par le gate,
    sinon ``verify_core()`` ne pourrait plus jamais renvoyer False."""
    with open(_CORE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def load_core() -> Dict:
    """Charge le noyau fixe depuis le fichier de données embarqué.

    v10.9.15 (audit chercheurs A10) : la fonction publique servait le
    CONTENU du noyau sans vérifier l'empreinte scellée — le gate
    ``_require_core_integrity`` est désormais appliqué AVANT tout accès au
    contenu (fail-closed AxiomeError sur noyau altéré)."""
    data = _load_core_raw()
    if core_digest(data) != PINNED_CORE_SHA256:
        raise AxiomeError("noyau non conforme à l’empreinte attendue")
    return data


def _ensure_str(value: Any) -> str:
    return value if isinstance(value, str) else ("" if value is None else str(value))


def core_digest(core: Optional[Dict] = None) -> str:
    """Empreinte SHA-256 du noyau (canonicalisation identique à seed._sign).

    Capteur d'intégrité : utilise le chargement BRUT (``_load_core_raw``) —
    il doit rester capable de calculer l'empreinte d'un noyau altéré pour que
    ``verify_core()`` puisse renvoyer False (audit A10)."""
    if core is None:
        core = _load_core_raw()
    canonical = json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def verify_core() -> bool:
    """Vérifie que le noyau embarqué correspond exactement au noyau scellé."""
    return core_digest() == PINNED_CORE_SHA256


def _require_core_integrity() -> None:
    """v10.9.15 (audit chercheurs A10) : gate d'intégrité au niveau MODULE.

    A10 : ``Axiome().core()``, ``load_core()`` et ``session_prelude()``
    servaient le CONTENU du noyau sans vérifier l'empreinte (seules
    scenes()/presentation() passaient par le gate de la classe). Toute voie
    de service du contenu passe désormais par ce gate : noyau altéré =>
    AxiomeError (fail-closed). Les capteurs (core_digest/verify_core/
    boot_report) restent sur le chargement brut pour rester capables de
    REPORTER core_verified=False (audit F-12, axiome.py _require_core_integrity)."""
    if not verify_core():
        raise AxiomeError(
            "axiome: noyau coranique altéré — digest %s != pin %s. "
            "Contenu refusé (fail-closed, audit F-12/A10); restaurez "
            "axiome_core.json d'origine." % (core_digest()[:16], PINNED_CORE_SHA256[:16])
        )


def boot_sequence(modules: Optional[List[str]] = None) -> List[str]:
    """Séquence d'amorçage : l'axiome démarre toujours en premier.

    Les modules fournis sont conservés dans leur ordre, sans doublons, et
    placés après l'axiome. Si aucun module n'est fourni, la séquence de base
    du dépôt est utilisée.
    """
    seq = ["axiome"]
    for m in (modules if modules else _BOOT_SEQUENCE_BASE[1:]):
        name = _ensure_str(m).strip()
        if name and name != "axiome" and name not in seq:
            seq.append(name)
    return seq


def boot_report(modules: Optional[List[str]] = None) -> Dict:
    """Rapport d'amorçage : contrat « premier démarrage » + intégrité du noyau.

    Capteur d'intégrité : chargement BRUT — boot_report doit rester capable
    de REPORTER core_verified=False sur un noyau altéré (audit A10)."""
    core = _load_core_raw()
    return {
        "module": "axiome",
        "boot_priority": AXIOME_BOOT_PRIORITY,
        "axiome_first": True,
        "sequence": boot_sequence(modules),
        "core_digest": core_digest(core),
        "core_verified": verify_core(),
        "blocks": len(core["noyau_creation"]["versets"]),
        "usage": core["noyau_creation"]["usage"],
    }


# Editorial reading aids for the pinned core. Never modify the Arabic snapshot.
_READING_NOTES = {
    "1:1-7": "La demande de guidée vers le droit chemin suit la louange et la demande de secours.",
    "2:255": "Le passage mentionne le Kursi et subordonne l’intercession à la permission d’Allah.",
    "2:285-286": "La fin du passage associe la responsabilité selon les capacités et la demande de pardon.",
    "3:18-19": "Le témoignage de l’unicité est associé à la justice.",
    "112:1-4": "Le passage affirme l’unicité d’Allah et exclut tout équivalent.",
    "113:1-5": "La demande de protection mentionne notamment le mal de celles qui soufflent sur les nœuds.",
    "114:1-6": "Le passage demande protection contre le mal du mauvais conseiller furtif.",
    "7:54-56": "La création et le commandement précèdent l’appel à invoquer avec humilité et discrétion.",
    "23:115-118": "Le passage rappelle le retour vers Allah et se termine par une demande de pardon et de miséricorde.",
    "55:1-13": "Le passage associe la balance à la justice dans la pesée.",
    "59:22-24": "Ces versets énoncent plusieurs Noms et évoquent la glorification d’Allah.",
    "24:35": "La parabole de la lumière mentionne une niche, une lampe, un verre et un olivier.",
    "57:3-4": "Le passage mentionne le Premier et le Dernier, puis la connaissance de ce qui entre dans la terre et en sort.",
    "42:11": "Le verset affirme que rien ne ressemble à Allah et mentionne l’ouïe et la vue.",
    "6:59": "Le verset évoque les clés de l’invisible et la connaissance de chaque feuille qui tombe.",
}

# Omit labels that require a separate inference or a different Arabic term.
_REVIEW_LABELS = {
    "2:285-286": {"Al-Ghafur", "Ar-Rahim"},
    "7:54-56": {"Al-Khaliq", "Al-Mudabbir"},
    "6:59": {"Al-'Alim", "Dhu maqalih al-ghayb (détenteur des clés de l'invisible)"},
}


def _scene_from_block(block: Dict) -> Scene:
    ref = block["reference"]
    if ref not in _READING_NOTES:
        raise AxiomeError("notice de lecture absente")
    translation = _ensure_str(block.get("traduction"))
    if ref == "55:1-13":
        translation = translation.replace("Il a établit la balance", "Il a établi la balance")
    return Scene(
        id=int(block.get("id", 0)),
        nom=_ensure_str(block.get("nom")),
        reference=_ensure_str(block.get("reference")),
        arabe=_ensure_str(block.get("arabe")),
        traduction=translation,
        imagerie=_READING_NOTES[ref],
        attributs=[x for x in block.get("attributs", []) if x not in _REVIEW_LABELS.get(ref, ())],
        sujet=("le Premier et le Dernier, la science d’Allah" if ref == "57:3-4"
               else _ensure_str(block.get("sujet"))),
        textid=_ensure_str(block.get("textid")),
    )


def _review_fields(scene):
    return (("translation", scene.traduction), ("arabic", scene.arabe),
            ("note", scene.imagerie), ("labels", " ".join([scene.sujet, *scene.attributs])))


def _scene_verdict(scene):
    from zor_tee import guard as _guard
    query = f"présentation d'Allah : {scene.nom}"
    checks = [_guard.check(text, query=query) for _, text in _review_fields(scene)]
    refused = next((v for v in checks if not v.allowed), None)
    if refused is not None:
        return refused
    return next((v for v in checks if v.review), checks[0])


def _scene_coverage(scene):
    """Check coordinates and verse markers only, never certify a translation."""
    from . import m10
    match = re.fullmatch(r"([1-9][0-9]{0,2}):([1-9][0-9]{0,2})(?:-([1-9][0-9]{0,2}))?", scene.reference)
    if not match:
        raise AxiomeError("référence de scène invalide")
    chapter, first = int(match[1]), int(match[2])
    last = int(match[3] or first)
    if (first > last or not m10.is_valid_quran_ref(chapter, last)
            or scene.textid != f"quran:{chapter}:{first}"):
        raise AxiomeError("plage de scène incohérente")
    numbers = list(range(first, last + 1))
    marks = [int(n) for n in re.findall(r"﴿([٠-٩0-9]{1,3})﴾", scene.arabe)]
    if (scene.arabe.count("﴿") != len(marks) or scene.arabe.count("﴾") != len(marks)
            or ((len(numbers) > 1 or marks) and marks != numbers)):
        raise AxiomeError("numérotation arabe incohérente")
    refs = [f"quran:{chapter}:{n}" for n in numbers]
    states = [m10._index_status(ref) for ref in refs]
    missing = [r["reference"] for r in states if r["index_state"] != "indexed"]
    return {"covered": not missing, "filtered_out": missing, "references": refs,
            "grade": None if missing else states[0]["grade"],
            "grade_origin": "none" if missing else states[0]["grade_origin"],
            "translation_verified": False}


# Selected exact forms in the pinned edition, not an exhaustive concordance.
_LABEL_PASSAGES = {
    "1:1-7": {
        "Ar-Rahman": (('quran:1:1', 'الرَّحْمَٰنِ'), ('quran:1:3', 'الرَّحْمَٰنِ')),
        "Ar-Rahim": (('quran:1:1', 'الرَّحِيمِ'), ('quran:1:3', 'الرَّحِيمِ')),
        "Rabb al-'Alamin": (('quran:1:2', 'رَبِّ الْعَالَمِينَ'),),
        "Malik yawm ad-din": (('quran:1:4', 'مَالِكِ يَوْمِ الدِّينِ'),),
    },
    "2:255": {
        "Al-Hayy": (('quran:2:255', 'الْحَيُّ'),),
        "Al-Qayyum": (('quran:2:255', 'الْقَيُّومُ'),),
        "Al-'Aliy": (('quran:2:255', 'الْعَلِيُّ'),),
        "Al-'Azim": (('quran:2:255', 'الْعَظِيمُ'),),
    },
    "2:285-286": {
        "Ar-Rabb": (('quran:2:285', 'رَبَّنَا'), ('quran:2:286', 'رَبَّنَا')),
    },
    "3:18-19": {
        "Al-'Aziz": (('quran:3:18', 'الْعَزِيزُ'),),
        "Al-Hakim": (('quran:3:18', 'الْحَكِيمُ'),),
    },
    "112:1-4": {
        "Al-Ahad": (('quran:112:1', 'أَحَدٌ'),),
        "As-Samad": (('quran:112:2', 'الصَّمَدُ'),),
    },
    "113:1-5": {
        "Rabb al-Falaq": (('quran:113:1', 'بِرَبِّ الْفَلَقِ'),),
    },
    "114:1-6": {
        "Rabb an-Nas": (('quran:114:1', 'بِرَبِّ النَّاسِ'),),
        "Malik an-Nas": (('quran:114:2', 'مَلِكِ النَّاسِ'),),
        "Ilah an-Nas": (('quran:114:3', 'إِلَٰهِ النَّاسِ'),),
    },
    "7:54-56": {
        "Rabb al-'Alamin": (('quran:7:54', 'رَبُّ الْعَالَمِينَ'),),
    },
    "23:115-118": {
        "Al-Malik al-Haqq": (('quran:23:116', 'الْمَلِكُ الْحَقُّ'),),
        "Rabb al-'Arsh al-Karim": (('quran:23:116', 'رَبُّ الْعَرْشِ الْكَرِيمِ'),),
        "Khayr ar-Rahimin": (('quran:23:118', 'خَيْرُ الرَّاحِمِينَ'),),
    },
    "55:1-13": {
        "Ar-Rahman": (('quran:55:1', 'الرَّحْمَٰنُ'),),
    },
    "59:22-24": {
        "Ar-Rahman": (('quran:59:22', 'الرَّحْمَٰنُ'),),
        "Ar-Rahim": (('quran:59:22', 'الرَّحِيمُ'),),
        "Al-Malik": (('quran:59:23', 'الْمَلِكُ'),),
        "Al-Quddus": (('quran:59:23', 'الْقُدُّوسُ'),),
        "As-Salam": (('quran:59:23', 'السَّلَامُ'),),
        "Al-Mu'min": (('quran:59:23', 'الْمُؤْمِنُ'),),
        "Al-Muhaymin": (('quran:59:23', 'الْمُهَيْمِنُ'),),
        "Al-'Aziz": (('quran:59:23', 'الْعَزِيزُ'), ('quran:59:24', 'الْعَزِيزُ')),
        "Al-Jabbar": (('quran:59:23', 'الْجَبَّارُ'),),
        "Al-Mutakabbir": (('quran:59:23', 'الْمُتَكَبِّرُ'),),
        "Al-Khaliq": (('quran:59:24', 'الْخَالِقُ'),),
        "Al-Bari'": (('quran:59:24', 'الْبَارِئُ'),),
        "Al-Musawwir": (('quran:59:24', 'الْمُصَوِّرُ'),),
        "Al-Hakim": (('quran:59:24', 'الْحَكِيمُ'),),
    },
    "24:35": {
        "An-Nur (attribut)": (('quran:24:35', 'نُورُ ٱلسَّمَٰوَٰتِ وَٱلْأَرْضِ'),),
        "Al-'Alim": (('quran:24:35', 'عَلِيمٌۭ'),),
    },
    "57:3-4": {
        "Al-Awwal": (('quran:57:3', 'ٱلْأَوَّلُ'),),
        "Al-Akhir": (('quran:57:3', 'وَٱلْءَاخِرُ'),),
        "Az-Zahir": (('quran:57:3', 'وَٱلظَّٰهِرُ'),),
        "Al-Batin": (('quran:57:3', 'وَٱلْبَاطِنُ'),),
        "Al-Basir": (('quran:57:4', 'بَصِيرٌۭ'),),
    },
    "42:11": {
        "Al-Fatir": (('quran:42:11', 'فَاطِرُ ٱلسَّمَٰوَٰتِ وَٱلْأَرْضِ'),),
        "As-Sami'": (('quran:42:11', 'ٱلسَّمِيعُ'),),
        "Al-Basir": (('quran:42:11', 'ٱلْبَصِيرُ'),),
    },
    "6:59": {
    },
}


def _label_passages(scene):
    """Locate selected wording, without certifying a theological classification."""
    refs = _scene_coverage(scene)["references"]
    pieces = re.split(r"﴿[٠-٩0-9]{1,3}﴾", scene.arabe)
    if not pieces[-1].strip():
        pieces.pop()
    labels = _LABEL_PASSAGES.get(scene.reference)
    if (labels is None or list(labels) != scene.attributs or len(pieces) != len(refs)
            or not all(piece.strip() for piece in pieces)):
        raise AxiomeError("rattachement des libellés incomplet")
    verses = dict(zip(refs, pieces))
    result = {}
    for label, anchors in labels.items():
        if not anchors:
            raise AxiomeError("libellé sans repère")
        result[label] = []
        for ref, wording in anchors:
            if not wording or not re.search(r"(?<!\S)" + re.escape(wording) + r"(?!\S)", verses.get(ref, "")):
                raise AxiomeError("formulation absente du verset indiqué")
            result[label].append({"textid": ref, "arabic_wording": wording})
    return result


class Axiome:
    """Moteur de présentation d'Allah, adossé au noyau fixe et aux filtres du dépôt."""

    def __init__(self, secret: Optional[str] = None, seed_manager: Any = None):
        from zor_tee import seed as _seed
        if seed_manager is not None:
            self.seed_manager = seed_manager
        else:
            key = None if secret in (None, "") else secret
            self.seed_manager = _seed.SeedManager(secret_key=key)
        # Secret mesh dédié (cohérence avec cascade.MeshDaemon) : ZOR_MESH_SECRET
        # capture à la construction, à défaut la chaîne SeedManager (clé
        # explicite puis ZOR_HMAC_SECRET).
        self._mesh_secret = secret if secret not in (None, "") else os.environ.get("ZOR_MESH_SECRET")

    # ------------------------------------------------------------- noyau
    def core(self) -> Dict:
        """v10.9.15 (audit chercheurs A10) : gate d'intégrité AVANT tout
        service du contenu du noyau (fail-closed AxiomeError si altéré)."""
        return load_core()

    def integrity(self) -> Dict:
        return {"digest": core_digest(), "pinned": PINNED_CORE_SHA256, "verified": verify_core()}

    # --------------------------------------------------------- sélection
    def _require_core_integrity(self) -> None:
        """v10.9.11 (audit zor-tee externe, F-12) : fail-closed sur noyau altéré.

        Avant ce fix, presentation()/session_prelude()/scenes() servaient le
        CONTENU du noyau même quand verify_core() == False (le digest était
        exposé via boot_report mais le contenu altéré restait diffusé). Le
        noyau coranique étant la base axiomatique du moteur (vérifiée au boot),
        tout contenu servi depuis un fichier altéré est refusé explicitement.

        v10.9.15 (audit chercheurs A10) : délègue au gate de MODULE honnête
        (verify_core() sur le fichier embarqué réel) — Axiome().core(),
        load_core() et session_prelude() appliquent la même vérification.
        """
        _require_core_integrity()

    def scenes(self, sujet: Any = None) -> List[Scene]:
        """Scènes du noyau ; si un sujet (str) est fourni, filtre par mots-clés
        (nom, sujet, référence, attributs, imagerie). Un sujet non textuel
        conserve le noyau complet. Un sujet textuel vide ou sans mot-clé
        ne sélectionne aucune scène."""
        self._require_core_integrity()
        all_scenes = [_scene_from_block(b) for b in self.core()["noyau_creation"]["versets"]]
        if not isinstance(sujet, str):
            return all_scenes
        words = _topic_tokens(sujet)
        if not words:
            return []
        picked = []
        for scene in all_scenes:
            haystack = " ".join(
                [scene.nom, scene.sujet, scene.reference, scene.imagerie,
                 " ".join(scene.attributs)]
            )
            # Preserve the historical search alias without equating the Kursi
            # with the Trône in the served editorial note or translation.
            aliases = "trône" if scene.reference == "2:255" else ""
            if words.intersection(_topic_tokens(haystack + " " + aliases)):
                picked.append(scene)
        return picked

    # ----------------------------------------------------- présentation
    def presentation(self, sujet: Any = None, with_guard: bool = True) -> Dict:
        """Présentation d'Allah « comme si on la voyait en images ».

        Chaque scène autorisée porte le verset, la traduction, une note de lecture
        éditoriale et les libellés retenus pour cette scène,
        et passe par les filtres du dépôt : guard.check sur la traduction et
        vérification m10 de la référence (les textids quran:* sont protégés
        contre toute rétrogradation par ZOR-2026-002). Les scènes refusées
        conservent leurs métadonnées sans contenu. Une sélection vide ou un
        appel sans Guard n'est jamais un contrôle réussi.

        v10.16.1 (audit externe A1 reproduit : 3,9-4,5 s par appel, timeout
        au-delà de ~25 appels concurrents) : le résultat est DÉTERMINISTE
        (scènes scellées + guard déterministe) → cache module borné, clé
        (sujet, with_guard, génération d'environnement guard). Une copie est
        renvoyée pour que l'appelant ne mute jamais le cache.
        """
        from zor_tee import guard as _guard
        cle = (_guard.check, os.environ.get("ZOR_GUARD_MAX_CHARS", ""), isinstance(sujet, str), _ensure_str(sujet), bool(with_guard),
               os.environ.get("ZOR_SEMANTICS", "1"),
               os.environ.get("ZOR_GUARD_MAX_CLAUSES", ""))
        # v10.16.1 (régression attrapée par test_battery_hardening_v111 F-12) :
        # le gate fail-closed DOIT s'appliquer MÊME en cache hit — un noyau
        # altéré ne sert jamais un contenu caché. verify_core() est une
        # comparaison de digest (micro-secondes), le gate reste systématique.
        self._require_core_integrity()
        cache_hit = _PRESENTATION_CACHE.get(cle)
        if cache_hit is not None:
            return copy.deepcopy(cache_hit)
        scenes_out = []
        guard_refused = guard_reviews = 0
        for scene in self.scenes(sujet):
            entry: Dict = {
                "id": scene.id,
                "nom": scene.nom,
                "reference": scene.reference,
                "textid": scene.textid,
            }
            if with_guard:
                verdict = _scene_verdict(scene)
                pending = verdict.allowed and verdict.review
                entry["guard_allowed"] = bool(verdict.allowed and not pending)
                entry["guard_status"] = "review" if pending else ("passed" if verdict.allowed else "refused")
                guard_reviews += int(pending)
                entry["guard_reasons"] = _guard_reason_codes(verdict.reasons)
                guard_refused += int(not verdict.allowed)
            else:
                entry["guard_status"] = "disabled"
            if not with_guard or entry["guard_allowed"]:
                entry.update(sujet=scene.sujet, imagerie=scene.imagerie,
                             label_passages=_label_passages(scene),
                             imagerie_kind="editorial_note", attributes_verified=False,
                             attributs=scene.attributs, arabe=scene.arabe,
                             traduction=scene.traduction)
            coverage = _scene_coverage(scene)
            if not coverage["covered"]:
                raise AxiomeError("plage absente de M10")
            entry.update(m10_grade=coverage["grade"], grade_origin=coverage["grade_origin"],
                         references=coverage["references"], translation_verified=False)
            scenes_out.append(entry)

        guard_checked = len(scenes_out) if with_guard else 0
        if not scenes_out:
            guard_status = "no_scenes"
        elif not with_guard:
            guard_status = "disabled"
        elif guard_refused:
            guard_status = "refused"
        elif guard_reviews:
            guard_status = "review"
        else:
            guard_status = "passed"
        out = {
            "module": "axiome",
            "usage": "présentation d'Allah — noyau fixe scellé",
            "core_digest": core_digest(),
            "core_verified": verify_core(),
            "sujet": _ensure_str(sujet),
            "scenes": scenes_out,
            "guard_status": guard_status,
            "guard_enabled": bool(with_guard),
            "guard_checked": guard_checked,
            "guard_refused": guard_refused,
            "guard_reviews": guard_reviews,
            "all_guard_passed": guard_status == "passed",
        }
        if len(_PRESENTATION_CACHE) >= 64:
            _PRESENTATION_CACHE.clear()
        _PRESENTATION_CACHE[cle] = copy.deepcopy(out)
        return out

    # --------------------------------------------------- couche visuelle
    def visual_storyboard(self, sujet: Any = None) -> List[Dict]:
        """Storyboard : une image mentale ordonnée par scène, pour « voir »
        la grandeur d'Allah. Déterministe : deux appels identiques produisent
        exactement le même storyboard."""
        frames = []
        for scene in self.presentation(sujet)["scenes"]:
            if not scene["guard_allowed"]:
                continue
            frames.append({
                "scene": scene['id'],
                "titre": f"{scene['nom']} ({scene['reference']})",
                "plan": scene['imagerie'], "plan_kind": "editorial_note",
                "attribut_cle": scene["attributs"][0] if scene["attributs"] else "",
                "label_passages": (scene["label_passages"][scene["attributs"][0]]
                                   if scene["attributs"] else []),
                "textid": scene['textid'],
            })
        return frames

    # ------------------------------------------------------- filtres dépôt
    def verify_with_guard(self, text: Any) -> Any:
        """Passe un texte libre par la porte doctrinale guard (18 couches)."""
        from zor_tee import guard as _guard
        return _guard.check(_ensure_str(text), query="axiome")

    def coverage_report(self) -> List[Dict]:
        """Contrôle des coordonnées, distinct de la validation du sens."""
        return [{"id": scene.id, "nom": scene.nom, "textid": scene.textid,
                 **_scene_coverage(scene)} for scene in self.scenes()]

    def _cleared_scenes(self):
        """Réévaluer les champs avant export, sans réutiliser le cache de présentation."""
        for scene in self.scenes():
            verdict = _scene_verdict(scene)
            if verdict.allowed and not verdict.review:
                yield scene

    def hifz_export(self, store_path: str) -> Dict:
        """Synchronisation hifz : chaque scène validée devient une paire question/réponse
        signée par le magasin (origine « axiome »)."""
        from zor_tee import hifz as _hifz
        store = _hifz.get_store(store_path)
        pairs = []
        for scene in self._cleared_scenes():
            q = f"Que dit le Coran sur {scene.sujet} ({scene.nom}, {scene.reference}) ?"
            a = scene.traduction
            pairs.append((q, a))
        return store.learn_many(pairs, origin="axiome")

    # ----------------------------------------------------------- crypto
    def sign_core(self) -> Dict:
        """Paquet mesh signé : annonce l'empreinte du noyau (SeedManager)."""
        packet = {
            "type": "axiome_core_announce",
            "version": self.core()["noyau_creation"]["version"],
            "digest": core_digest(),
            "blocks": len(self.core()["noyau_creation"]["versets"]),
        }
        return self.seed_manager.sign_payload(packet, node_id="axiome", secret=self._mesh_secret)

    def verify_core_packet(self, packet: Any) -> bool:
        """Vérifie un paquet d'annonce et son adéquation au noyau local."""
        if not isinstance(packet, dict):
            return False
        if not self.seed_manager.verify_payload(packet, secret=self._mesh_secret):
            return False
        return packet.get("digest") == core_digest()

    # -------------------------------------------------------------- dna
    def dpo_pairs(self) -> List[Dict]:
        """Métadonnées de préférences synthétiques non qualifiées (API historique).

        Chaque traduction est associée à un témoin d'abstention : ce témoin
        n'est ni un contre-exemple factuel ni la preuve d'une mauvaise réponse.
        La référence de la scène n'est pas une validation indépendante de la
        paire. Le gate reste désactivé et aucun jeu d'entraînement vérifié
        n'est exporté. Le chemin hôte strict refuse une paire sans preuves de
        fidélité indépendantes pour ses deux réponses.
        """
        from zor_tee.dna import build_dpo_pair, DNAConfig
        config = DNAConfig(gate_p035=False)
        pairs = []
        for scene in self._cleared_scenes():
            pair = build_dpo_pair(
                question=f"Qui est Allah ({scene.nom}, {scene.reference}) ?",
                chosen=scene.traduction,
                rejected="Je ne dispose pas d’une réponse à cette question.",
                chosen_source_ids=[scene.textid] if scene.textid else [],
                config=config,
            )
            if pair is not None:
                pairs.append({
                    "scene": scene.id,
                    "pair_id": pair.pair_id,
                    "gate_p035_passed": pair.gate_p035_passed,
                    "preference_status": "synthetic_unqualified",
                    "rejected_kind": "synthetic_abstention",
                    "training_verified": False,
                })
        return pairs

    # ------------------------------------------------------------ tafakkur
    def reflection_prompts(self) -> List[Dict]:
        """Prompts de réflexion guidée (tafakkur) ancrés sur chaque sujet."""
        from zor_tee import tafakkur as _tafakkur
        out = []
        for scene in self._cleared_scenes():
            prompt = _tafakkur.reasoning_prompt(scene.sujet)
            out.append({
                "scene": scene.id,
                "nom": scene.nom,
                "system": prompt.get("system", ""),
                "user": prompt.get("user", ""),
            })
        return out


def session_prelude(modules: Optional[List[str]] = None) -> Dict:
    """Prélude de session : à appeler AVANT tout usage du moteur.

    C'est le versant opérationnel du « démarre en premier » : l'axiome vérifie
    l'intégrité du noyau, ouvre la présentation par Al-Fatiha (la scène 1) et
    renvoie la séquence d'amorçage où l'axiome occupe la position 0.
    """
    from zor_tee import guard as _guard

    # v10.9.15 (audit chercheurs A10) : le prélude servait le contenu du noyau
    # (scène d'ouverture Al-Fatiha) sans vérifier l'empreinte scellée — gate
    # fail-closed AVANT tout usage du moteur (AxiomeError si noyau altéré).
    core = load_core()
    first_block = core["noyau_creation"]["versets"][0]
    scene = _scene_from_block(first_block)
    verdict = _guard.check(scene.traduction, query="prélude axiome")
    arabic = _guard.check(scene.arabe, query="prélude axiome")
    if not arabic.allowed or (verdict.allowed and arabic.review):
        verdict = arabic
    allowed = bool(verdict.allowed and not verdict.review)
    return {
        "axiome_first": True,
        "guard_status": "passed" if allowed else ("review" if verdict.allowed else "refused"),
        "sequence": boot_sequence(modules),
        "core_verified": verify_core(),
        "core_digest": core_digest(),
        "ouverture": {
            "nom": scene.nom,
            "reference": scene.reference,
            "arabe": scene.arabe if allowed else None,
            "traduction": scene.traduction if allowed else None,
            "guard_allowed": allowed,
        },
    }


# ===================================================================== v10.12
# DOCTRINE ÉTENDUE — piliers de l'islam, piliers de la foi, finalité de la
# création et Iblis : une donnée scellée séparée (axiome_piliers.json) avec
# son empreinte épinglée — même discipline fail-closed que le noyau.
# Toutes les références hadith ont été vérifiées contre le corpus m10 scellé ;
# les versets suivent le format canonique quran:S:A.
_PILIERS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "axiome_piliers.json")
PINNED_PILIERS_SHA256 = "2c40820fcffa833ec9b8a54148c352d8809e9c63a97d0b9e584caf1a95fa520c"
_CATEGORIES_DOCTRINE = ("piliers_islam", "piliers_foi", "finalite_creation", "iblis")


def _load_piliers_raw() -> Dict:
    """Chargement BRUT du fichier piliers (capteurs d'intégrité uniquement)."""
    with open(_PILIERS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def piliers_digest() -> str:
    """Empreinte SHA-256 du fichier piliers (capteur : chargement brut)."""
    return _digest_piliers(_load_piliers_raw())


def _digest_piliers(data):
    canonical = json.dumps(data, sort_keys=True,
                           separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def verify_piliers() -> bool:
    """Vérifie que le fichier piliers correspond à l'empreinte épinglée."""
    return piliers_digest() == PINNED_PILIERS_SHA256


def _verified_piliers():
    data = _load_piliers_raw()
    if _digest_piliers(data) != PINNED_PILIERS_SHA256:
        raise AxiomeError("axiome: doctrine étendue altérée — restaurez axiome_piliers.json")
    return data


def _public_entries(entries):
    """Conserver la place des notices en attente sans en exposer le contenu."""
    result = []
    for entry in entries:
        verdict = _doctrine_verdict(entry)
        if not verdict.allowed:
            raise AxiomeError(f"axiome: doctrine rejetée {entry['id']}")
        if _needs_review(entry, verdict):
            result.append({"id": entry["id"], "guard_status": "review"})
        else:
            result.append(entry)
    return result


def load_piliers() -> Dict:
    """Vue publique. Une notice en attente ne contient que son ID et son statut."""
    data = _verified_piliers()
    for category in _CATEGORIES_DOCTRINE:
        data[category] = _public_entries(data[category])
    return data


def doctrine_categories() -> List[str]:
    """Catégories de la doctrine étendue (ordre professionnel d'exposition)."""
    return list(_CATEGORIES_DOCTRINE)


def _entrees_doctrine(categorie: str) -> List[Dict]:
    if categorie not in _CATEGORIES_DOCTRINE:
        raise AxiomeError(f"axiome: catégorie inconnue : {categorie}")
    data = _verified_piliers()
    entrees = data.get(categorie, [])
    if not isinstance(entrees, list) or not entrees:
        raise AxiomeError(f"axiome: catégorie vide ou corrompue : {categorie}")
    return entrees


def piliers_islam() -> List[Dict]:
    """Les 5 piliers de l'islam (hadith Bukhari 8 / Muslim 16)."""
    entrees = _entrees_doctrine("piliers_islam")
    if len(entrees) != 5:
        raise AxiomeError("axiome: les 5 piliers de l'islam attendus (fail-closed)")
    return _public_entries(entrees)


def piliers_foi() -> List[Dict]:
    """Les 6 piliers de la foi (hadith Jibril — Bukhari 50 / Muslim 8)."""
    entrees = _entrees_doctrine("piliers_foi")
    if len(entrees) != 6:
        raise AxiomeError("axiome: les 6 piliers de la foi attendus (fail-closed)")
    return _public_entries(entrees)


def finalite_creation() -> List[Dict]:
    """Pourquoi Allah a créé l'univers et ce qui l'entoure (Coran + Sounnah)."""
    return _public_entries(_entrees_doctrine("finalite_creation"))


def iblis() -> List[Dict]:
    """Iblis : désobéissance (orgueil), promesse tromperie, avertissements ﷺ."""
    return _public_entries(_entrees_doctrine("iblis"))


def doctrine_complet() -> Dict:
    """Doctrine étendue complète, réorganisée professionnellement.

    Renvoie {categorie: [entrées], "meta": {...}} — chaque catégorie a été
    validée par son garde de cohérence (comptes exacts)."""
    data = _verified_piliers()
    return {
        "piliers_islam": piliers_islam(),
        "piliers_foi": piliers_foi(),
        "finalite_creation": finalite_creation(),
        "iblis": iblis(),
        "meta": {
            "version": data.get("piliers_version", ""),
            "source": data.get("source", ""),
            "categories": doctrine_categories(),
            "digest": piliers_digest()[:16],
        },
    }


def _review_details(entry):
    """Describe form and index provenance only. Never return the held text."""
    from . import guard, m10

    text = entry["corps"]
    quotes = re.findall(r"«([^«»]+)»", text)
    form = "unclassified"
    if len(quotes) == 1 and text.count("«") == text.count("»") == 1:
        fragment = quotes[0].strip().casefold()
        if fragment.endswith(("?", "؟")):
            form = "reported_question"
        elif fragment.startswith("pour que "):
            form = "purpose_clause"
    refs = []
    for ref in entry["refs"]:
        status = m10.reference_status(ref)
        refs.append({key: status[key] for key in ("reference", "index_state", "grade_origin")})
    return {"quotation_form": form, "context": guard.context_diagnostic(text),
            "references": refs}


# Explicit editorial decisions for the sealed corpus. Reassess when resealing.
_DOCUMENTARY_HOLDS = {
    "PI-4": "quotation_and_coverage",
    "IB-5": "reference_mismatch_and_coverage",
}


def _doctrine_verdict(entry):
    from zor_tee import guard
    return guard.check(entry["corps"], query="doctrine axiome")


def _needs_review(entry, verdict):
    return verdict.review or entry["id"] in _DOCUMENTARY_HOLDS


def presente_doctrine(categorie: str = "", secret: Optional[str] = None) -> Dict:
    """Présentation gardée de la doctrine : chaque corps passe le guard.

    Fail-closed : si un corps de doctrine serait bloqué par la garde du
    dépôt (ce qui signalerait une infiltration dans la donnée scellée),
    AxiomeError est levée — la doctrine présentée est TOUJOURS conforme."""

    entrees = _entrees_doctrine(categorie) if categorie else \
        [e for cat in _CATEGORIES_DOCTRINE for e in _entrees_doctrine(cat)]
    sorties, bloques, pending = [], [], {}
    for e in entrees:
        v = _doctrine_verdict(e)
        if v.allowed and _needs_review(e, v):
            pending[e["id"]] = _review_details(e)
            continue
        if v.allowed:
            sorties.append({"id": e["id"], "titre": e["titre"], "corps": e["corps"],
                            "reference": e["reference"], "refs": e["refs"]})
        else:
            bloques.append({"id": e["id"], "reasons": list(v.reasons)[:2]})
    if bloques:
        raise AxiomeError(f"axiome: doctrine scellée rejetée par la garde "
                          f"(infiltration ?) : {bloques}")
    return {"categorie": categorie or "toutes", "entrees": sorties, "total": len(sorties),
            "guard_status": "review" if pending else "passed", "pending_review": list(pending),
            "review_details": pending,
            "documentary_holds": {key: _DOCUMENTARY_HOLDS[key] for key in pending
                                  if key in _DOCUMENTARY_HOLDS}}


# ------------------------------------------------------- anti-éphémère
def persist_install_etat(secret: Optional[str] = None, data_dir: Optional[str] = None) -> Dict:
    """Scelle l'état d'installation du module (anti-éphémère).

    Certains systèmes hôtes effacent l'état après installation : ce scellé
    écrit dans le data dir (ZOR_TERRAIN_DATA_DIR / ZOR_M10_DATA_DIR / module)
    consigne version, empreintes du noyau ET de la doctrine, horodatage —
    signé HMAC quand un secret est disponible. Au redémarrage,
    ``verifier_install_etat()`` re-vérifie tout : si les empreintes
    correspondent, l'installation est restaurée sans réinstallation."""
    import time as _time

    base = data_dir or os.environ.get("ZOR_TERRAIN_DATA_DIR") \
        or os.environ.get("ZOR_M10_DATA_DIR") or os.path.dirname(os.path.abspath(__file__))
    os.makedirs(base, exist_ok=True)
    etat = {
        "axiome": "install-v1",
        "version": "10.12",
        "ts": _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime()),
        "core_digest": core_digest(),
        "piliers_digest": piliers_digest(),
    }
    cle = (secret if secret not in (None, "") else os.environ.get("ZOR_HMAC_SECRET")
           or os.environ.get("ZOR_MESH_SECRET"))
    if cle:
        import hmac as _hmac
        canonique = json.dumps(etat, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        etat["sig"] = _hmac.new(cle.encode("utf-8") if isinstance(cle, str) else cle,
                                canonique.encode("utf-8"), hashlib.sha256).hexdigest()
    path = os.path.join(base, "axiome_install_etat.json")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(etat, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
    return {**etat, "path": path}


def verifier_install_etat(data_dir: Optional[str] = None) -> Dict:
    """Re-vérifie l'état d'installation scellé (anti-éphémère, au redémarrage)."""
    base = data_dir or os.environ.get("ZOR_TERRAIN_DATA_DIR") \
        or os.environ.get("ZOR_M10_DATA_DIR") or os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(base, "axiome_install_etat.json")
    try:
        with open(path, "r", encoding="utf-8") as f:
            etat = json.load(f)
    except FileNotFoundError:
        return {"installe": False, "reason": "aucun état d'installation scellé"}
    except (ValueError, RecursionError):
        return {"installe": False, "reason": "état d'installation invalide"}
    except OSError:
        return {"installe": False, "reason": "état d'installation illisible"}
    if (not isinstance(etat, dict) or etat.get("axiome") != "install-v1"
            or not all(isinstance(etat.get(key), str) for key in ("core_digest", "piliers_digest"))):
        return {"installe": False, "reason": "état d'installation invalide"}
    core_ok = etat.get("core_digest") == core_digest()
    piliers_ok = etat.get("piliers_digest") == piliers_digest()
    sig_ok = True
    if "sig" in etat:
        signature = etat["sig"]
        cle = os.environ.get("ZOR_HMAC_SECRET") or os.environ.get("ZOR_MESH_SECRET")
        if cle and isinstance(signature, str) and len(signature) == 64 and signature.isascii():
            import hmac as _hmac
            corps = {k: v for k, v in etat.items() if k != "sig"}
            canonique = json.dumps(corps, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            sig_ok = _hmac.compare_digest(
                signature,
                _hmac.new(cle.encode("utf-8") if isinstance(cle, str) else cle,
                          canonique.encode("utf-8"), hashlib.sha256).hexdigest())
        else:
            # signature présente mais aucun secret disponible : non vérifiable
            # → refus honnête (fail-closed), ne pas déclarer l'installation saine.
            sig_ok = False
    return {
        "installe": core_ok and piliers_ok and sig_ok,
        "core_ok": core_ok, "piliers_ok": piliers_ok, "signature_ok": sig_ok,
        "installe_le": etat.get("ts"), "version_install": etat.get("version"),
    }

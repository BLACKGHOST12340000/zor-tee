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

import hashlib
import json
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

_CORE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "axiome_core.json")

# Empreinte du noyau scellé (canonicalisation JSON triée, séparateurs compacts).
PINNED_CORE_SHA256 = "1db9bcee82544ebbc0f718b7b10746082a7edc14c5f04eb2cf5fdc838c9c58e0"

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
    _require_core_integrity()
    return _load_core_raw()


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


def _scene_from_block(block: Dict) -> Scene:
    return Scene(
        id=int(block.get("id", 0)),
        nom=_ensure_str(block.get("nom")),
        reference=_ensure_str(block.get("reference")),
        arabe=_ensure_str(block.get("arabe")),
        traduction=_ensure_str(block.get("traduction")),
        imagerie=_ensure_str(block.get("imagerie")),
        attributs=list(block.get("attributs") or []),
        sujet=_ensure_str(block.get("sujet")),
        textid=_ensure_str(block.get("textid")),
    )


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
        self._require_core_integrity()
        return _load_core_raw()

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
        (nom, sujet, attributs, imagerie). Sujet invalide ou non string ->
        aucune sélection textuelle (retourne le noyau complet, jamais
        d'exception)."""
        self._require_core_integrity()
        all_scenes = [_scene_from_block(b) for b in self.core()["noyau_creation"]["versets"]]
        if not isinstance(sujet, str):
            return all_scenes
        query = sujet.strip().lower()
        if not query:
            return all_scenes
        words = [w for w in query.split() if len(w) >= 3]
        picked = []
        for scene in all_scenes:
            haystack = " ".join(
                [scene.nom, scene.sujet, scene.reference, scene.imagerie,
                 " ".join(scene.attributs)]
            ).lower()
            if any(w in haystack for w in words):
                picked.append(scene)
        return picked

    # ----------------------------------------------------- présentation
    def presentation(self, sujet: Any = None, with_guard: bool = True) -> Dict:
        """Présentation d'Allah « comme si on la voyait en images ».

        Chaque scène porte le verset (arabe + traduction), l'image mentale
        (imagerie ancrée dans le verset lui-même), les Noms d'Allah présents,
        et passe par les filtres du dépôt : guard.check sur la traduction et
        vérification m10 de la référence (les textids quran:* sont protégés
        contre toute rétrogradation par ZOR-2026-002).
        """
        from zor_tee import guard as _guard
        from zor_tee import m10 as _m10

        scenes_out = []
        all_passed = True
        for scene in self.scenes(sujet):
            entry: Dict = {
                "id": scene.id,
                "nom": scene.nom,
                "reference": scene.reference,
                "textid": scene.textid,
                "sujet": scene.sujet,
                "imagerie": scene.imagerie,
                "attributs": scene.attributs,
                "arabe": scene.arabe,
                "traduction": scene.traduction,
            }
            if with_guard:
                verdict = _guard.check(scene.traduction, query=f"présentation d'Allah : {scene.nom}")
                entry["guard_allowed"] = bool(verdict.allowed)
                entry["guard_reasons"] = list(verdict.reasons)
                all_passed = all_passed and verdict.allowed
            if scene.textid:
                entry["m10_grade"] = _m10.get_source_grade(scene.textid)
            scenes_out.append(entry)

        return {
            "module": "axiome",
            "usage": "présentation d'Allah — noyau fixe scellé",
            "core_digest": core_digest(),
            "core_verified": verify_core(),
            "sujet": _ensure_str(sujet),
            "scenes": scenes_out,
            "all_guard_passed": all_passed,
        }

    # --------------------------------------------------- couche visuelle
    def visual_storyboard(self, sujet: Any = None) -> List[Dict]:
        """Storyboard : une image mentale ordonnée par scène, pour « voir »
        la grandeur d'Allah. Déterministe : deux appels identiques produisent
        exactement le même storyboard."""
        frames = []
        for scene in self.scenes(sujet):
            frames.append({
                "scene": scene.id,
                "titre": f"{scene.nom} ({scene.reference})",
                "plan": scene.imagerie,
                "attribut_cle": scene.attributs[0] if scene.attributs else "",
                "textid": scene.textid,
            })
        return frames

    # ------------------------------------------------------- filtres dépôt
    def verify_with_guard(self, text: Any) -> Any:
        """Passe un texte libre par la porte doctrinale guard (18 couches)."""
        from zor_tee import guard as _guard
        return _guard.check(_ensure_str(text), query="axiome")

    def coverage_report(self) -> List[Dict]:
        """Vérification m10 de chaque scène : grade canonique de la référence.
        Les quran:* ne peuvent pas être rétrogradés (ZOR-2026-002 corrigé)."""
        from zor_tee import m10 as _m10
        out = []
        for scene in self.scenes():
            grade = _m10.get_source_grade(scene.textid) if scene.textid else ""
            cov = _m10.coverage(scene.sujet, scene.textid) if scene.textid else None
            out.append({
                "id": scene.id,
                "nom": scene.nom,
                "textid": scene.textid,
                "grade": grade,
                "covered": bool(cov.covered) if cov is not None else False,
                "filtered_out": list(cov.filtered_out) if cov is not None else [],
            })
        return out

    def hifz_export(self, store_path: str) -> Dict:
        """Synchronisation hifz : chaque scène devient une paire question/réponse
        signée par le magasin (origine « axiome »)."""
        from zor_tee import hifz as _hifz
        store = _hifz.get_store(store_path)
        pairs = []
        for scene in self.scenes():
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
        """Paires DPO source-ancrées : question (sujet) vs réponse (traduction).
        La porte P-035 est désactivée ici parce que l'ancrage est la référence
        coranique directe de la scène, non une couverture lexicale du corpus ;
        ``gate_p035_passed`` reflète honnêtement cette configuration."""
        from zor_tee.dna import build_dpo_pair, DNAConfig
        config = DNAConfig(gate_p035=False)
        pairs = []
        for scene in self.scenes():
            pair = build_dpo_pair(
                question=f"Qui est Allah ({scene.nom}, {scene.reference}) ?",
                chosen=scene.traduction,
                rejected="",
                chosen_source_ids=[scene.textid] if scene.textid else [],
                config=config,
            )
            if pair is not None:
                pairs.append({
                    "scene": scene.id,
                    "pair_id": pair.pair_id,
                    "gate_p035_passed": pair.gate_p035_passed,
                })
        return pairs

    # ------------------------------------------------------------ tafakkur
    def reflection_prompts(self) -> List[Dict]:
        """Prompts de réflexion guidée (tafakkur) ancrés sur chaque sujet."""
        from zor_tee import tafakkur as _tafakkur
        out = []
        for scene in self.scenes():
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
    _require_core_integrity()
    core = _load_core_raw()
    first_block = core["noyau_creation"]["versets"][0]
    scene = _scene_from_block(first_block)
    verdict = _guard.check(scene.traduction, query="prélude axiome")
    return {
        "axiome_first": True,
        "sequence": boot_sequence(modules),
        "core_verified": verify_core(),
        "core_digest": core_digest(),
        "ouverture": {
            "nom": scene.nom,
            "reference": scene.reference,
            "arabe": scene.arabe,
            "traduction": scene.traduction,
            "guard_allowed": bool(verdict.allowed),
        },
    }

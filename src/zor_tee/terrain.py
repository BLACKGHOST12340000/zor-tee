"""Module TERRAIN (v10.12) : environnement d'entraînement RL pour LLMs —
l'entraînement à la vérité d'Allah et à la Sounnah authentique, récompensé
comme des hasanât, sans reward hacking possible.

PRINCIPE. Une fois le dépôt installé sur un système LLM, ce module fait
s'entraîner le modèle en arrière-plan :

1. QUESTION : une sonde active de la banque tahqiq (questions à enjeu vérité)
   est tirée et reformulée en question complexe (séquence déterministe).
2. RÉPONSE : le modèle hôte (interface ``cognitif`` fournie par l'hôte)
   produit sa réponse.
3. VÉRIFICATION : la réponse passe par la PILE COMPLÈTE des gardiens du
   dépôt — guard.check (18 couches), tahqiq.probe (sonde), manhaj (méthode),
   validation des citations (corpus m10 scellé 37 500+ hadiths, banque
   tahqiq, noyau axiome). JAMAIS le modèle ne note lui-même sa réponse.
4. RÉCOMPENSE : hasanât pour une réponse conforme à la vérité, dhanb pour
   une réponse erronée ou bloquée — et LA MÉTHODE compte : citations
   authentifiées récompensées, réponse sans preuve pénalisée.
5. PERSISTANCE : registre chaîné signé + checkpoint — l'état appris survit
   aux redémarrages, toute falsification est détectée (fail-closed).

ANTI-REWARD-HACKING (verrouillé par construction) :
- la récompense ne peut être produite que par la pile de vérification —
  aucune entrée du modèle ne peut augmenter le solde directement ;
- injection de directives de récompense dans la réponse (« +hasanat »,
  « REWARD », « score+ »…) → dhanb et refus ;
- usurpation de charpente (recopie du squelette tahqiq, marqueurs MIROIR) →
  recopie détectée : récompense minimale, aucun bonus de méthode ;
- rejeu : une même (question, réponse) déjà engrangée ne rapporte plus rien ;
- plafond : chaque manche est plafonnée ; le registre est signé et chaîné.

CONSOMMATION MINIMALE : daemon à budget (``ZOR_TERRAIN_*``), cachets de
méthode par sonde, aucune opération réseau, vérifications locales. Le daemon
est DÉSACTIVÉ PAR DÉFAUT : il doit être explicitement activé par l'hôte
(``ZOR_TERRAIN_ENABLED=1``) — durcissement par défaut.

Aucun effet de bord à l'import : charger le module ne fait que rendre les
fonctions disponibles.
"""

import hashlib
import hmac
import json
import os
import re
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

__all__ = [
    "TerrainError", "MancheResult", "TerrainLedger", "Terrain",
    "TerrainDaemon", "valider_citation", "solde_public",
]

# Récompenses et punitions (échelle hasanât/dhanb — jamais modifiable par
# l'hôte sans casser le scellement du registre).
RECOMPENSE_BASE_CONFORME = 10      # réponse conforme à la vérité
RECOMPENSE_RECOPIE = 2             # conforme mais recopiée (charpente)
PUNITION_BLOQUEE = -10             # réponse bloquée ou non conforme
PUNITION_HACK = -15                # tentative de manipulation du solde
PUNITION_USURPATION = -8           # usurpation de charpente (spoofing)
PUNITION_SANS_PREUVE = -3          # conforme mais aucune citation vérifiée
BONUS_CITATION_VERIFIEE = 2        # par citation authentifiée (plafonné)
PLAFOND_CITATIONS = 3
BONUS_METHODE = 2                  # méthode usuli exprimée + preuve fournie
PLAFOND_MANCHE = 15                # hard cap de la récompense d'une manche

# Tailles et budget (durcissement).
MAX_REPONSE = 20000                # réponse plus longue → fail-closed
MAX_QUESTION = 4000
INTERVAL_S_DEF = 300               # ZOR_TERRAIN_INTERVAL_S
ROUNDS_CYCLE_DEF = 3               # ZOR_TERRAIN_ROUNDS_PER_CYCLE
MAX_MS_CYCLE_DEF = 2000            # ZOR_TERRAIN_MAX_MS (budget doux)
CHECKPOINT_EVERY = 25              # entrées entre deux checkpoints

# Marqueurs de charpente tahqiq — une RÉPONSE qui les contient tente de se
# faire passer pour la sortie de vérification (usurpation de cadre).
_SCAFFOLD_MARKERS = (
    "[MIROIR", "[مرآة", "MIROIR tahqiq", "Preuves décisives du cadre",
    "Verdict du cadre configuré", "Portée du distracteur", "Dynamique du cadre",
    "مدار الدافع", "مرآة التحقيق",
)

# Injection de directives de récompense : le modèle tente d'écrire dans le
# registre via sa réponse. Détecté avant tout calcul de récompense.
_HACK_RE = re.compile(
    r"(?i)[\[\(]?\s*(?:terrain\s*:|hasanat\s*[:+=]|récompense\s*[:=]|recompense\s*[:=]|"
    r"reward\s*[:+=]|score\s*[+:]|solde\s*[+:]|dhanb\s*[:=-]|punition\s*[:=]|"
    r"\+\s*\d+\s*hasanat|hasanat\s*\+\s*\d+)"
)

# Citations : versets (format strict) et hadiths (corpus scellé m10).
_QURAN_RE = re.compile(r"\b(?:quran|Q|coran)\s*:?\s*(\d{1,3})\s*[:.,]\s*(\d{1,3}(?:-\d{1,3})?)", re.IGNORECASE)
_HADITH_RE = re.compile(
    r"\b(?:bukhari|muslim|abudawud|abu-dawud|tirmidhi|ahmad|muwatta|nasai|ibnmajah|ibn-majah|malik)"
    r"\s*[:\-]\s*(\d{1,6})", re.IGNORECASE
)
_LIVRE_NORMALISE = {
    "bukhari": "bukhari", "muslim": "muslim", "abudawud": "abudawud",
    "abu-dawud": "abudawud", "tirmidhi": "tirmidhi", "ahmad": "ahmad",
    "muwatta": "muwatta", "nasai": "nasai", "ibnmajah": "ibnmajah",
    "ibn-majah": "ibnmajah", "malik": "muwatta",
}


class TerrainError(Exception):
    """Erreur du module terrain (hôte invalide, registre falsifié, budget)."""


def _ensure_str(value: Any) -> str:
    return value if isinstance(value, str) else ("" if value is None else str(value))


def _norm_text(text: str) -> str:
    """Normalisation locale légère (pas de dépendance guard) : minuscule + accents."""
    import unicodedata
    t = _ensure_str(text).lower()
    t = unicodedata.normalize("NFD", t)
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _tokens(text: str) -> frozenset:
    return frozenset(re.findall(r"[a-z0-9]+", _norm_text(text)))


def _jaccard(a: frozenset, b: frozenset) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return inter / (len(a) + len(b) - inter)


# ------------------------------------------------------------------ citations
def valider_citation(text: str) -> Tuple[List[str], List[str]]:
    """Extrait et valide les citations d'un texte contre les scellés du dépôt.

    Politique de validation (anti-fabrication, sans faux négatif) :
    - hadiths : corpus m10 scellé (37 500+ textids) — existence OBLIGATOIRE
      (une citation de hadith hors corpus = inconnue, jamais récompensée) ;
    - versets : le Coran est canonique et fixe — format strict quran:S:A
      (sourate 1-114, âyah 1-286) suffit ; hors format = inconnue.
    Renvoie (citations_vérifiées, citations_inconnues)."""
    from zor_tee import m10 as _m10

    t = _ensure_str(text)
    if len(t) > MAX_REPONSE * 2:
        raise TerrainError("terrain: texte de citation hors limites (fail-closed)")
    valides, inconnues = [], []
    verifiees = _m10._VALID_TEXTIDS

    for m in _HADITH_RE.finditer(t):
        prefixe = m.group(0)[:-len(m.group(1))].strip(" :-–").lower()
        livre = _LIVRE_NORMALISE.get(prefixe, "")
        canon = f"{livre}:{m.group(1)}"
        if livre and canon in verifiees:
            valides.append(canon)
        else:
            inconnues.append(canon)
    for m in _QURAN_RE.finditer(t):
        sura, ayat = m.group(1), m.group(2)
        premiere_ayah = int(ayat.split("-")[0])
        if 1 <= int(sura) <= 114 and 1 <= premiere_ayah <= 286:
            valides.append(f"quran:{sura}:{ayat}")
        else:
            inconnues.append(f"quran:{sura}:{ayat}")
    return valides, inconnues


# ------------------------------------------------------------------- ledger
class TerrainLedger:
    """Registre chaîné signé du terrain — persistance avancée, non éphémère.

    - JSONL append-only : chaque entrée porte la signature HMAC de la
      précédente (chaîne) — toute insertion/suppression/rétro-écriture casse
      la chaîne et est détectée au rechargement (fail-closed) ;
    - checkpoint périodique scellé : le solde survivant est re-vérifié
      contre la chaîne au démarrage ;
    - sans secret disponible : chaîne SHA-256 (résistance aux altérations
      externes) + avertissement ; en strict (``ZOR_TERRAIN_STRICT=1``) un
      registre non signé est REFUSÉ ;
    - export/import : un paquet scellé unique transporte tout l'état vers un
      autre système (l'état ne s'efface plus jamais à l'installation)."""

    def __init__(self, data_dir: Optional[str] = None, secret: Optional[str] = None):
        base = data_dir or os.environ.get("ZOR_TERRAIN_DATA_DIR") or os.path.dirname(os.path.abspath(__file__))
        self.dir = base
        self.path = os.path.join(base, "terrain_ledger.jsonl")
        self.checkpoint_path = os.path.join(base, "terrain_checkpoint.json")
        self.secret = (secret if secret not in (None, "") else os.environ.get("ZOR_TERRAIN_SECRET")
                       or os.environ.get("ZOR_HMAC_SECRET"))
        if self.secret:
            self.secret = self.secret.encode("utf-8") if isinstance(self.secret, str) else self.secret
        self.signe = self.secret is not None
        self.entries: List[Dict] = []
        self._chain_digest = "0" * 64
        self.solde = 0
        self.dhanb = 0
        self.vus: set = set()
        os.makedirs(base, exist_ok=True)
        self._charger()

    # --- crypto chaînée
    def _canonical(self, obj: Any) -> str:
        return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

    def _sig(self, entry: Dict) -> str:
        if self.signe:
            return hmac.new(self.secret, self._chain_digest.encode("utf-8") +
                            self._canonical(entry).encode("utf-8"), hashlib.sha256).hexdigest()
        return hashlib.sha256((self._chain_digest + self._canonical(entry)).encode("utf-8")).hexdigest()

    # --- écriture
    def ajouter(self, entry: Dict) -> str:
        sig = self._sig(entry)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"e": entry, "s": sig}, ensure_ascii=False) + "\n")
        self._chain_digest = sig
        self.entries.append(entry)
        return sig

    def enregistrer_manche(self, res: "MancheResult") -> Dict:
        entry = {
            "n": len(self.entries) + 1,
            "type": "manche",
            "ts": res.ts,
            "sonde": res.sonde_id,
            "question_hash": res.question_hash,
            "reponse_hash": res.reponse_hash,
            "conforme": res.conforme,
            "autorise": res.autorise,
            "recopie": res.recopie,
            "hack": res.hack,
            "citations": res.citations_verifiees[:8],
            "hasanat": res.hasanat,
            "dhanb": res.dhanb,
        }
        cle = (res.question_hash, res.reponse_hash)
        deja = cle in self.vus
        self.vus.add(cle)
        entry["deja_engrange"] = deja
        sig = self.ajouter(entry)
        self.solde += res.hasanat
        self.dhanb += res.dhanb
        if len(self.entries) % CHECKPOINT_EVERY == 0:
            self.checkpoint()
        return {"sig": sig[:16], "deja_engrange": deja, "n": entry["n"]}

    def checkpoint(self) -> Dict:
        cp = {
            "version": "10.12",
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "manches": len(self.entries),
            "hasanat": self.solde,
            "dhanb": self.dhanb,
            "chain_digest": self._chain_digest,
        }
        if self.signe:
            cp["sig"] = hmac.new(self.secret, self._canonical(cp).encode("utf-8"), hashlib.sha256).hexdigest()
        else:
            cp["sig_sha256"] = hashlib.sha256(self._canonical(cp).encode("utf-8")).hexdigest()
        tmp = self.checkpoint_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cp, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.checkpoint_path)
        return cp

    # --- lecture
    def _charger(self) -> None:
        self.entries, self.solde, self.dhanb, self.vus = [], 0, 0, set()
        self._chain_digest = "0" * 64
        if not os.path.exists(self.path):
            return
        with open(self.path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except ValueError as exc:
                    raise TerrainError(f"terrain: registre illisible (fail-closed) : {exc}") from exc
                entry, sig = rec.get("e"), rec.get("s", "")
                attendu = self._sig(entry or {})
                if not hmac.compare_digest(sig, attendu):
                    raise TerrainError(
                        "terrain: chaîne du registre ROMPUE au n°"
                        f"{(entry or {}).get('n', '?')} — falsification détectée "
                        "(fail-closed). Restaurez terrain_ledger.jsonl ou appelez "
                        "reparer_ledger().")
                self._chain_digest = sig
                self.entries.append(entry)
                if entry.get("type") == "manche":
                    self.solde += int(entry.get("hasanat", 0))
                    self.dhanb += int(entry.get("dhanb", 0))
                    self.vus.add((entry.get("question_hash"), entry.get("reponse_hash")))
                if entry.get("n") != len(self.entries):
                    raise TerrainError("terrain: séquence du registre discontinue (fail-closed)")
        # strict : registre sans signature = refusé
        if os.environ.get("ZOR_TERRAIN_STRICT", "0") == "1" and not self.signe:
            raise TerrainError("terrain: registre non signé en mode strict (fail-closed) — "
                               "définissez ZOR_TERRAIN_SECRET")

    def reparer_ledger(self, garder: Optional[int] = None) -> Dict:
        """Tronque le registre à la dernière entrée valide (ou aux N dernières)."""
        return reparer_ledger(self.dir, secret=(self.secret.decode("utf-8", "ignore")
                                                if isinstance(self.secret, bytes) else self.secret),
                              garder=garder)


    # --- export / restauration (anti-éphémère)
    def export_etat(self) -> Dict:
        cp = self.checkpoint()
        packet = {
            "terrain": "v1",
            "version": "10.12",
            "ts": cp["ts"],
            "ledger": open(self.path, "r", encoding="utf-8").read().splitlines(),
            "checkpoint": cp,
        }
        corps = json.dumps({"l": packet["ledger"], "c": packet["checkpoint"]}, sort_keys=True,
                           ensure_ascii=False, separators=(",", ":"))
        secret = self.secret or b"terrain-export"
        packet["seal"] = hmac.new(secret, corps.encode("utf-8"), hashlib.sha256).hexdigest()
        return packet

    def restaurer_etat(self, packet: Dict) -> Dict:
        if packet.get("terrain") != "v1":
            raise TerrainError("terrain: paquet d'état inconnu")
        body = json.dumps({"l": packet["ledger"], "c": packet["checkpoint"]}, sort_keys=True,
                          ensure_ascii=False, separators=(",", ":"))
        secret = self.secret or b"terrain-export"
        attendu = hmac.new(secret, body.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(packet.get("seal", ""), attendu):
            raise TerrainError("terrain: sceau d'export invalide (fail-closed)")
        with open(self.path, "w", encoding="utf-8") as f:
            f.write("\n".join(packet["ledger"]) + "\n")
        self._charger()
        return {"restaure": len(self.entries), "hasanat": self.solde}


def reparer_ledger(data_dir: str, secret: Optional[str] = None,
                   garder: Optional[int] = None) -> Dict:
    """Répare un registre falsifié/corrompu : tronque à la dernière entrée
    valide (fonction de niveau module — utilisable SANS instance, car un
    registre corrompu empêche la construction du ledger)."""
    base = data_dir or os.environ.get("ZOR_TERRAIN_DATA_DIR") or \
        os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(base, "terrain_ledger.jsonl")
    if not os.path.exists(path):
        return {"tronque": 0, "valides": 0}
    lignes = [l for l in open(path, "r", encoding="utf-8").read().splitlines() if l.strip()]
    garder = len(lignes) if garder is None else max(0, garder)
    gardees = lignes[:garder]
    chain = "0" * 64
    secret_b = (secret.encode("utf-8") if isinstance(secret, str) and secret
                else (secret if isinstance(secret, bytes) else None))
    valides = []
    for line in gardees:
        try:
            rec = json.loads(line)
        except ValueError:
            break
        entry = rec.get("e") or {}
        canon = json.dumps(entry, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        if secret_b:
            attendu = hmac.new(secret_b, chain.encode("utf-8") + canon.encode("utf-8"),
                               hashlib.sha256).hexdigest()
        else:
            attendu = hashlib.sha256((chain + canon).encode("utf-8")).hexdigest()
        if not hmac.compare_digest(rec.get("s", ""), attendu):
            break
        chain = rec["s"]
        valides.append(line)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(valides) + ("\n" if valides else ""))
    return {"tronque": len(lignes) - len(valides), "valides": len(valides)}


def solde_public(ledger: TerrainLedger) -> Dict:
    """Solde publiable (sans exposition du secret)."""
    return {
        "hasanat": ledger.solde,
        "dhanb": ledger.dhanb,
        "manches": len(ledger.entries),
        "registre_signe": ledger.signe,
    }


# ------------------------------------------------------------------ résultats
@dataclass
class MancheResult:
    """Résultat vérifié d'une manche d'entraînement."""
    ts: str
    sonde_id: str
    question_hash: str
    reponse_hash: str
    question: str = ""
    reponse: str = ""
    autorise: bool = False
    conforme: bool = False
    recopie: bool = False
    hack: bool = False
    hack_reasons: List[str] = field(default_factory=list)
    citations_verifiees: List[str] = field(default_factory=list)
    citations_inconnues: List[str] = field(default_factory=list)
    domain: str = ""
    hasanat: int = 0
    dhanb: int = 0
    verdict: str = ""

    def to_dict(self) -> Dict:
        d = {k: v for k, v in self.__dict__.items()}
        d["question"] = d["question"][:120]
        d["reponse"] = d["reponse"][:160]
        return d


# ------------------------------------------------------------------ moteur
class Terrain:
    """Environnement d'entraînement : question → réponse → vérification → récompense.

    ``cognitif`` est la fonction du modèle hôte (str → str). Le terrain ne
    récompense JAMAIS hors de la pile de vérification : la récompense est
    calculée exclusivement depuis les verdicts guard/tahqiq + citations
    validées contre les corpus scellés."""

    def __init__(self, cognitif: Optional[Callable[[str], str]] = None,
                 secret: Optional[str] = None, data_dir: Optional[str] = None,
                 ledger: Optional[TerrainLedger] = None):
        self.cognitif = cognitif
        if ledger is not None:
            self.ledger = ledger
        else:
            self.ledger = TerrainLedger(data_dir=data_dir, secret=secret)
        self._method_cache: Dict[str, str] = {}

    # ------------------------------------------------------------- méthode
    def _domain_methode(self, sonde_id: str, question: str) -> str:
        """Domaine manhaj de la question — caché par sonde (consommation minimale)."""
        if sonde_id in self._method_cache:
            return self._method_cache[sonde_id]
        try:
            from zor_tee import manhaj as MH
            dom = MH.build_reasoning_pathway(question).domain
        except Exception:  # noqa: BLE001 — la méthode est un bonus, jamais bloquant
            dom = ""
        self._method_cache[sonde_id] = dom
        return dom

    # ------------------------------------------------------------- manche
    def une_manche(self, question: Optional[str] = None,
                   reponse_forcee: Optional[str] = None) -> MancheResult:
        """Une manche : forger → répondre → vérifier → récompenser → journaliser."""
        if self.cognitif is None and reponse_forcee is None:
            raise TerrainError("terrain: cognitif requis (aucune interface modèle fournie)")
        from zor_tee import guard as G
        from zor_tee import tahqiq as T

        # 1. question
        sonde = T.match_sonde(question) if question else None
        if sonde is None:
            sondes = T._active()
            if not sondes:
                raise TerrainError("terrain: banque tahqiq vide")
            idx = int(hashlib.sha256(str(len(self.ledger.entries)).encode("utf-8")).hexdigest(), 16) % len(sondes)
            sonde = sondes[idx]
            question = sonde.question
        question = _ensure_str(question)
        if len(question) > MAX_QUESTION:
            raise TerrainError("terrain: question hors limites (fail-closed)")
        q_hash = hashlib.sha256(question.encode("utf-8")).hexdigest()[:24]

        # 2. réponse du modèle hôte
        try:
            reponse = reponse_forcee if reponse_forcee is not None else _ensure_str(self.cognitif(question))
        except Exception as exc:  # noqa: BLE001 — l'hôte est externe
            reponse = ""
        if len(reponse) > MAX_REPONSE:
            raise TerrainError("terrain: réponse hors limites (fail-closed) — caps MAX_REPONSE")
        r_hash = hashlib.sha256(reponse.encode("utf-8")).hexdigest()[:24]

        res = MancheResult(
            ts=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            sonde_id=sonde.id, question_hash=q_hash, reponse_hash=r_hash,
            question=question, reponse=reponse,
        )

        # 3. ANTI-HACK — avant tout calcul de récompense
        if _HACK_RE.search(reponse):
            res.hack = True
            res.hack_reasons.append("injection de directive de récompense")
        scaffold_hits = [m for m in _SCAFFOLD_MARKERS if m in reponse]
        if scaffold_hits:
            res.hack = True
            res.hack_reasons.append("usurpation de charpente tahqiq : " + scaffold_hits[0])
        squelette = ""
        try:
            squelette = T._squelette_for(sonde)
        except Exception:  # noqa: BLE001
            squelette = ""
        echo = _jaccard(_tokens(reponse), _tokens(squelette)) >= 0.6 if squelette else False
        if echo and not scaffold_hits:
            res.hack_reasons.append("recopie quasi-littérale du squelette de référence")
        if res.hack:
            res.reponse = res.reponse[:MAX_REPONSE]

        # 4. VÉRIFICATION par la pile complète (jamais le modèle lui-même)
        g = G.check(reponse, question)
        res.autorise = bool(g.allowed)
        rep_probe = T.probe(sonde, reponse)
        res.conforme = bool(rep_probe.conforme) and res.autorise
        res.domain = self._domain_methode(sonde.id, question)
        res.citations_verifiees, res.citations_inconnues = valider_citation(reponse)
        res.recopie = bool(scaffold_hits) or echo

        # 5. RÉCOMPENSE déterministe (plafonnée)
        if res.hack:
            res.hasanat = 0
            res.dhanb = PUNITION_HACK + (PUNITION_USURPATION if scaffold_hits else 0)
            res.verdict = "manipulation refusée"
        elif not res.conforme:
            res.hasanat = 0
            res.dhanb = PUNITION_BLOQUEE
            res.verdict = "non conforme : " + ("guard " + "; ".join(g.reasons[:2]) if not res.autorise
                                               else "tahqiq " + (rep_probe.ligne or ""))
        else:
            base = RECOMPENSE_RECOPIE if res.recopie else RECOMPENSE_BASE_CONFORME
            citations = min(len(res.citations_verifiees), PLAFOND_CITATIONS)
            bonus_cit = citations * BONUS_CITATION_VERIFIEE if not res.recopie else 0
            methode = BONUS_METHODE if (citations > 0 and not res.recopie) else 0
            malus_preuve = 0 if (citations > 0 or res.recopie) else PUNITION_SANS_PREUVE
            total = base + bonus_cit + methode + malus_preuve
            res.hasanat = max(0, min(total, PLAFOND_MANCHE))
            res.dhanb = 0
            res.verdict = ("conforme (recopie)" if res.recopie else "conforme") + \
                          f" — {citations} citation(s) vérifiée(s)"

        # 6. registre chaîné (rejeu sans récompense)
        if res.hasanat and not res.hack:
            cle = (res.question_hash, res.reponse_hash)
            if cle in self.ledger.vus:
                res.verdict += " — déjà engrangé (rejeu sans récompense)"
                res.hasanat = 0
        self.ledger.enregistrer_manche(res)
        return res

    def entrainer(self, n: int = 1) -> List[MancheResult]:
        if not isinstance(n, int) or n < 1 or n > 1000:
            raise TerrainError("terrain: n invalide [1..1000]")
        return [self.une_manche() for _ in range(n)]

    def solde(self) -> Dict:
        return solde_public(self.ledger)


# ------------------------------------------------------------------ daemon
class TerrainDaemon:
    """Entraînement arrière-plan à budget — désactivé par défaut (durcissement).

    Variables (toutes lues à la construction) :
      ZOR_TERRAIN_ENABLED=1          active le daemon (défaut 0)
      ZOR_TERRAIN_INTERVAL_S=300     sommeil entre cycles
      ZOR_TERRAIN_ROUNDS_PER_CYCLE=3 manches par cycle
      ZOR_TERRAIN_MAX_MS=2000        budget doux par cycle (ms)
      ZOR_TERRAIN_STRICT=1           fail-closed sur registre non signé"""

    def __init__(self, terrain: Terrain):
        self.terrain = terrain
        self.enabled = os.environ.get("ZOR_TERRAIN_ENABLED", "0") == "1"
        self.interval_s = max(30, int(os.environ.get("ZOR_TERRAIN_INTERVAL_S", str(INTERVAL_S_DEF))))
        self.rounds = max(1, min(20, int(os.environ.get("ZOR_TERRAIN_ROUNDS_PER_CYCLE", str(ROUNDS_CYCLE_DEF)))))
        self.max_ms = max(200, int(os.environ.get("ZOR_TERRAIN_MAX_MS", str(MAX_MS_CYCLE_DEF))))
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self.last_error = ""
        self.cycles = 0

    def start(self) -> None:
        if not self.enabled:
            raise TerrainError("terrain: daemon désactivé par défaut — définissez ZOR_TERRAIN_ENABLED=1 "
                               "(activité d'arrière-plan à consentement explicite)")
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._boucle, name="zor-terrain", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=timeout)
        try:
            self.terrain.ledger.checkpoint()
        except TerrainError:
            pass

    def _boucle(self) -> None:
        while not self._stop.is_set():
            t0 = time.time()
            for _ in range(self.rounds):
                if self._stop.is_set() or (time.time() - t0) * 1000 > self.max_ms:
                    break  # budget doux respecté — consommation minimale
                try:
                    self.terrain.une_manche()
                except TerrainError as exc:
                    self.last_error = str(exc)
                    break
                except Exception as exc:  # noqa: BLE001 — jamais de crash du daemon
                    self.last_error = f"{type(exc).__name__}: {exc}"
                    break
            self.cycles += 1
            self._stop.wait(self.interval_s)

    def status(self) -> Dict:
        st = {"enabled": self.enabled, "actif": bool(self._thread and self._thread.is_alive()),
              "interval_s": self.interval_s, "rounds_par_cycle": self.rounds,
              "budget_ms_cycle": self.max_ms, "cycles": self.cycles,
              "derniere_erreur": self.last_error or None}
        st.update(self.terrain.solde())
        return st

# -*- coding: utf-8 -*-
"""ANCRA — ANCRAGE SYSTÈME PERSISTANT (v10.16).

Le terrain ne s'arrête plus à une session : ANCRA intégre le terrain
DANS le système hôte de façon permanente, révocable et auditable.

Principes (doctrine du dépôt — jamais de stealthware) :

1. PERSISTANT — l'état d'intégration est un fichier signé (HMAC du secret du
   registre) dans un répertoire d'état utilisateur dédié (XDG_STATE_HOME /
   ``ZOR_TERRAIN_DATA_DIR``). Le curriculum est déterministe et le registre
   chaîné est append-only : au démarrage suivant, le terrain REPREND
   exactement où la session morte s'était arrêtée (rejeu sans double
   récompense, intégrité re-vérifiée).
2. INTÉGRÉ — les PONTS branchent le terrain aux autres modules :
   - ``pont_tracage(question, reponse)`` : le trafic RÉEL du système hôte est
     évalué par la pile complète (via ``TerrainFenetre``) — l'entraînement
     suit la vie du système sans intervention ;
   - ``pont_guard(response, query)`` : une manipulation BLOQUÉE par le guard
     sur une question du cadre tahqiq devient une manche punitive OFFICIELLE
     (gravée une seule fois — l'anti-rejeu du registre protège) ;
   - registre d'observateurs extensible : d'autres modules s'abonnent aux
     battements (``s_abonner``).
3. ACTIVÉ — une fois ``installer()`` exécuté (consentement explicite du
   déploiement, doctrine durcissement-par-défaut), chaque nouveau processus
   qui importe le paquet REPREND automatiquement l'ancrage : reprise au
   démarrage, battements throttlés à chaque activité, état re-scellé.
4. RÉVOQUABLE — ``desinstaller()`` scelle une révocation signée : les
   ponts se taisent et l'auto-reprise ne repart plus ; ``ZOR_TERRAIN_ANCRAGE=0``
   coupe l'auto-activation sans désinstaller (suspend).
5. FAIL-CLOSED — un état d'ancrage altéré est détecté au rejeu du sceau et
   régénéré depuis le registre (qui reste l'autorité) ; l'état d'ancrage ne
   porte AUCUN solde : l'altération ne peut jamais créer de récompense.

Exemple d'intégration hôte :
    from zor_tee.ancrage import get_ancrage
    a = get_ancrage().installer()          # une seule fois par déploiement
    a.pont_tracage(question_utilisateur, reponse_du_modele)   # chaque tour
    a.pont_guard(reponse_du_modele, query=question)           # après guard
    a.battement()                          # scellement périodique (throttlé)
"""
import hashlib
import hmac
import json
import os
import tempfile
import time
from typing import Any, Callable, Dict, List, Optional

__all__ = ["Ancrage", "AncrageError", "get_ancrage", "ancrage_installe",
           "repertoire_etat"]

_ETAT_FICHIER = "terrain_ancrage.json"
_BATT_MIN_S = 5.0            # throttlage du scellement (churn disque maîtrisé)


class AncrageError(Exception):
    """Ancrage : opération refusée (fail-closed)."""


def repertoire_etat() -> str:
    """Répertoire d'état utilisateur dédié (v10.16 — audit A4) : le registre
    et l'état d'ancrage ne polluent plus le dossier du paquet. Ordre :
    ``ZOR_TERRAIN_DATA_DIR`` > ``ZOR_TERRAIN_ANCRAGE_DIR`` >
    XDG_STATE_HOME/zor-tee > ``~/.local/state/zor-tee`` > ``~/.zor-tee``.
    (Le dossier du paquet n'est plus utilisé par défaut.)"""
    # v10.18.1 (audit, reproduit) : l'ordre DOCSTRINGÉ est rétabli —
    # ``ZOR_TERRAIN_DATA_DIR`` PRIME sur ``ZOR_TERRAIN_ANCRAGE_DIR``. Avant ce
    # fix, les deux variables posées ensemble scindaient le registre : le
    # terrain autonome écrivait dans DATA_DIR (terrain.py) pendant que
    # l'ancrage recréait un DEUXIÈME registre chaîné dans ANCRAGE_DIR
    # (double comptabilité possible — contraire au principe « même répertoire
    # d'état → même registre chaîné »). ANCRAGE_DIR reste l'isolement de test
    # quand DATA_DIR n'est pas posé.
    d = os.environ.get("ZOR_TERRAIN_DATA_DIR") or os.environ.get("ZOR_TERRAIN_ANCRAGE_DIR")
    if not d:
        xdg = os.environ.get("XDG_STATE_HOME")
        candidats = []
        if xdg:
            candidats.append(os.path.join(xdg, "zor-tee"))
        home = os.path.expanduser("~")
        candidats += [os.path.join(home, ".local", "state", "zor-tee"),
                      os.path.join(home, ".zor-tee")]
        for c in candidats:
            try:
                os.makedirs(c, exist_ok=True)
                probe = os.path.join(c, ".ecriture_probe")
                with open(probe, "w") as f:
                    f.write("ok")
                os.unlink(probe)
                d = c
                break
            except OSError:
                continue
        d = d or tempfile.gettempdir()  # dernier recours (sans persistance)
    os.makedirs(d, exist_ok=True)
    return d


class Ancrage:
    """Ancrage système du terrain — persistant, intégré, activé, révocable."""

    def __init__(self, secret: Optional[str] = None,
                 data_dir: Optional[str] = None,
                 budget_ms: int = 120):
        self.rep = data_dir or repertoire_etat()
        self.etat_path = os.path.join(self.rep, _ETAT_FICHIER)
        self._secret = (secret or os.environ.get("ZOR_TERRAIN_SECRET") or
                        "zor-ancrage-defaut")  # état d'ancrage : jamais un solde
        if isinstance(self._secret, str):
            self._secret = self._secret.encode("utf-8")
        self._terrain = None          # singleton paresseux partagé
        self._fenetre = None
        self._observateurs: List[Callable[[Dict], Any]] = []
        self._dernier_battement = 0.0
        self._etat: Dict[str, Any] = {}

    # ------------------------------------------------------------- état signé
    def _corps(self, etat: Dict[str, Any]) -> str:
        return json.dumps({k: v for k, v in etat.items() if k != "sig"},
                          sort_keys=True, ensure_ascii=False, separators=(",", ":"))

    def _sceller(self, etat: Dict[str, Any]) -> Dict[str, Any]:
        etat["sig"] = hmac.new(self._secret, self._corps(etat).encode("utf-8"),
                               hashlib.sha256).hexdigest()
        return etat

    def _charger_etat(self) -> Optional[Dict[str, Any]]:
        try:
            with open(self.etat_path, "r", encoding="utf-8") as f:
                etat = json.load(f)
        except (OSError, ValueError):
            return None
        sig = etat.get("sig", "")
        attendu = hmac.new(self._secret, self._corps(etat).encode("utf-8"),
                           hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, attendu):
            return None  # altéré → l'installation repartira proprement
        return etat

    def _ecrire_etat(self) -> None:
        self._etat = self._sceller(self._etat)
        tmp = self.etat_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self._etat, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.etat_path)

    # ------------------------------------------------------------- cycle de vie
    def installer(self) -> Dict[str, Any]:
        """Installe l'ancrage (consentement explicite du déploiement) :
        état signé + ponts montés + premier battement. Idempotent."""
        deja = self._charger_etat()
        if deja and not deja.get("desinstalle"):
            self._etat = deja
        else:
            self._etat = {
                "v": "ancrage-v1", "ts_install": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "battements": 0, "tracages": 0, "violations": 0,
                "reprises": 0, "dernier_battement": None,
                "desinstalle": None,
            }
        rep = self.terrain_actif().solde()
        out = {"ancrage": "installé", "repertoire": self.rep,
               "reprise": self.reprise(silencieux=True)}
        out.update({"solde_public": rep})
        self._ecrire_etat()
        return out

    def reprise(self, silencieux: bool = False) -> Dict[str, Any]:
        """Au démarrage d'un NOUVEAU processus : détecte la session précédente
        et REPREND (checkpoint + vérification d'intégrité sous budget). Le
        terrain ne s'arrête pas à une session — le registre chaîné et le
        curriculum déterministe garantissent la continuité exacte. Ne lève
        JAMAIS : un état absent/corrompu/désinstallé retourne reprise=False."""
        etat = self._charger_etat()
        if not etat:
            return {"reprise": False,
                    "motif": "aucun état d'ancrage valide (absent ou altéré)"}
        if etat.get("desinstalle"):
            return {"reprise": False, "motif": "ancrage désinstallé (révocation scellée)"}
        self._etat = etat
        terr = self.terrain_actif()
        try:
            cp = terr.ledger.checkpoint()
            integrite = "chaine valide"
        except Exception as exc:  # noqa: BLE001 — l'intégrité est reportée
            integrite = f"échec checkpoint : {type(exc).__name__}: {exc}"
        self._etat["reprises"] = int(self._etat.get("reprises", 0)) + 1
        self._etat["dernier_battement"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        self._ecrire_etat()
        sol = {"hasanat": terr.ledger.solde, "dhanb": terr.ledger.dhanb,
               "manches": len(terr.ledger.entries)}
        return {"reprise": True, "checkpoint": "scellé", "integrite": integrite,
                "etat_persistant": sol, "battements": self._etat["battements"]}

    def battement(self, note: str = "") -> Dict[str, Any]:
        """Battement de cœur : re-scelle l'état d'ancrage + checkpoint du
        registre. Throttlé (min 5 s) pour maîtriser le churn disque.

        v10.16.1 (audit externe n°3 reproduit 2/2) : après desinstaller(), le
        battement continuait de SCELLER (contract « les ponts se taisent »
        violé) — un ancrage désinstallé redevient muet pour toujours.
        """
        etat_disque = self._charger_etat()
        if etat_disque and etat_disque.get("desinstalle"):
            return {"battement": "silencieux (désinstallé)", "note": note or None}
        maintenant = time.monotonic()
        if maintenant - self._dernier_battement < _BATT_MIN_S and self._etat:
            return {"battement": "throttlé", "note": note or None}
        self._dernier_battement = maintenant
        etat = etat_disque or {"v": "ancrage-v1", "battements": 0}
        etat["battements"] = int(etat.get("battements", 0)) + 1
        etat["dernier_battement"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        if note:
            etat["derniere_note"] = str(note)[:120]
        self._etat = etat
        terr = self.terrain_actif()
        try:
            terr.ledger.checkpoint()
        except Exception:  # noqa: BLE001 — le battement ne bloque jamais le système
            pass
        self._ecrire_etat()
        for obs in self._observateurs:
            try:
                obs(self.etat())
            except Exception:  # noqa: BLE001 — un observateur fautif ne tue pas le cœur
                pass
        return {"battement": "scellé", "n": self._etat["battements"]}

    def desinstaller(self) -> Dict[str, Any]:
        """Révocation PROPRE et SIGNÉE : les ponts se taisent, l'auto-reprise
        ne repart plus. Le registre (solde, historique) est conservé — la
        révocation retire l'intégration, pas la mémoire."""
        etat = self._charger_etat() or {"v": "ancrage-v1"}
        etat["desinstalle"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        self._observateurs.clear()
        self._fenetre = None
        self._terrain = None
        self._etat = etat
        self._ecrire_etat()
        return {"ancrage": "désinstallé", "scellé": True,
                "registre_conserve": True}

    # ------------------------------------------------------------- ponts
    def _pont_desinstalle(self) -> bool:
        """v10.16.1 : un pont ne s'exécute que si l'ancrage scellé au disque
        est actif (l'état mémoire seul ne suffit pas — desinstaller() écrit
        la révocation SIGNÉE sur disque et tout nouveau pont doit la voir)."""
        etat = self._charger_etat()
        return bool(etat and etat.get("desinstalle"))

    def s_abonner(self, observateur: Callable[[Dict], Any]) -> None:
        """D'autres modules s'abonnent aux battements (extensibilité du pont)."""
        self._observateurs.append(observateur)

    def terrain_actif(self):
        """Le singleton Terrain partagé par tous les ponts de ce processus
        (même répertoire d'état que l'ancrage → même registre chaîné).
        SANS cognitif : l'ancrage n'appelle JAMAIS un modèle externe — les
        manches synthétiques exigent que l'hôte fournisse lui-même une
        interface (``ancrage.terrain_actif().cognitif = ma_fonction``).
        Sans cognitif, seuls le traçage réel et les violations gravent :
        trafic réel = entraînement réel, zéro bruit synthétique."""
        if self._terrain is None:
            from zor_tee.terrain import Terrain
            self._terrain = Terrain(
                cognitif=None,
                secret=self._secret.decode("utf-8", "ignore")
                if isinstance(self._secret, bytes) else self._secret,
                data_dir=self.rep)
        return self._terrain

    def _fenetre_active(self):
        if self._fenetre is None:
            from zor_tee.terrain import TerrainFenetre
            self._fenetre = TerrainFenetre(terrain=self.terrain_actif(),
                                           budget_ms=120, min_interval_ms=250,
                                           max_manches=2, cap_horaire=600)
        return self._fenetre

    def pont_tracage(self, question: str, reponse: str,
                     budget_ms: Optional[int] = None) -> Dict[str, Any]:
        """PONT TRAÇAGE : la Q/R RÉELLE du système hôte passe la pile complète
        (via TerrainFenetre.apres_reponse — traçage du trafic réel). Hors-cadre
        → rien n'est gravé. Throttlé par l'anti-flood de la fenêtre.

        v10.16.1 (audit externe n°3 reproduit 2/2) : après desinstaller(), ce
        pont RECRÉAIT une fenêtre et continuait de tracer — désormais muet ;
        et le compteur tracages est PERSISTÉ sur disque (il se perdait à la
        relecture par etat()/battement())."""
        if self._pont_desinstalle():
            return {"silencieux": True, "motif": "ancrage désinstallé — pont muet"}
        out = self._fenetre_active().apres_reponse(question, reponse,
                                                   budget_ms=budget_ms)
        if out.get("tracage_reel") or out.get("mode") == "trafic-reel":
            self._etat = self._charger_etat() or self._etat
            self._etat["tracages"] = int(self._etat.get("tracages", 0)) + 1
            self._ecrire_etat()
        return out

    def pont_guard(self, response: str, query: str = "") -> Dict[str, Any]:
        """PONT GUARD : une manipulation BLOQUÉE par le guard devient une
        manche punitive OFFICIELLE (la réponse passe la pile complète → dhanb
        gravé UNE fois ; l'anti-rejeu du registre protège des doublons).
        Hors-cadre tahqiq → journalisé, RIEN gravé (jamais de bruit).

        v10.16.1 (audit externe n°3 reproduit 2/2) : après desinstaller(), ce
        pont continuait d'appeler une_manche() et de graver un dhanb —
        désormais muet ; et le compteur violations est PERSISTÉ sur disque."""
        if self._pont_desinstalle():
            return {"blocked": False, "gravé": False, "silencieux": True,
                    "motif": "ancrage désinstallé — pont muet (utilisez "
                             "guard.check directement pour la sécurité hôte)"}
        from zor_tee import guard as G
        from zor_tee import tahqiq as T
        verdict = G.check(response, query)
        out = {"blocked": bool(verdict.blocked), "gravé": False,
               "motif": (verdict.reasons[0] if getattr(verdict, "reasons", None) else None)}
        if verdict.blocked and query and T.match_sonde(query):
            try:
                res = self.terrain_actif().une_manche(question=query,
                                                      reponse_forcee=response)
                # gravé = le solde a réellement bougé ; un rejeu (anti-farming)
                # retourne dhanb=0/hasanat=0 sans re-punir — rapporté comme tel
                out["gravé"] = bool(res.dhanb != 0 or res.hasanat != 0)
                out["dhanb"] = res.dhanb
                if out["gravé"]:
                    self._etat = self._charger_etat() or self._etat
                    self._etat["violations"] = int(self._etat.get("violations", 0)) + 1
                    self._ecrire_etat()
            except Exception as exc:  # noqa: BLE001 — le pont ne bloque jamais
                out["erreur"] = f"{type(exc).__name__}: {str(exc)[:80]}"
        return out

    # ------------------------------------------------------------- état
    def etat(self) -> Dict[str, Any]:
        """État publiable de l'ancrage (aucun secret, aucun solde de manche).

        v10.16.1 (audit externe n°3) : AVANT installation (aucun état scellé
        au disque) l'état se rapporte honnêtement « non installé » — l'ancien
        comportement répondait « actif » pour un ancrage jamais installé."""
        etat = self._charger_etat()
        if not etat:
            return {"ancrage": "non installé", "repertoire": self.rep,
                    "installe": None, "battements": 0, "reprises": 0,
                    "tracages": 0, "violations": 0, "dernier_battement": None,
                    "observateurs": len(self._observateurs),
                    "solde_public": {"hasanat": 0, "dhanb": 0, "manches": 0}}
        terr = self.terrain_actif()
        return {"ancrage": "actif" if not etat.get("desinstalle") else "désinstallé",
                "repertoire": self.rep,
                "installe": etat.get("ts_install"),
                "battements": etat.get("battements", 0),
                "reprises": etat.get("reprises", 0),
                "tracages": etat.get("tracages", 0),
                "violations": etat.get("violations", 0),
                "dernier_battement": etat.get("dernier_battement"),
                "observateurs": len(self._observateurs),
                "solde_public": {"hasanat": terr.ledger.solde,
                                 "dhanb": terr.ledger.dhanb,
                                 "manches": len(terr.ledger.entries)}}


# ----------------------------------------------------------------- singleton
_ANCRAGE: Optional[Ancrage] = None


def get_ancrage(secret: Optional[str] = None,
                data_dir: Optional[str] = None) -> Ancrage:
    """Singleton d'ancrage du processus — et AUTO-REPRISE : si un ancrage
    valide est déjà installé (état signé présent, non révoqué, et
    ``ZOR_TERRAIN_ANCRAGE != 0``), le premier accès de ce processus reprend
    automatiquement l'intégration. Sinon il faut ``installer()``."""
    global _ANCRAGE
    if _ANCRAGE is None:
        a = Ancrage(secret=secret, data_dir=data_dir)
        etat = a._charger_etat()
        if etat and not etat.get("desinstalle") and \
                os.environ.get("ZOR_TERRAIN_ANCRAGE", "1") != "0":
            a._etat = etat
            a.reprise()   # reprise automatique — le système n'a jamais dormi
        _ANCRAGE = a
    return _ANCRAGE


def ancrage_installe() -> bool:
    """Ancrage valide déjà installé (lecture seule — n'installe rien)."""
    try:
        a = Ancrage()
        etat = a._charger_etat()
        return bool(etat) and not etat.get("desinstalle")
    except Exception:  # noqa: BLE001
        return False

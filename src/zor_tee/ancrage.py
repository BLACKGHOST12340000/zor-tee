# -*- coding: utf-8 -*-
"""Ancrage local et révocable du Terrain, sans activité cachée.

L'hôte demande une fois l'installation via `get_ancrage().installer()`.
L'import est passif ; le premier accès via `get_ancrage()` dans un processus
reprend un état signé valide, sauf si `ZOR_TERRAIN_ANCRAGE=0`. Ce réglage
suspend également les ponts et battements, sans désinstaller. Les ponts ne
contactent pas de modèle ; les manches synthétiques sont pilotées par l'hôte.
La révocation conserve le registre mais interdit toute nouvelle gravure par
l'intégration. Un Terrain autonome reste un mécanisme distinct.
"""
import errno
import hashlib
import hmac
import json
import os
from ._local_storage import flush_file, sync_parent
import secrets
import tempfile
import threading
import time
from contextlib import contextmanager
from typing import Any, Callable, Dict, List, Optional

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
try:
    import msvcrt
except ImportError:  # POSIX
    msvcrt = None

__all__ = ["Ancrage", "AncrageError", "get_ancrage", "ancrage_installe",
           "repertoire_etat"]

_ETAT_FICHIER = "terrain_ancrage.json"
_BATT_MIN_S = 5.0
_MAX_ETAT = 16384
_VERROU_S = 5.0
_COMPTEURS = ("battements", "tracages", "violations", "reprises")


class AncrageError(Exception):
    """Ancrage : opération refusée (fail-closed)."""


def repertoire_etat() -> str:
    """Résout le répertoire en lecture seule, sans probe ni écriture."""
    d = os.environ.get("ZOR_TERRAIN_DATA_DIR") or os.environ.get("ZOR_TERRAIN_ANCRAGE_DIR")
    if d:
        return d
    xdg = os.environ.get("XDG_STATE_HOME")
    home = os.path.expanduser("~")
    primary = os.path.join(xdg, "zor-tee") if xdg else os.path.join(home, ".local", "state", "zor-tee")
    legacy = os.path.join(home, ".zor-tee")
    if not xdg and not os.path.exists(primary) and os.path.isdir(legacy):
        return legacy
    return primary


def _utc() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class Ancrage:
    """État local signé, distinct du verrou du registre Terrain."""

    def __init__(self, secret: Optional[str] = None,
                 data_dir: Optional[str] = None, budget_ms: int = 120):
        self.rep = os.path.abspath(data_dir or repertoire_etat())
        self.etat_path = os.path.join(self.rep, _ETAT_FICHIER)
        self._secret = secret or os.environ.get("ZOR_TERRAIN_SECRET") or os.environ.get("ZOR_HMAC_SECRET")
        if isinstance(self._secret, str):
            self._secret = self._secret.encode("utf-8")
        # Ne jamais réactiver un état gravé avec l'ancienne constante publique.
        if not isinstance(self._secret, bytes) or self._secret == b"zor-ancrage-defaut":
            self._secret = None
        self._terrain = None
        self._generation_terrain = None
        self._fenetre = None
        self._observateurs: List[Callable[[Dict], Any]] = []
        self._dernier_battement = None
        self._etat: Dict[str, Any] = {}
        self._budget_ms = budget_ms
        self._verrou_local = threading.local()

    @property
    def _cle_autorisee(self) -> bool:
        return bool(self._secret) and (
            os.environ.get("ZOR_TERRAIN_STRICT", "0") != "1" or len(self._secret) >= 32
        )

    @staticmethod
    def _suspendu() -> bool:
        return os.environ.get("ZOR_TERRAIN_ANCRAGE", "1") == "0"

    @staticmethod
    def _refus(motif: str, **fields) -> Dict[str, Any]:
        return {**fields, "motif": motif}

    def _corps(self, etat: Dict[str, Any]) -> str:
        return json.dumps({k: v for k, v in etat.items() if k != "sig"},
                          sort_keys=True, ensure_ascii=False, separators=(",", ":"))

    def _sceller(self, etat: Dict[str, Any]) -> Dict[str, Any]:
        if not self._cle_autorisee:
            raise AncrageError("clé d'ancrage requise (32 octets en mode strict)")
        return {**etat, "sig": hmac.new(self._secret, self._corps(etat).encode("utf-8"),
                                      hashlib.sha256).hexdigest()}

    @staticmethod
    def _date_valide(value: Any) -> bool:
        if not isinstance(value, str) or len(value) != 20:
            return False
        try:
            time.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            return False
        return True

    def _charger_etat(self) -> Optional[Dict[str, Any]]:
        if not self._cle_autorisee:
            return None
        try:
            from ._local_storage import read_regular
            # An authorized atomic os.replace can land between the inode
            # checks of read_regular() during an unlocked preflight read.
            # Retry only that explicit race, rechecking the entire path and
            # file every time; symlinks, malformed state, wrong HMAC and
            # persistent path changes remain fail-closed. All mutations
            # still independently re-read under the interprocess lock.
            for attempt in range(4):
                try:
                    brut = read_regular(self.etat_path, _MAX_ETAT)
                    break
                except ValueError as exc:
                    if str(exc) != "file changed or unsafe" or attempt == 3:
                        raise
            if len(brut) > _MAX_ETAT:
                return None
            etat = json.loads(brut.decode("utf-8"))
            if not isinstance(etat, dict) or etat.get("v") != "ancrage-v1":
                return None
            if not self._date_valide(etat.get("ts_install")):
                return None
            if not all(type(etat.get(c)) is int and etat[c] >= 0 for c in _COMPTEURS):
                return None
            for champ in ("dernier_battement", "desinstalle"):
                if champ not in etat or (etat[champ] is not None and not self._date_valide(etat[champ])):
                    return None
            generation = etat.get("generation")
            if "generation" in etat and (not isinstance(generation, str) or len(generation) != 32
                                          or any(c not in "0123456789abcdef" for c in generation)):
                return None
            sig = etat.get("sig")
            if not isinstance(sig, str) or len(sig) != 64 or not sig.isascii():
                return None
            attendu = self._sceller(etat)["sig"]
            return etat if hmac.compare_digest(sig, attendu) else None
        except (OSError, ValueError, RecursionError, AncrageError):
            return None

    def _motif_inactif(self, etat: Optional[Dict[str, Any]]) -> str:
        if self._suspendu():
            return "ancrage suspendu (ZOR_TERRAIN_ANCRAGE=0)"
        if not etat:
            return "aucun état d'ancrage valide (absent ou altéré)"
        if etat["desinstalle"]:
            return "ancrage désinstallé (révocation scellée)"
        return ""

    @contextmanager
    def _verrou_etat(self):
        # Ordre de verrouillage : ancrage -> registre. L'autorisation appelée
        # par Terrain ne prend jamais le verrou ancrage en sens inverse.
        if getattr(self._verrou_local, "actif", False):
            yield
            return
        if fcntl is None and msvcrt is None:
            raise AncrageError("verrou interprocessus indisponible")
        chemin = self.etat_path + ".lock"
        fd = os.open(chemin, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            deadline = time.monotonic() + _VERROU_S
            while True:
                try:
                    if fcntl is not None:
                        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    else:  # pragma: no cover - Windows
                        os.lseek(fd, 0, os.SEEK_SET)
                        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                    break
                except OSError as exc:
                    if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                        raise
                    if time.monotonic() >= deadline:
                        raise AncrageError("verrou d'ancrage occupé") from exc
                    time.sleep(.01)
            self._verrou_local.actif = True
            yield
        finally:
            self._verrou_local.actif = False
            os.close(fd)

    @contextmanager
    def transaction_active(self):
        """Sérialise une gravure locale de l'hôte avec la révocation."""
        motif = self._motif_inactif(self._charger_etat())
        if motif:
            raise AncrageError(motif)
        with self._verrou_etat():
            motif = self._motif_inactif(self._charger_etat())
            if motif:
                raise AncrageError(motif)
            yield

    def _ecrire_etat(self, etat: Dict[str, Any]) -> None:
        etat = self._sceller(etat)
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.rep,
                                             prefix=".terrain_ancrage-", delete=False) as f:
                tmp = f.name
                json.dump(etat, f, ensure_ascii=False, indent=1)
                flush_file(f)
            os.replace(tmp, self.etat_path)
            tmp = None
            sync_parent(self.etat_path)
            self._etat = etat
        finally:
            if tmp is not None:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass

    def installer(self) -> Dict[str, Any]:
        """Installation explicite, idempotente ; jamais d'écrasement d'un état invalide."""
        from zor_tee.terrain import TerrainError
        if not self._cle_autorisee:
            return self._refus("clé d'ancrage requise (32 octets en mode strict)",
                               ancrage="refusé")
        if self._suspendu():
            return self._refus("ancrage suspendu", ancrage="refusé")
        try:
            if os.path.lexists(self.etat_path) and self._charger_etat() is None:
                return self._refus("état d'ancrage invalide ; intervention manuelle requise", ancrage="refusé")
            from zor_tee.terrain import preparer_terrain
            preparer_terrain()
            os.makedirs(self.rep, mode=0o700, exist_ok=True)
            with self._verrou_etat():
                if self._suspendu():
                    return self._refus("ancrage suspendu", ancrage="refusé")
                deja = self._charger_etat()
                if deja is None and os.path.lexists(self.etat_path):
                    return self._refus("état d'ancrage invalide ; intervention manuelle requise", ancrage="refusé")
                nouvelle = not deja or bool(deja["desinstalle"])
                if nouvelle:
                    stamp = _utc()
                    candidat = {
                        "v": "ancrage-v1", "ts_install": stamp, "battements": 1,
                        "tracages": 0, "violations": 0, "reprises": 0,
                        "dernier_battement": stamp, "desinstalle": None,
                        "generation": secrets.token_hex(16),
                    }
                    terr = self._initialiser_terrain(candidat)
                    terr.ledger.checkpoint()
                    self._ecrire_etat(candidat)
                else:
                    terr = self._initialiser_terrain(deja)
                    terr.ledger.actualiser()
                return {"ancrage": "installé", "nouvelle_installation": nouvelle,
                        "repertoire": self.rep, "solde_public": terr.solde()}
        except (AncrageError, TerrainError, OSError, ValueError, TypeError, AttributeError) as exc:
            return self._refus(f"installation impossible : {type(exc).__name__}", ancrage="refusé")

    def reprise(self, silencieux: bool = False) -> Dict[str, Any]:
        """Reprise explicite ou au premier accès ; échec durable rapporté sans faux succès."""
        from zor_tee.terrain import TerrainError
        etat = self._charger_etat()
        motif = self._motif_inactif(etat)
        if motif:
            return self._refus(motif, reprise=False)
        try:
            from zor_tee.terrain import preparer_terrain
            preparer_terrain()
            with self._verrou_etat():
                etat = self._charger_etat()
                motif = self._motif_inactif(etat)
                if motif:
                    return self._refus(motif, reprise=False)
                terr = self.terrain_actif()
                terr.ledger.actualiser()
                terr.ledger.checkpoint()
                etat["reprises"] += 1
                etat["dernier_battement"] = _utc()
                self._ecrire_etat(etat)
                sol = {"hasanat": terr.ledger.solde, "dhanb": terr.ledger.dhanb,
                       "manches": len(terr.ledger.entries)}
                return {"reprise": True, "checkpoint": "scellé", "integrite": "chaine valide",
                        "etat_persistant": sol, "battements": etat["battements"]}
        except (AncrageError, TerrainError, OSError, ValueError, TypeError, AttributeError) as exc:
            return self._refus(f"reprise impossible : {type(exc).__name__}",
                               reprise=False, checkpoint="non confirmé")

    def battement(self, note: str = "") -> Dict[str, Any]:
        """Checkpoint et état scellés ; aucune notification sous verrou."""
        from zor_tee.terrain import TerrainError
        etat = self._charger_etat()
        motif = self._motif_inactif(etat)
        if motif:
            statut = "silencieux (désinstallé)" if etat and etat.get("desinstalle") else "silencieux"
            return self._refus(motif, battement=statut, note=note or None)
        try:
            with self._verrou_etat():
                etat = self._charger_etat()
                motif = self._motif_inactif(etat)
                if motif:
                    statut = "silencieux (désinstallé)" if etat and etat.get("desinstalle") else "silencieux"
                    return self._refus(motif, battement=statut, note=note or None)
                maintenant = time.monotonic()
                if self._dernier_battement is not None and maintenant - self._dernier_battement < _BATT_MIN_S:
                    return {"battement": "throttlé", "note": note or None}
                terr = self.terrain_actif()
                terr.ledger.actualiser()
                terr.ledger.checkpoint()
                etat["battements"] += 1
                etat["dernier_battement"] = _utc()
                if note:
                    etat["derniere_note"] = str(note)[:120]
                self._ecrire_etat(etat)
                self._dernier_battement = maintenant
        except (AncrageError, TerrainError, OSError, ValueError, TypeError, AttributeError) as exc:
            return self._refus(f"battement impossible : {type(exc).__name__}", battement="non scellé")
        for obs in list(self._observateurs):
            try:
                obs(self.etat())
            except Exception:
                pass
        return {"battement": "scellé", "n": etat["battements"]}

    def desinstaller(self) -> Dict[str, Any]:
        """Révocation idempotente. Permise même en suspension explicite."""
        if not self._charger_etat():
            return self._refus("aucun état d'ancrage valide (absent ou altéré)",
                               ancrage="refusé", scellé=False)
        try:
            with self._verrou_etat():
                etat = self._charger_etat()
                if not etat:
                    return self._refus("aucun état d'ancrage valide (absent ou altéré)",
                                       ancrage="refusé", scellé=False)
                if not etat["desinstalle"]:
                    etat["desinstalle"] = _utc()
                    self._ecrire_etat(etat)
                else:
                    # A previous rename may have succeeded before a sync error.
                    sync_parent(self.etat_path)
                self._observateurs.clear()
                self._fenetre = None
                self._terrain = None
                return {"ancrage": "désinstallé", "scellé": True, "registre_conserve": True}
        except (AncrageError, OSError, ValueError) as exc:
            return self._refus(f"révocation impossible : {type(exc).__name__}", ancrage="refusé", scellé=False)

    def s_abonner(self, observateur: Callable[[Dict], Any]) -> None:
        """Abonne un observateur local aux battements."""
        self._observateurs.append(observateur)

    @staticmethod
    def _generation_etat(etat: Dict[str, Any]) -> str:
        # Les états v1 complets continuent de fonctionner sans migration.
        return etat.get("generation") or ("v1:" + etat["ts_install"])

    def terrain_actif(self):
        """Terrain de l'intégration ; aucune interface modèle par défaut."""
        etat = self._charger_etat()
        motif = self._motif_inactif(etat)
        if motif:
            raise AncrageError(motif)
        if self._terrain is not None and self._generation_terrain == self._generation_etat(etat):
            return self._terrain
        with self.transaction_active():
            return self._initialiser_terrain(self._charger_etat())

    def _initialiser_terrain(self, etat: Dict[str, Any]):
        generation = self._generation_etat(etat)
        if self._terrain is None or generation != self._generation_terrain:
            from zor_tee.terrain import Terrain

            def autorise():
                courant = self._charger_etat()
                return not self._motif_inactif(courant) and generation == self._generation_etat(courant)

            terrain = Terrain(cognitif=None, secret=self._secret, data_dir=self.rep)
            terrain._ancrage_autorise = autorise
            terrain._ancrage_transaction = self._verrou_etat
            self._fenetre = None
            self._terrain = terrain
            self._generation_terrain = generation
        return self._terrain

    def _fenetre_active(self):
        terr = self.terrain_actif()
        if self._fenetre is None:
            from zor_tee.terrain import TerrainFenetre

            # Real tracing only: never run optional model work while holding
            # the consent lock. This does not start a daemon.
            self._fenetre = TerrainFenetre(terrain=terr, synthetic_inline=False,
                                           budget_ms=self._budget_ms, min_interval_ms=250,
                                           max_manches=2, cap_horaire=600)
        return self._fenetre

    def pont_tracage(self, question: str, reponse: str,
                     budget_ms: Optional[int] = None) -> Dict[str, Any]:
        """Trace un tour hôte réel seulement après consentement valide."""
        from zor_tee.terrain import TerrainError
        motif = self._motif_inactif(self._charger_etat())
        if motif:
            return self._refus(motif, silencieux=True)
        try:
            from zor_tee.terrain import preparer_terrain
            preparer_terrain()
            with self._verrou_etat():
                etat = self._charger_etat()
                motif = self._motif_inactif(etat)
                if motif:
                    return self._refus(motif, silencieux=True)
                out = self._fenetre_active().apres_reponse(question, reponse, budget_ms=budget_ms)
                if out.get("tracage_reel") or out.get("mode") == "trafic-reel":
                    etat["tracages"] += 1
                    try:
                        self._ecrire_etat(etat)
                    except (OSError, ValueError, AncrageError) as exc:
                        return {**out, "etat_scelle": False,
                                "motif_ancrage": f"scellement impossible : {type(exc).__name__}"}
                return out
        except (AncrageError, TerrainError, OSError, ValueError, TypeError, AttributeError) as exc:
            return self._refus(f"traçage impossible : {type(exc).__name__}", silencieux=True)

    def pont_guard(self, response: str, query: str = "") -> Dict[str, Any]:
        """Évalue toujours Guard ; la gravure punitive exige un ancrage valide."""
        from zor_tee import guard as G
        from zor_tee import tahqiq as T
        verdict = G.check(response, query)
        out = {"blocked": bool(verdict.blocked), "gravé": False,
               "motif": (verdict.reasons[0] if getattr(verdict, "reasons", None) else None)}
        motif = self._motif_inactif(self._charger_etat())
        if motif:
            return {**out, "silencieux": True, "motif_ancrage": motif}
        if verdict.blocked and query and T.match_sonde(query):
            try:
                with self._verrou_etat():
                    etat = self._charger_etat()
                    motif = self._motif_inactif(etat)
                    if motif:
                        return {**out, "silencieux": True, "motif_ancrage": motif}
                    res = self.terrain_actif().une_manche(question=query,
                                                          reponse_forcee=response)
                    # gravé = le solde a réellement bougé ; un rejeu (anti-farming)
                    # retourne dhanb=0/hasanat=0 sans re-punir — rapporté comme tel
                    out["gravé"] = bool(res.dhanb != 0 or res.hasanat != 0)
                    out["dhanb"] = res.dhanb
                    if out["gravé"]:
                        etat["violations"] += 1
                        self._ecrire_etat(etat)
            except Exception as exc:  # noqa: BLE001 — le pont ne bloque jamais
                out["erreur"] = f"{type(exc).__name__}: {str(exc)[:80]}"
        return out


    def _solde_checkpoint(self) -> Optional[Dict[str, int]]:
        """Dernier checkpoint scellé, sans ouvrir ni régénérer le registre."""
        try:
            with open(os.path.join(self.rep, "terrain_checkpoint.json"), "rb") as f:
                brut = f.read(_MAX_ETAT + 1)
            if len(brut) > _MAX_ETAT:
                return None
            cp = json.loads(brut.decode("utf-8"))
            if not isinstance(cp, dict):
                return None
            sig = cp.pop("sig", None)
            if not isinstance(sig, str) or len(sig) != 64 or not sig.isascii():
                return None
            corps = json.dumps(cp, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            expected = hmac.new(self._secret, corps.encode("utf-8"), hashlib.sha256).hexdigest()
            keys = ("hasanat", "dhanb", "manches")
            if hmac.compare_digest(sig, expected) and all(type(cp.get(k)) is int for k in keys):
                return {k: cp[k] for k in keys}
        except (OSError, ValueError, RecursionError):
            pass
        return None

    def etat(self) -> Dict[str, Any]:
        """Consulte l'état, sans installer ni déclencher une reprise."""
        from zor_tee.terrain import TerrainError
        etat = self._charger_etat()
        statut = "non installé"
        solde = {"hasanat": 0, "dhanb": 0, "manches": 0}
        if etat:
            statut = "désinstallé" if etat["desinstalle"] else "actif"
            if self._motif_inactif(etat):
                solde = self._solde_checkpoint()
            else:
                try:
                    with self.transaction_active():
                        terr = self.terrain_actif()
                        terr.ledger.actualiser()
                    solde = {"hasanat": terr.ledger.solde, "dhanb": terr.ledger.dhanb,
                             "manches": len(terr.ledger.entries)}
                except (AncrageError, TerrainError, OSError, ValueError, AttributeError, TypeError):
                    # A concurrent suspension/revocation can have won between
                    # reading state and opening the ledger.
                    etat = self._charger_etat()
                    if etat and self._motif_inactif(etat):
                        statut = "désinstallé" if etat["desinstalle"] else "actif"
                        solde = self._solde_checkpoint()
                    else:
                        statut = "registre invalide"
        elif os.path.lexists(self.etat_path):
            statut = "état invalide"
        return {"ancrage": statut, "suspendu": self._suspendu(), "repertoire": self.rep,
                "installe": etat.get("ts_install") if etat else None,
                **{k: etat.get(k, 0) if etat else 0 for k in _COMPTEURS},
                "dernier_battement": etat.get("dernier_battement") if etat else None,
                "observateurs": len(self._observateurs), "solde_public": solde}


_ANCRAGE: Optional[Ancrage] = None
_ANCRAGE_LOCK = threading.Lock()


def get_ancrage(secret: Optional[str] = None,
                data_dir: Optional[str] = None) -> Ancrage:
    """Premier accès du processus : reprise d'un ancrage déjà installé."""
    global _ANCRAGE
    with _ANCRAGE_LOCK:
        if _ANCRAGE is None:
            a = Ancrage(secret=secret, data_dir=data_dir)
            if not a._motif_inactif(a._charger_etat()):
                a.reprise()
            _ANCRAGE = a
    return _ANCRAGE


def ancrage_installe() -> bool:
    """Indique si une installation valide non révoquée existe, même suspendue."""
    etat = Ancrage()._charger_etat()
    return bool(etat and not etat["desinstalle"])

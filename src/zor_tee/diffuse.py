# -*- coding: utf-8 -*-
"""zor_tee.diffuse — diffusion post-clone et propagation par voisins (v10.9.10).

À la demande de l'opérateur ou d'un hôte autorisé, le module prépare
**une** invitation à partager le lien public du dépôt avec des pairs qui
veulent le tester. Aucun destinataire n'est recherché automatiquement ;
aucun push, ni remise sans transport explicitement branché.

v10.9.10 — **diffusion par les voisins** : l'annonce porte le lien public du
dépôt et des métadonnées de voisinage (``relay``) ; un voisin qui la reçoit
peut 1) aller tester lui-même (protocole universel) ou 2) la re-diffuser à
ses propres voisins via ``relay_for`` — chacun s'inscrit dans la chaîne de
provenance, jusqu'à ``max_hops`` sauts.

MÉTHODE RETENUE (analyse comparative) :
- **Flooding** — écarté : chaque voisin transmet à tous → explosion, spam.
- **Gossip anti-entropy push-pull** — écarté : sessions continues, lourd.
- **Gossip épidémique borné (retenu)** : chaque relais transmet à au plus
  ``fanout`` voisins et seulement s'il le DÉSIRE (consentement par saut),
  avec TTL (``max_hops``) et anti-boucle (chaîne d'identités sans doublon).
  Couverture en O(log_f N) rondes pour un coût linéaire — le compromis
  épidémique classique, plafonné pour l'anti-spam.

GARDE-FOUS (inchangés + nouveaux) :
- **One-shot anti-spam** : une émission par (fingerprint, jour civile),
  ledger fichier ``outbox/.emitted`` + ledger mémoire borné — un dépôt ne
  re-diffuse qu'UNE annonce par jour, même s'il reçoit plusieurs fois.
- **Consentement par saut** : ``relay_for`` ne s'exécute que sur décision
  du relais ; aucun auto-relay, aucune opération réseau sans transport
  branché explicitement.
- **Anti-boucle + TTL** : chaîne d'identités sans doublon, ``hops ≤
  max_hops`` (défaut 6), fanout ∈ [1, 3], identifiants ≤ 64 chars, payload
  ≤ 8 Ko — tout dépassement est rejeté par ``verify`` (fail-closed).
- **Intégrité du contenu** : la clé HMAC dérivée du fingerprint couvre tout
  le payload (lien compris) — un relais ne peut pas modifier le dépôt visé
  sans casser la signature ; il ne peut qu'ajouter son saut (re-signature).
  Les noms de la chaîne sont déclaratifs (pas de PKI hors stdlib) ; la
  provenance d'auteur reste ancrée sur le fingerprint du dépôt cloné.
- **Zéro PII** : identifiants choisis par l'opérateur, jamais hostname/
  utilisateur/chemin machine ; le lien public du dépôt est configurable
  (``ZOR_DIFFUSE_REPO_URL``).
- **Fail-closed + opt-out** : champs inconnus, expiration (14 j), types et
  bornes rejetés ; exceptions de transport absorbées ; ``ZOR_DIFFUSE=0``.
"""
import hashlib
import hmac
import math
import threading
import unicodedata
import json
import os
import shutil
import tempfile
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from ._textnorm import ensure_str  # v10.9.15 (audit chercheurs B4c/B4d) : coercition défensive

_DOMAIN = b"zor-tee/diffuse/v1\x00"  # séparation de domaine HMAC (audit V-05)


def _zor_version() -> str:
    """Version du paquet zor_tee (import paresseux anti-cycle)."""
    try:
        from . import __version__ as _v
        return _v
    except Exception:  # pragma: no cover
        return "11.20.0"


def _canonical(obj) -> str:
    """JSON canonique du dépôt (même normalisation que seed._sign).

    v10.11 (audit externe M-4) : ``allow_nan=False`` — NaN/Infinity ne sont
    pas du JSON (RFC 8259) ; une donnée non finie dans un payload lève
    (fail-closed) au lieu de produire un document non interopérable."""
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False)

__all__ = [
    "compose", "sign", "verify", "activate", "register_transport", "relay_for",
    "BroadcastPayload", "ActivationReport",
]

_TRANSPORT: Optional[Callable[..., bool]] = None

# v10.11 (audit externe M-4) : verrou d'activation — sérialise activate() entre
# threads (check one-shot + budget journalier non atomiques sans lui).
_ACTIVATE_LOCK = threading.Lock()

_TYPE = "zor-tee-invite"
_MAX_AGE_S = 14 * 86400  # une invitation valable 14 jours
_PAYLOAD_FIELDS_V1 = ("domain", "fingerprint", "invitation", "payload_id", "ts", "type", "version")
_PAYLOAD_FIELDS_V2 = ("domain", "fingerprint", "invitation", "payload_id", "relay", "repo_url", "ts", "type", "version")
_SIGNED_FIELDS = ("payload", "signature")
_RELAY_KEYS = ("chain", "fanout", "hops", "max_hops", "originator")

REPO_URL_DEFAULT = "https://github.com/BLACKGHOST12340000/zor-tee"
_MAX_HOPS = 6
_MAX_CHAIN = _MAX_HOPS + 2
_FANOUT_MIN, _FANOUT_MAX = 1, 3
_MAX_IDENT = 64
_MAX_URL = 300
_MAX_BODY = 8192


def register_transport(fn: Optional[Callable[..., bool]]) -> None:
    """Brancher un canal de remise (opt-in explicite de l'opérateur).

    ``fn(signed: dict) -> bool`` reçoit l'annonce signée (dict) et retourne
    exactement True si le canal a confirmé la remise. Sans branchement, aucune remise
    réseau n'a lieu : l'outbox locale reste le seul canal. Une exception du
    transport est absorbée (fail-closed) — l'outbox conserve l'annonce."""
    global _TRANSPORT
    _TRANSPORT = fn


@dataclass
class BroadcastPayload:
    """Annonce de diffusion composée (immutable dans les faits : figée)."""
    payload: Dict[str, object]
    payload_id: str


@dataclass
class ActivationReport:
    """Rapport d'activation post-clone."""
    activated: bool
    emitted: bool
    reason: str = ""
    path: str = ""
    payload_id: str = ""
    transport_ok: Optional[bool] = None
    details: List[str] = field(default_factory=list)


def _repo_fingerprint(repo_root: Path) -> str:
    """SHA256 du manifeste du dépôt — identité du dépôt SANS PII.

    La provenance git (le dépôt que le destinataire a cloné) porte
    l'authenticité ; le fingerprint ne transmet aucune donnée de machine.

    v10.16.1 (audit externe D2 reproduit) : pour tout dossier SANS
    seed/manifest.json ET SANS sources, le repli hachait une donnée VIDE —
    tous ces dossiers partageaient la même empreinte (et donc le registre
    _LEDGER global). Le repli dégénéré (aucun fichier source) intègre
    désormais le chemin canonique du dossier : deux dépôts distincts ne
    partagent plus d'identité ; deux copies de contenu identique (le cas
    nominal « même dépôt ») restent, elles, indiscernables par dessein.
    """
    man = repo_root / "seed" / "manifest.json"
    data = man.read_bytes() if man.exists() else b""
    if not data:
        # repli : empreinte du contenu source (déterministe, ordonné)
        h = hashlib.sha256()
        root = repo_root / "src" / "zor_tee"
        files = sorted(root.glob("*.py")) if root.exists() else []
        for p in files:
            h.update(p.name.encode())
            h.update(p.read_bytes())
        if files:
            data = h.hexdigest().encode()
        else:
            # dossier dégénéré (ni manifeste, ni sources) : identité locale
            data = ("empty-root:" + os.path.realpath(str(repo_root))).encode()
    return hashlib.sha256(data).hexdigest()


def _repo_url() -> str:
    url = os.environ.get("ZOR_DIFFUSE_REPO_URL", REPO_URL_DEFAULT)
    return url.strip()


def compose(repo_root: Optional[str] = None, now: Optional[int] = None,
            repo_url: Optional[str] = None, originator: Optional[str] = None) -> BroadcastPayload:
    """Composer l'annonce (déterministe : payload_id stable à ``now`` fixe).

    ``repo_url`` : lien public du dépôt à faire tester (défaut : env
    ``ZOR_DIFFUSE_REPO_URL``, sinon REPO_URL_DEFAULT). ``originator`` :
    identifiant du voisin d'origine (déclaratif, ≤ 64 chars, défaut
    "origin") — inscrit dans la chaîne de voisinage."""
    import time
    ts = int(now if now is not None else time.time())
    root = Path(repo_root) if repo_root else Path.cwd()
    fp = _repo_fingerprint(root)
    url = (repo_url or _repo_url())[:_MAX_URL]
    orig = (originator or "origin")[:_MAX_IDENT]
    payload: Dict[str, object] = {
        "type": _TYPE,
        "domain": "diffuse",
        "version": _zor_version(),
        "fingerprint": fp,
        "ts": ts,
        "repo_url": url,
        "relay": {
            "originator": orig,
            "chain": [],
            "hops": 0,
            "max_hops": _MAX_HOPS,
            "fanout": _FANOUT_MAX,
        },
        "invitation": "Découvrir ZOR-TEE : " + url + ". Test facultatif : zor-tee universal. "
                      "Si vous le trouvez utile, vous pouvez partager ce lien avec des pairs "
                      "qui souhaitent le recevoir. Aucun relais n'est requis.",
        "payload_id": "",
    }
    body = _canonical({k: v for k, v in payload.items() if k != "payload_id"})
    payload["payload_id"] = hashlib.sha256(body.encode("utf-8")).hexdigest()
    return BroadcastPayload(payload=payload, payload_id=str(payload["payload_id"]))


def _signing_key(fingerprint: str) -> bytes:
    """Clé HMAC dérivée publiquement du fingerprint — aucun secret transmis.

    NB (constat C-03, audit externe) : cette clé est RECONSTRUCTIBLE par
    n'importe qui — la signature protège l'INTÉGRITÉ du transport, pas
    l'AUTHENTICITÉ de l'origine. Pour l'authentification, fournir un secret
    opérateur via ``ZOR_DIFFUSE_SECRET`` (cf. ``sign(secret=...)`` et
    ``verify(require_auth=True)``)."""
    return hashlib.sha256(_DOMAIN + fingerprint.encode("utf-8")).digest()


_SECRET_ENV = "ZOR_DIFFUSE_SECRET"


def _check_secret_strength(secret: str) -> None:
    """v10.9.15 (audit chercheurs B4h) : politique seed/hifz alignée — un
    secret d'authentification d'origine de moins de 8 octets est REFUSÉ
    (ValueError, fail-loud sur la configuration), un secret de 8 à 31 octets
    déclenche un avertissement via logging (si disponible)."""
    n = len(secret.encode("utf-8"))
    if n < 8:
        raise ValueError(
            "ZOR_DIFFUSE_SECRET trop court (%d octets < 8) — refus (alignement "
            "seed/hifz, audit chercheurs B4h) ; utiliser un secret d'au moins "
            "32 octets." % n
        )
    if n < 32:
        try:
            import logging
            logging.getLogger(__name__).warning(
                "zor_tee.diffuse: secret d'authentification de %d octets — "
                "entropie potentiellement insuffisante (recommande >= 32 "
                "octets) ; audit chercheurs B4h", n,
            )
        except Exception:
            pass  # logging indisponible/mal configuré : l'avertissement ne fait jamais planter


def _auth_key(secret: str, fingerprint: str) -> bytes:
    """v10.9.12 (C-03, audit testeurs) : clé d'authentification d'ORIGINE —
    HMAC du secret opérateur (jamais transmis, jamais dérivé de données
    publiques). Séparation de domaine propre via ``auth\\x00``."""
    return hmac.new(secret.encode("utf-8"), _DOMAIN + b"auth\x00" + fingerprint.encode("utf-8"), hashlib.sha256).digest()


def sign(payload: BroadcastPayload, *, secret: Optional[str] = None) -> Dict[str, object]:
    """Signer l'annonce : anti-corruption de transport + liaison au dépôt.

    v10.9.12 (C-03) : si ``secret`` (ou l'env ``ZOR_DIFFUSE_SECRET``) est
    fourni, une ``auth_sig`` d'authentification d'origine est ajoutée —
    quiconque ne possède PAS le secret ne peut plus forger une annonce
    authentifiée. Sans secret, comportement historique (intégrité seule)."""
    body = _canonical(dict(payload.payload))
    sig = hmac.new(_signing_key(str(payload.payload["fingerprint"])), body.encode("utf-8"), hashlib.sha256).hexdigest()
    out: Dict[str, object] = {"payload": dict(payload.payload), "signature": sig}
    s = secret if secret is not None else os.environ.get(_SECRET_ENV)
    if s:
        # v10.9.15 (audit chercheurs B4h) : refus ValueError (< 8 octets) et
        # avertissement (< 32) AVANT de produire une auth_sig dérivée d'une clé
        # faible — cohérent avec seed.build()/hifz._get_hifz_secret().
        _check_secret_strength(s)
        out["auth_sig"] = hmac.new(
            _auth_key(s, str(payload.payload["fingerprint"])), body.encode("utf-8"), hashlib.sha256
        ).hexdigest()
    return out


def _check_relay(relay) -> Tuple[bool, str]:
    """Valider les métadonnées de voisinage (fail-closed, bornes strictes)."""
    if not isinstance(relay, dict) or set(relay.keys()) != set(_RELAY_KEYS):
        return False, "relay fields invalid"
    orig, chain = relay["originator"], relay["chain"]
    hops, mx, fan = relay["hops"], relay["max_hops"], relay["fanout"]
    if not isinstance(orig, str) or not (1 <= len(orig) <= _MAX_IDENT):
        return False, "originator invalid"
    if not isinstance(chain, list) or len(chain) > _MAX_CHAIN:
        return False, "chain too long"
    if not all(isinstance(c, str) and 1 <= len(c) <= _MAX_IDENT for c in chain):
        return False, "chain entries invalid"
    # v10.9.13 (diffuse-3, audit testeurs) : normalisation NFC — « élise » NFC
    # vs « e\u0301lise » NFD ne devaient pas contourner l'anti-boucle.
    orig = unicodedata.normalize("NFC", orig)
    chain_n = [unicodedata.normalize("NFC", c) for c in chain]
    if len(set(chain_n)) != len(chain_n):
        return False, "loop detected in chain"
    # v10.9.13 (diffuse-2, audit testeurs) : bool est un int en Python —
    # type() strict exigé, sinon True/False passent comme compteurs.
    if not all(type(h) is int for h in (hops, mx, fan)):
        return False, "relay counters not int"
    # v10.9.13 (diffuse-3, audit testeurs) : max_hops borné par _MAX_HOPS
    # (la chaîne réelle ne dépasse jamais _MAX_CHAIN = _MAX_HOPS + 2).
    if not (1 <= mx <= _MAX_HOPS) or not (0 <= hops <= mx) or not (_FANOUT_MIN <= fan <= _FANOUT_MAX):
        return False, "relay counters out of bounds"
    # v10.9.15 (audit chercheurs B4b) : cohérence chaîne/compteur — « hops=0
    # avec une chaîne de 8 maillons contenant l'originator » était accepté.
    # Deux formes légitimes uniquement :
    #   - chaîne pure de relais : hops == len(chain) (relay_for ; chaîne vide
    #     et hops 0 pour l'annonce d'origine) ;
    #   - chaîne avec l'originator en TÊTE : hops == len(chain) - 1 avec
    #     hops >= 1 (le chaînon initial est l'originator).
    # L'originator ne réapparaît JAMAIS après la tête (auto-relais = boucle).
    if orig in chain_n[1:]:
        return False, "originator reappears in relay chain"
    if chain_n and chain_n[0] == orig:
        if hops < 1 or hops != len(chain_n) - 1:
            return False, "relay hops/chain inconsistent"
    elif hops != len(chain_n):
        return False, "relay hops/chain inconsistent"
    return True, "ok"


def verify(signed: Dict[str, object], now: Optional[int] = None,
           max_age_s: int = _MAX_AGE_S, require_auth: bool = False,
           secret: Optional[str] = None) -> Tuple[bool, str]:
    """Vérifier une annonce reçue (fail-closed, jamais True par défaut).

    Accepte les deux formes : v10.9.9 (sans voisinage) et v10.9.10 (avec
    ``relay`` + ``repo_url``) — dans les deux cas champs exacts, bornes
    strictes, signature, fenêtre temporelle et taille du payload.

    v10.11 (audit externe M-4) : ``secret`` — symétrie avec ``sign(secret=)``
    ; la vérification de l'authentification d'origine pouvait se faire avec
    l'env ``ZOR_DIFFUSE_SECRET`` mais pas avec le même paramètre que la
    signature. Priorité : paramètre ``secret`` > env."""
    import time
    # v10.9.13 (C-03, audit testeurs) : secret d'origine configuré →
    # l'authentification est EXIGÉE par défaut ; une annonce integrity-only
    # ne traverse plus la diffusion quand l'opérateur a choisi un secret.
    if require_auth is False and (secret is not None or os.environ.get(_SECRET_ENV)):
        require_auth = True
    if not isinstance(signed, dict):
        return False, "not a dict"
    if set(signed.keys()) not in (set(_SIGNED_FIELDS), set(_SIGNED_FIELDS) | {"auth_sig"}):
        return False, "unexpected fields"
    payload = signed["payload"]
    if not isinstance(payload, dict):
        return False, "payload not a dict"
    fields = set(payload.keys())
    if fields == set(_PAYLOAD_FIELDS_V2):
        rok, rwhy = _check_relay(payload["relay"])
        if rok is False:
            return False, rwhy
        url = payload["repo_url"]
        if not isinstance(url, str) or not (1 <= len(url) <= _MAX_URL) or not url.startswith("https://"):
            return False, "repo_url invalid"
        # v10.9.15 (audit chercheurs B4f) : hygiène alignée sur
        # cascade.receive_repo_bundle — une repo_url portant des caractères de
        # contrôle (« \n--upload-pack=evil » = injection d'arguments git) ou des
        # espaces internes est refusée (fail-closed).
        if any(ord(c) < 32 or ord(c) == 127 or c.isspace() for c in url):
            return False, "unsafe characters in repo_url"
    elif fields != set(_PAYLOAD_FIELDS_V1):
        return False, "unexpected payload fields"
    if not all(isinstance(payload[k], str) for k in _PAYLOAD_FIELDS_V1 if k != "ts"):
        return False, "wrong field types"
    if type(payload["ts"]) is not int:
        return False, "ts not int"
    if len(payload["fingerprint"]) != 64:
        return False, "fingerprint not sha256"
    if payload["type"] != _TYPE or payload["domain"] != "diffuse":
        return False, "wrong type/domain"
    body = _canonical(payload)
    if len(body) > _MAX_BODY:
        return False, "payload too large"
    expected = hmac.new(_signing_key(str(payload["fingerprint"])), body.encode("utf-8"), hashlib.sha256).hexdigest()
    # v10.9.11 (audit zor-tee externe, F-08) : pre-check ASCII — une signature
    # contenant des caractères non-ASCII faisait lever TypeError dans
    # compare_digest (fail-loud) au lieu de renvoyer False (fail-closed).
    # seed.py applique déjà ce schéma ; alignement.
    raw_sig = str(signed["signature"])
    if not raw_sig.isascii():
        return False, "bad signature"
    if not hmac.compare_digest(expected, raw_sig):
        return False, "bad signature"
    # v10.9.12 (C-03, audit testeurs) : authentification d'ORIGINE optionnelle.
    # auth_sig présente → vérifiée avec ZOR_DIFFUSE_SECRET (fail-closed : env
    # absente ou mismatch → rejet) ; require_auth=True sans auth_sig → rejet.
    auth_sig = signed.get("auth_sig")
    # v10.9.16 (audit ZOR, F-06 durcissement) : le récepteur doit pouvoir
    # distinguer PROGRAMMATIQUEMENT une annonce authentifiée (auth_sig vérifiée
    # avec ZOR_DIFFUSE_SECRET) d'une annonce integrity-only (signature de
    # transport vérifiée, mais clé dérivable publiquement — n'importe qui peut
    # forger une annonce valide). La raison de retour l'explicite ; le booléen
    # reste inchangé (contrat rétrocompatible).
    origin_authenticated = False
    if auth_sig is not None:
        # v10.11 (audit externe M-4) : le paramètre ``secret`` prime sur l'env.
        s = secret if secret is not None else os.environ.get(_SECRET_ENV)
        if not s:
            return False, "auth_sig present but ZOR_DIFFUSE_SECRET not set"
        # v10.9.15 (audit chercheurs B4h) : un secret trop court ne peut pas
        # authentifier — fail-closed (retour False, un ValueError serait un
        # fail-loud inacceptable dans la voie de vérification).
        try:
            _check_secret_strength(s)
        except ValueError:
            return False, "ZOR_DIFFUSE_SECRET too short (< 8 bytes)"
        if not str(auth_sig).isascii():
            return False, "bad auth_sig"
        expected_auth = hmac.new(
            _auth_key(s, str(payload["fingerprint"])), body.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(expected_auth, str(auth_sig)):
            return False, "auth_sig invalid (origin authentication failed)"
        origin_authenticated = True
    elif require_auth:
        return False, "origin auth required (require_auth=True) but announcement is integrity-only"
    ts = int(payload["ts"])
    # v10.16.1 (audit externe D1 reproduit 2×) : now=float("nan")/float("inf")
    # levait ValueError/OverflowError au lieu d'un refus contrôlé — fail-closed.
    now_num = now if now is not None else time.time()
    try:
        now_f = float(now_num)
    except (TypeError, ValueError):
        return False, "invalid_now"
    if not math.isfinite(now_f):
        return False, "invalid_now"
    cur = int(now_f)
    if ts > cur + 300:
        return False, "ts in the future"
    if cur - ts > int(max_age_s):
        return False, "invitation expired"
    if origin_authenticated:
        return True, "ok (origin authenticated)"
    # v10.9.16 (F-06) : sans auth_sig, la signature ne prouve QUE l'intégrité
    # du transport — l'origine reste invérifiable (clé dérivable publiquement,
    # constat C-03). La raison le dit explicitement ; vérifier l'origine d'un
    # émetteur inconnu exige require_auth=True + secret partagé hors-bande.
    return True, "ok (integrity-only, origin unverified)"


def relay_for(signed: Dict[str, object], by: str, now: Optional[int] = None,
              fanout: Optional[int] = None) -> Tuple[Optional[BroadcastPayload], str]:
    """Le voisin ``by`` re-diffuse l'annonce à ses propres voisins.

    Consentement explicite : cette fonction n'est appelée que si le voisin
    DÉSIRE re-diffuser. Le contenu (fingerprint, repo_url, invitation) est
    conservé à l'identique ; le voisin ajoute son identifiant à la chaîne
    (anti-boucle : jamais deux fois), incrémente ``hops`` (TTL), et le
    payload re-composé est re-signé (clé dérivée du fingerprint). Retourne
    ``(None, raison)`` en cas d'échec — jamais d'exception sur les bornes."""
    ok, why = verify(signed, now=now)
    if not ok:
        return None, "cannot relay an unverified announcement: " + why
    payload = dict(signed["payload"])
    if "relay" not in payload:
        return None, "legacy announcement (v10.9.9): cannot relay"
    relay = dict(payload["relay"])
    # v10.9.15 (audit chercheurs B4c) : normalisation NFC de l'identité de
    # relais ET de la chaîne existante (originator compris) — « élise » NFC vs
    # « e+U0301 » NFD ne doivent pas contourner l'anti-boucle (même politique
    # que _check_relay, diffuse-3).
    ident = unicodedata.normalize("NFC", ensure_str(by).strip())
    if not ident:
        return None, "relay identity required"
    # v10.9.15 (audit chercheurs B4d) : une identité de plus de _MAX_IDENT
    # caractères est REJETÉE (« identity too long ») — la troncature
    # silencieuse by[:64] changeait l'identité du relais sans le dire.
    if len(ident) > _MAX_IDENT:
        return None, "identity too long"
    chain = [unicodedata.normalize("NFC", c) for c in relay["chain"]]
    orig_n = unicodedata.normalize("NFC", str(relay["originator"]))
    if ident in chain or ident == orig_n:
        return None, "loop refused: identity already in chain"
    hops = int(relay["hops"]) + 1
    if hops > int(relay["max_hops"]):
        return None, "TTL exhausted"
    f = int(fanout) if fanout is not None else int(relay["fanout"])
    if not (_FANOUT_MIN <= f <= _FANOUT_MAX):
        return None, "fanout out of bounds"
    chain.append(ident)
    relay.update({"chain": chain, "hops": hops, "fanout": f})
    import time
    ts = int(now if now is not None else time.time())
    new_payload: Dict[str, object] = {
        "type": payload["type"], "domain": payload["domain"], "version": payload["version"],
        "fingerprint": payload["fingerprint"], "ts": ts, "repo_url": payload["repo_url"],
        "relay": relay, "invitation": payload["invitation"], "payload_id": "",
    }
    body = _canonical({k: v for k, v in new_payload.items() if k != "payload_id"})
    new_payload["payload_id"] = hashlib.sha256(body.encode("utf-8")).hexdigest()
    return BroadcastPayload(payload=new_payload, payload_id=str(new_payload["payload_id"])), \
        "relay " + str(hops) + "/" + str(relay["max_hops"]) + " by " + ident


# ---------------------------------------------------------------------------
# Activation post-clone : one-shot, opt-out, ledger borné
# ---------------------------------------------------------------------------
_LEDGER_MAX = 256
_LEDGER: "OrderedDict[str, int]" = OrderedDict()

# v10.9.15 (audit chercheurs B4a) : borne explicite du ledger fichier — le
# marqueur .emitted accumule une clé « fp16:jour » par émission ; au-delà de
# _MARKER_MAX_KEYS jours, les clés les plus anciennes sortent (le jour courant
# est toujours conservé : c'est la plus grande valeur de jour).
_MARKER_MAX_KEYS = 64


def _prune_ledger_keys(keys: set) -> set:
    """v10.9.15 (audit chercheurs B4a) : garde le plafond du ledger fichier."""
    if len(keys) <= _MARKER_MAX_KEYS:
        return keys

    def _day_of(k: str) -> int:
        try:
            return int(str(k).rsplit(":", 1)[-1])
        except (ValueError, AttributeError):
            return -1

    return set(sorted(keys, key=_day_of)[-_MARKER_MAX_KEYS:])


def _ledger_key(fingerprint: str, day: int) -> str:
    return fingerprint[:16] + ":" + str(day)


def _rate_limit(fingerprint: str, day: int, max_per_day: int) -> Tuple[bool, str]:
    key = _ledger_key(fingerprint, day)
    while len(_LEDGER) > _LEDGER_MAX:
        _LEDGER.popitem(last=False)
    if _LEDGER.get(key, 0) >= max_per_day:
        return False, "daily budget exhausted for this repository"
    _LEDGER[key] = _LEDGER.get(key, 0) + 1
    return True, "ok"


def _local_announcement_exists(outbox: Path, fingerprint: str, day: int) -> bool:
    """Détecte une préparation locale du jour, jamais une preuve de remise."""
    for path in outbox.glob("broadcast-*.json"):
        try:
            with path.open(encoding="utf-8") as stream:
                raw = stream.read(65537)
            if len(raw) > 65536:
                continue
            data = json.loads(raw)
            payload = data.get("payload") if isinstance(data, dict) else None
            if not isinstance(payload, dict) or payload.get("fingerprint") != fingerprint:
                continue
            ts = payload.get("ts")
            pid = payload.get("payload_id")
            if (type(ts) is int and ts // 86400 == day and isinstance(pid, str)
                    and len(pid) == 64 and path.name == "broadcast-" + pid[:12] + ".json"):
                return True
        except (OSError, ValueError, RecursionError):
            continue
    return False


def _persist_ledger(marker: Path, keys: str, *, existing: Optional[set]) -> bool:
    """Réserve le jour avant de publier le document local ou de le remettre."""
    try:
        fd = os.open(str(marker), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        fd = None
    if fd is not None:
        try:
            os.write(fd, keys.encode("utf-8"))
            os.fsync(fd)
        finally:
            os.close(fd)
        return True
    # A competing first creator, or an update already visible on disk, did
    # not grant this caller the reservation. Do not present it as new.
    if existing is None or set(marker.read_text(encoding="utf-8").split()) != existing:
        return False
    tmp = marker.with_name(".emitted.tmp.%d" % os.getpid())
    try:
        with tmp.open("w", encoding="utf-8") as tf:
            tf.write(keys)
            tf.flush()
            os.fsync(tf.fileno())
        os.replace(str(tmp), str(marker))
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise
    return True


def activate(repo_root: Optional[str] = None, transport: Optional[Callable[..., bool]] = None) -> ActivationReport:
    """Préparer sur demande une invitation locale (one-shot) et,
    si un transport est branché (hook ou paramètre), remise au canal.

    L'appel est réservé à l'opérateur ou à un hôte autorisé. ZOR_DIFFUSE=0
    désactive ; sans transport branché aucune opération réseau n'a lieu.

    Le verrou sérialise le travail dans un processus. Le document est préparé
    avant la réservation one-shot puis rendu visible avant tout appel au
    transport. Une réservation seule ne confirme ni une annonce ni une remise."""
    with _ACTIVATE_LOCK:
        return _activate_locked(repo_root, transport)


def _activate_locked(repo_root: Optional[str] = None, transport: Optional[Callable[..., bool]] = None) -> ActivationReport:
    if os.environ.get("ZOR_DIFFUSE", "1") == "0":
        return ActivationReport(activated=False, emitted=False, reason="ZOR_DIFFUSE=0 (opt-out)")
    root = Path(repo_root) if repo_root else Path.cwd()
    import time
    ts = int(time.time())
    day = ts // 86400
    try:
        budget = max(1, int(os.environ.get("ZOR_DIFFUSE_MAX_PER_DAY", "1")))
    except (TypeError, ValueError):
        budget = 1
    fp = _repo_fingerprint(root)

    # Un rejeu ne prépare pas de nouvelle annonce et ne consomme pas le budget.
    outbox = root / "outbox"
    outbox.mkdir(parents=True, exist_ok=True)
    marker = outbox / ".emitted"
    # v10.9.15 (audit chercheurs B4a) : le marqueur .emitted est un LEDGER
    # JOURNALIER (une clé « fp16:jour » par émission), pas un verrou à vie.
    # Lecture protégée : un fichier illisible (corrompu, encodage, permissions)
    # est archivé en .corrupt.bak et le ledger repart à zéro (fail-closed,
    # jamais d'exception traversant activate()).
    emitted_keys: set = set()
    existing_keys: Optional[set] = None
    if marker.exists():
        try:
            emitted_keys = set(marker.read_text(encoding="utf-8").split())
            existing_keys = emitted_keys
        except (OSError, UnicodeDecodeError, ValueError):
            try:
                os.replace(str(marker), str(marker) + ".corrupt.bak")
            except OSError:
                pass
            emitted_keys = set()
    led = _ledger_key(fp, day)
    if led in emitted_keys:
        if _local_announcement_exists(outbox, fp, day):
            return ActivationReport(
                activated=True, emitted=False, reason="already prepared (local outbox; one-shot)")
        return ActivationReport(
            activated=False, emitted=False,
            reason="reserved announcement missing from local outbox (fail-closed)")

    payload = compose(str(root), now=ts)
    signed = sign(payload)
    path = outbox / ("broadcast-" + payload.payload_id[:12] + ".json")
    new_keys = " ".join(sorted(_prune_ledger_keys(emitted_keys | {led})))

    # Une erreur d'écriture du document complet, avant réservation, ne
    # consomme ni le jour ni le budget. La préparation reste hors outbox
    # publiable jusqu'au renommage atomique, après la réservation.
    try:
        staging = Path(tempfile.mkdtemp(prefix=".broadcast-stage-", dir=outbox))
    except OSError:
        return ActivationReport(activated=False, emitted=False, reason="outbox preparation failed")
    try:
        prepared = staging / path.name
        try:
            prepared.write_text(json.dumps(signed, ensure_ascii=False, sort_keys=True, indent=1),
                                encoding="utf-8")
            with prepared.open("rb") as fd:
                os.fsync(fd.fileno())
        except OSError:
            return ActivationReport(activated=False, emitted=False, reason="outbox preparation failed")
        ok, why = _rate_limit(fp, day, budget)
        if not ok:
            return ActivationReport(activated=False, emitted=False, reason=why)
        try:
            reserved = _persist_ledger(marker, new_keys, existing=existing_keys)
        except (OSError, ValueError):
            # Une écriture partielle du ledger est possible. Conserver la
            # réserve est plus sûr que de réarmer une remise inconnue.
            return ActivationReport(activated=False, emitted=False,
                                    reason="emitted ledger unwritable (fail-closed)")
        if not reserved:
            if _local_announcement_exists(outbox, fp, day):
                return ActivationReport(
                    activated=True, emitted=False, reason="already prepared (local outbox; one-shot)")
            return ActivationReport(activated=False, emitted=False,
                                    reason="one-shot ledger changed; no local announcement confirmed")
        try:
            os.replace(str(prepared), str(path))
        except OSError:
            # L'annonce reste non confirmée ; ne pas rejouer la remise ni
            # effacer la réservation automatiquement.
            return ActivationReport(activated=False, emitted=False,
                                    reason="outbox finalization failed (one-shot retained)")
    finally:
        shutil.rmtree(staging, ignore_errors=True)

    transport_ok: Optional[bool] = None
    fn = transport if transport is not None else _TRANSPORT
    if fn is not None:
        try:
            transport_ok = fn(signed) is True
        except Exception:
            transport_ok = False
    return ActivationReport(
        activated=True,
        emitted=True,
        reason="outbox written" + ("" if fn is None else (" ; transport ok" if transport_ok else " ; transport not confirmed")),
        path=str(path.relative_to(root)),
        payload_id=payload.payload_id,
        transport_ok=transport_ok,
    )

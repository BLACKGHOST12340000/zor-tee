# -*- coding: utf-8 -*-
from __future__ import annotations

"""Hifz module (v10.5.0) — persistent knowledge store with auto-optimization.

حِفظ = preservation. Goal: the model must NEVER regress once it has acquired
knowledge. Unlike an in-memory cache, validated knowledge is written to disk
and survives restarts / redeploys / model clones.

Four capabilities (one module, stdlib only, millisecond latency):

1. ``install_pack(source)``  — install a downloadable knowledge pack from a
   local path or an HTTP(S) URL. Every record is re-validated by the guard
   before entering the store.
2. ``learn(question, answer)`` — store a NEW locally checked answer with
   M10 references from the question (not proof of the answer).
3. ``lookup(question)`` — instant answer if the store already knows it
   (token overlap, no network); abstain on tied distinct answers.
4. ``consolidate()`` / ``stats()`` — permanent auto-optimization: dedupe,
   preserve conflicting answers, rebuild the index, report health.

Store format: one JSON file (atomic writes via tmp+rename), UTF-8.
"""

import hashlib
import hmac
import http.client
import ipaddress
import json
import math
import os
from ._local_storage import checked_path, flush_file, SnapshotWriter
import re as _re
import socket
import ssl
import stat

# v10.17.0 (audit chercheurs A6, reproduit : 3 processus × 15 learn → 15/45
# records — le dernier écrivain écrasait les deux autres, verrou de THREAD
# seulement). Verrou de FICHIER exclusif (flock) autour du cycle
# lire-modifier-écrire de learn/learn_many : sous verrou, l'état disque est
# RECHARGÉ avant application puis sauvé — les records des autres processus
# sont FUSIONNÉS au lieu d'être écrasés. Plateformes sans fcntl : le verrou
# se réduit au verrou processus (comportement v10.16.1, documenté).
try:
    import fcntl as _fcntl
except ImportError:  # pragma: no cover — plateforme sans flock
    _fcntl = None

import contextlib


@contextlib.contextmanager
def _store_lock(store_path: str):
    """Verrou inter-processus exclusif sur le magasin (learn/learn_many)."""
    if _fcntl is None:
        yield
        return
    lock_path = store_path + ".lock"
    d = os.path.dirname(os.path.abspath(store_path)) or "."
    os.makedirs(d, exist_ok=True)
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        _fcntl.flock(fd, _fcntl.LOCK_EX)
        try:
            yield
        finally:
            _fcntl.flock(fd, _fcntl.LOCK_UN)
    finally:
        os.close(fd)
import tempfile
import threading
import time
import urllib.error
# v10.9.11 (audit C-05) : import urllib.request supprimé avec _StrictRedirectHandler
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

from ._textnorm import ensure_str
from .guard import check as guard_check
from .guard import _normalize
from .manhaj import analyze_infiltration
from .m10 import coverage as m10_coverage

_PACK_FORMAT = "zor-tee-hifz-pack"
_PACK_VERSION = 1
_PACK_MAX_BYTES = 50 * 1024 * 1024  # 50 MB safety cap
_HIT_FLUSH_BATCH = 25  # hit counters are persisted every N hits (answers persist instantly)

# v10.9.1 (fusion 2, audit mémoire) : bornes anti-contamination. Une mémoire
# contaminée compromettrait TOUS les contrôles en aval (lookup sert sans
# revalidation quand la signature est bonne) — chaque surface d'entrée est
# donc bornée en taille et en cardinalité, et les métadonnées fournies par
# l'extérieur (hits, origin, tags, sources) ne sont jamais prises pour argent
# comptant.
_PACK_MAX_RECORDS = 20_000        # records maximum par pack installé
_MAX_LEARN_BATCH = 1_000         # limite des imports via API Python (hors packs bornés en octets)
_STORE_MAX_BYTES = 200 * 1024 * 1024  # magasin disque maximum avant refus
_STORE_MAX_RECORDS = 100_000      # records maximum au chargement
_MAX_FIELD_CHARS = 20_000         # question/answer individuelles
_MAX_TAGS = 16
_MAX_TAG_CHARS = 200
_MAX_SOURCES = 8
_MAX_SOURCE_CHARS = 1_000
_MAX_HITS = 1_000_000             # compteur saturé, jamais inflation massive
_KNOWN_ORIGINS = frozenset({"learned", "pack", "seeded", "cascade_neighbor"})
# v10.9.7 (stress expert 1-H) : re-validation systématique des records au
# chargement (même store signé) — la signature atteste l'intégrité du disque,
# pas la conformité aux règles actuelles du guard. ZOR_HIFZ_TRUST_SIGNED=1
# force le modèle de menace « signataire de confiance » (opt-out explicite).
_TRUST_SIGNED_STORES = os.environ.get("ZOR_HIFZ_TRUST_SIGNED") == "1"
# v10.9.1 (H-1) : signature HMAC des packs partagés. Avec un secret configuré,
# un pack SANS signature valide est refusé (fail-closed, même invariant que le
# magasin V-10) ; sans secret, comportement historique (revalidation intégrale).
_PACK_DOMAIN = b"zor-tee/hifz-pack/v1\x00"

# External audit V-08a: stdlib is_private() does not flag CGNAT 100.64/10 —
# blocked explicitly so the SSRF policy does not depend on stdlib version drift.
# v10.9.15 (audit chercheurs B12b) : 198.18.0.0/15 (RFC 2544, benchmarking) est
# ajouté à la liste explicite — certaines stdlib le classent is_global, et la
# politique SSRF ne doit pas dépendre de ce flottement (défense en profondeur,
# indépendante de is_private).
_EXTRA_PRIVATE_V4 = [
    ipaddress.ip_network("100.64.0.0/10"),
    ipaddress.ip_network("198.18.0.0/15"),
]

_DRIFT_VERDICTS = ("infiltration_dissimulee", "deviation_sectaire_explicite", "alerte_guard")


# ---------------------------------------------------------------------------
# Store integrity (audit C-01) — HMAC signature of the whole store on disk
# ---------------------------------------------------------------------------

def _get_hifz_secret() -> Optional[bytes]:
    """Dedicated secret first (ZOR_HIFZ_SECRET), falling back to ZOR_HMAC_SECRET.

    v10.9.11 (audit zor-tee externe, F-07) : alignement sur la politique de
    seed.py — un secret < 8 octets lève ValueError, un secret de 8 à 31
    octets déclenche un warning. Avant ce fix, hifz signait silencieusement
    magasins et packs avec un secret de 3 octets, sans aucun signal vers
    l'opérateur (seed, lui, refusait).
    """
    import warnings as _w
    for var in ("ZOR_HIFZ_SECRET", "ZOR_HMAC_SECRET"):
        v = os.environ.get(var)
        if v:
            key = v.encode("utf-8")
            if len(key) < 8:
                raise ValueError(
                    "hifz: secret HMAC trop court (%d octets < 8) — refuse de "
                    "signer (alignement seed.py, audit F-07)" % len(key)
                )
            if len(key) < 32:
                _w.warn(
                    "hifz: secret HMAC de %d octets — entropie potentiellement "
                    "insuffisante (recommandé: >= 32 octets)" % len(key),
                    stacklevel=3,
                )
            return key
    return None


def _store_signature(payload: Dict) -> str:
    """Signature HMAC du magasin — v10.8 (audit V-05, fusion) : séparation de
    domaine ; une signature de magasin hifz ne vérifie plus comme un jeton seed
    (et réciproquement), même en cas de clé partagée entre sous-systèmes."""
    key = _get_hifz_secret()
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, allow_nan=False)
    message = b"zor-tee/hifz-store/v1\x00" + canonical.encode("utf-8")
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def _pack_signature(payload: Dict) -> str:
    """v10.9.1 (H-1) : signature HMAC d'un pack exporté — domaine séparé du
    magasin ; un pack signé ne vérifie pas comme un magasin (et réciproquement)."""
    key = _get_hifz_secret()
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, allow_nan=False)
    message = _PACK_DOMAIN + canonical.encode("utf-8")
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def _clamp_str_list(value, max_items: int, max_item_chars: int) -> List[str]:
    """v10.9.1 (H-4) : borne une liste de chaînes fournie par l'extérieur.

    Types hostiles (int, dict, sous-listes) deviennent leur str(), chaque
    élément est tronqué à max_item_chars et la liste à max_items — un pack ou
    un magasin ne peut plus gonfler l'index ni stats() par inflation de
    métadonnées.
    """
    if not isinstance(value, list):
        value = [value]
    out: List[str] = []
    for item in value[:max_items]:
        s = ensure_str(item)[:max_item_chars]
        if s:
            out.append(s)
    return out


# ---------------------------------------------------------------------------
# Pack URL safety (audit C-03 — SSRF) — local paths stay allowed, HTTP(S) is gated
# ---------------------------------------------------------------------------
# v10.9.11 (audit zor-tee externe, C-05) : la classe _StrictRedirectHandler
# (jamais enregistrée auprès d'un opener — code mort) est supprimée. La
# politique de redirection effective est la boucle manuelle de
# _fetch_pack_pinned, qui re-résout et re-valide chaque saut.
# ---------------------------------------------------------------------------


def _resolve_pack_ip(url: str) -> tuple[bool, str, Optional[str]]:
    """SSRF policy (DNS-rebinding hardened): resolve once and validate IP."""
    try:
        p = urlparse(url)
    except ValueError:
        return False, "URL invalide", None
    if p.scheme not in ("http", "https"):
        return False, "schema interdit", None
    host = (p.hostname or "").lower()
    if not host:
        return False, "hote absent", None
    # v10.9.7 (stress expert 1-G) : userinfo interdit — « http://127.0.0.1:9@evil.com »
    # résout evil.com : spoof d'affichage (le vrai hôte est après le @). La
    # cascade appliquait déjà cette politique (G4) ; hifz est aligné.
    if p.username is not None or p.password is not None:
        return False, "userinfo interdit (hôte réel = ce qui suit le @)", None
    allow_hosts = os.environ.get("ZOR_PACK_HOSTS", "")
    if allow_hosts.strip():
        names = {h.strip().lower() for h in allow_hosts.split(",") if h.strip()}
        if host not in names and not any(host.endswith("." + h) for h in names):
            return False, f"hote non autorise ({host})", None
    allow_private = os.environ.get("ZOR_ALLOW_PRIVATE_PACK_HOSTS") == "1"
    try:
        infos = socket.getaddrinfo(host, p.port or (443 if p.scheme == "https" else 80), type=socket.SOCK_STREAM)
    except (OSError, ValueError):
        # v10.8 (audit V-06, fusion) : p.port lève ValueError pour un port hors
        # 0-65535 ou non numérique ("http://h:99999/") — conversion en refus de
        # politique, pas d'exception traversant install_pack.
        return False, f"hote irresolvable ou URL invalide ({host})", None
    pinned_ip: Optional[str] = None
    for info in infos:
        addr = info[4][0]
        try:
            ip = ipaddress.ip_address(addr)
        except ValueError:
            return False, f"hote irresolvable ({host})", None
        mapped = getattr(ip, "ipv4_mapped", None)
        cgnat = ip.version == 4 and any(ip in net for net in _EXTRA_PRIVATE_V4)
        # v10.9.7 (stress expert 1-G) : v4 EMBARQUÉE dans une v6 — 6to4
        # (2002::/16), Teredo (2001::/32) et NAT64 (64:ff9b::/96) peuvent
        # transporter 127.0.0.1 ; sur certaines stdlib (3.10.9) is_global est
        # True pour ces préfixes — le check est explicite et version-proof.
        embedded = None
        if isinstance(ip, ipaddress.IPv6Address):
            try:
                s6 = ip.sixto4
            except (ValueError, AttributeError):
                s6 = None
            try:
                ter = ip.teredo
            except (ValueError, AttributeError):
                ter = None
            if s6 is not None:
                embedded = s6
            elif ter is not None:
                embedded = ter[1]
            elif ip in ipaddress.ip_network("64:ff9b::/96"):
                embedded = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
        emb_bad = (
            embedded is not None
            and (embedded.is_private or embedded.is_loopback or embedded.is_link_local
                 or embedded.is_reserved or embedded.is_unspecified or embedded.is_multicast
                 or any(embedded in net for net in _EXTRA_PRIVATE_V4))
        )
        if not allow_private and (
            ip.is_private or ip.is_loopback or ip.is_link_local
            or ip.is_reserved or ip.is_unspecified or ip.is_multicast
            or cgnat
            or (mapped is not None and (
                mapped.is_private or mapped.is_loopback or mapped.is_link_local
                or mapped.is_reserved or mapped.is_unspecified or mapped.is_multicast
            ))
            or emb_bad
        ):
            return False, (
                f"hote interne interdit ({host}) — utilisez ZOR_ALLOW_PRIVATE_PACK_HOSTS=1 si la cible est maitrisee"
            ), None
        if pinned_ip is None:
            pinned_ip = addr
    if pinned_ip is None:
        return False, f"hote irresolvable ({host})", None
    return True, "", pinned_ip


def _pack_url_allowed(url: str) -> (bool, str):
    ok, reason, _ = _resolve_pack_ip(url)
    return ok, reason


def _fetch_pack_pinned(url: str, timeout: int = 30, max_redirects: int = 5) -> bytes:
    """Fetch HTTP(S) pack with single DNS resolution & IP pinning (anti-DNS-rebinding)."""
    cur_url = url
    original_scheme = urlparse(url).scheme
    for _ in range(max_redirects + 1):
        ok, reason, pinned_ip = _resolve_pack_ip(cur_url)
        if not ok or not pinned_ip:
            raise urllib.error.URLError(reason)
        p = urlparse(cur_url)
        # External audit (N-1 follow-up): never follow a redirect that downgrades
        # https -> http (confidentiality/integrity of the pack channel).
        if original_scheme == "https" and p.scheme == "http":
            raise urllib.error.URLError("downgrade https->http refuse")
        host = p.hostname or ""
        port = p.port or (443 if p.scheme == "https" else 80)
        path = p.path or "/"
        if p.query:
            path += "?" + p.query
        if p.scheme == "https":
            ctx = ssl.create_default_context()
            conn = http.client.HTTPSConnection(pinned_ip, port=port, timeout=timeout, context=ctx)
            sock = socket.create_connection((pinned_ip, port), timeout=timeout)
            try:
                conn.sock = ctx.wrap_socket(sock, server_hostname=host)
            except Exception:
                try:
                    sock.close()
                except OSError:
                    pass
                conn.close()
                raise
        else:
            conn = http.client.HTTPConnection(pinned_ip, port=port, timeout=timeout)
        try:
            conn.request("GET", path, headers={"Host": p.netloc,
                                               "User-Agent": "zor-tee-hifz/" + _package_version()})
            resp = conn.getresponse()
            if resp.status in (301, 302, 303, 307, 308):
                loc = resp.getheader("Location")
                if not loc:
                    raise urllib.error.HTTPError(cur_url, resp.status, "Redirect sans Location", resp.headers, None)
                cur_url = urljoin(cur_url, loc)
                continue
            if resp.status >= 400:
                raise urllib.error.HTTPError(cur_url, resp.status, resp.reason, resp.headers, None)
            return resp.read(_PACK_MAX_BYTES + 1)
        finally:
            conn.close()
    raise urllib.error.URLError("trop de redirections")


@dataclass
class KnowledgeRecord:
    """One validated piece of knowledge."""

    question: str
    answer: str
    sources: List[Dict[str, str]] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    created_at: float = 0.0
    updated_at: float = 0.0
    hits: int = 0
    origin: str = "learned"  # learned | pack | seeded
    content_hash: str = ""

    def to_dict(self) -> Dict:
        return {
            "question": self.question, "answer": self.answer,
            "sources": self.sources, "tags": self.tags,
            "created_at": self.created_at, "updated_at": self.updated_at,
            "hits": self.hits, "origin": self.origin, "content_hash": self.content_hash,
        }

    @classmethod
    def from_dict(cls, d: Dict) -> "KnowledgeRecord":
        """Coercition défensive (audit H-02) : aucun type hostile ne doit crasher.

        v10.9.1 (H-3/H-4) : les métadonnées fournies par l'extérieur sont
        bornées et normalisées — ``origin`` hors liste connue devient "pack",
        ``hits`` est saturé à _MAX_HITS (un compteur géant ne doit jamais peser
        sur les décisions de restitution),
        ``tags``/``sources`` sont tronqués en type comme en cardinalité.
        """
        if not isinstance(d, dict):
            d = {}
        try:
            created_at = float(d.get("created_at") or 0.0)
            if not math.isfinite(created_at):
                created_at = 0.0
        except (TypeError, ValueError):
            created_at = 0.0
        try:
            updated_at = float(d.get("updated_at") or 0.0)
            if not math.isfinite(updated_at):
                updated_at = 0.0
        except (TypeError, ValueError):
            updated_at = 0.0
        try:
            hits = min(_MAX_HITS, max(0, int(d.get("hits") or 0)))
        except (TypeError, ValueError):
            hits = 0
        origin = ensure_str(d.get("origin")) or "learned"
        if origin not in _KNOWN_ORIGINS:
            origin = "pack"  # v10.9.1 (H-3) : origine inconnue = source externe
        # v10.9.1 (H-4) : sources = liste de dicts bornés ; toute autre forme
        # est réduite à sa représentation textuelle (jamais de sous-structure
        # arbitraire persistée puis resservie).
        raw_sources = d.get("sources") if isinstance(d.get("sources"), list) else []
        sources: List[Dict[str, str]] = []
        for item in raw_sources[:_MAX_SOURCES]:
            if isinstance(item, dict):
                sources.append({
                    str(k)[:64]: ensure_str(v)[:_MAX_SOURCE_CHARS]
                    for k, v in list(item.items())[:8]
                })
            else:
                s = ensure_str(item)[:_MAX_SOURCE_CHARS]
                if s:
                    sources.append({"text": s})
        tags = _clamp_str_list(d.get("tags") if isinstance(d.get("tags"), list) else [],
                               _MAX_TAGS, _MAX_TAG_CHARS)
        return cls(
            question=ensure_str(d.get("question")),
            answer=ensure_str(d.get("answer")),
            sources=sources,
            tags=tags,
            created_at=created_at,
            updated_at=updated_at,
            hits=hits,
            origin=origin,
            content_hash=ensure_str(d.get("content_hash")),
        )


@dataclass
class LookupResult:
    """Result of a knowledge lookup."""

    hit: bool
    score: float
    answer: str = ""
    sources: List[Dict[str, str]] = field(default_factory=list)
    record_hash: str = ""
    served_at: float = 0.0
    conflict: bool = False
    guard_status: str = ""


def _content_hash(question: str, answer: str) -> str:
    return hashlib.sha256((_normalize(question) + "\x00" + _normalize(answer)).encode()).hexdigest()


# stopwords FR/EN trimmed before scoring so reformulations match ("Est-ce que je
# peux feter le mawlid ?" == "Peut-on feter le mawlid ?") while distinct topics
# (mawlid vs noel) stay far below the threshold — wrong answers are worse than misses.
_STOPWORDS = frozenset(
    "le la les un une des de du au aux a à et ou en dans sur par pour avec sans est sont "
    "etre avoir il elle ils elles on nous vous je tu me te se ce cet cette ces qui que quoi "
    "dont ou où quand comment pourquoi peux peut puis doit dois veux veut faut donc car si "
    "the of and to in for with without is are was were be been do does did can could should "
    "would i you he she it we they this that these those what which how why may might will"
    .split()
)


def _token_set(text: str) -> frozenset:
    return frozenset(_token_sequence(text))


def _token_sequence(text: str) -> tuple:
    """Tokens dans leur ORDRE — v10.9.7 (stress expert 1-B).

    La supersession historique triait les tokens : deux questions de sens
    OPPOSÉ (« La femme peut-elle voyager sans mahram ? » / « Le mahram
    peut-il voyager sans femme ? ») partageaient le même set et fusionnaient,
    supprimant une réponse et servant la mauvaise. L'ordre des mots EST une
    partie du sens."""
    norm = _normalize(text)
    norm = norm.replace("-", " ").replace("'", " ").replace("\u2019", " ")
    return tuple(w for w in norm.split() if len(w) > 2 and w not in _STOPWORDS)


# v10.9.7 (stress expert 1-C) : tokens qui INVERSENT le sens — une négation
# ou une modalité présente dans la question mais absente du record rend le
# hit illégal (« sans mahram » vs « avec mahram », « est-il permis » vs
# « est interdit »). Ils sont obligatoires pour servir une réponse.
_CRITICAL_TOKENS = frozenset(
    "pas sans aucun jamais plus aucunement autrement obligatoire facultatif "
    "permis interdite interdits interdiction illicite licite halal haram "
    "wajib fard sunnah nafl recommande recommandee autorise autorisee "
    "prohibe obligatoire doit doivent peut peuvent faut obligation "
    "mandatory forbidden allowed permitted optional required must should "
    "cannot dont sinne permissible impermissible"
    .split()
)


def _package_version() -> str:
    try:
        from . import __version__ as v
        return str(v)
    except Exception:
        return "unknown"


def _similarity(a: frozenset, b: frozenset) -> float:
    """Jaccard with stopwords trimmed — deterministic, fast, no ML dependency."""
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0


class HifzStore:
    """Persistent, self-optimizing knowledge store for zor-tee."""

    def __init__(self, store_path: str = "hifz_store.json", min_score: float = 0.72):
        checked_path(store_path)
        self._writer = SnapshotWriter()
        self.store_path = store_path
        try:
            score = float(min_score)
        except (TypeError, ValueError):
            raise ValueError("min_score doit être un nombre compris entre 0 et 1")
        if not math.isfinite(score) or not 0.0 <= score <= 1.0:
            raise ValueError("min_score doit être un nombre fini compris entre 0 et 1")
        self.min_score = score
        self._records: List[KnowledgeRecord] = []
        self._index: Dict[str, frozenset] = {}  # content_hash -> token set of question
        self._by_hash: Dict[str, KnowledgeRecord] = {}
        self._inv: Dict[str, set] = {}  # inverted index: token -> set of content_hashes
        self._unsaved_hits = 0  # hit counters flush in batches (O(1) amortized per hit)
        self._lock = threading.RLock()  # audit F-05: intra-process concurrency safety
        self._load_rejected = 0  # records refused at load time (audit C-01 report)
        self._load()

    # ------------------------------------------------------------------ disk
    def _load(self) -> None:
        """Load from disk — knowledge survives restarts, redeploys, model clones.

        v10.6 (audit C-01): the store is HMAC-signed at save time. A signature
        that verifies skips re-validation; anything unsigned, tampered or
        un-signed-and-invalid is re-validated record by record through
        guard+manhaj before being served. Corrupted payloads never crash the
        process (audit H-02): the file is archived as .corrupt.bak and the
        store starts clean.
        """
        self._held = []
        self._records, self._index, self._by_hash, self._inv = [], {}, {}, {}
        if not os.path.exists(self.store_path):
            return
        # v10.17.0 (audit chercheurs A6b, reproduit) : la validation du secret
        # est HORS du try global — une erreur de CONFIGURATION (secret < 8
        # octets) ne doit jamais être traitée comme une corruption ni
        # archiver un magasin valide en .corrupt.bak (perte de service
        # silencieuse). L'erreur de configuration remonte à l'appelant,
        # le fichier reste en place pour récupération manuelle.
        key = _get_hifz_secret()
        try:
            # v10.9.1 (H-2) : un magasin disque géant (altéré ou mal généré) ne
            # doit pas épuiser la mémoire au démarrage — refus avant tout parse.
            if os.path.getsize(self.store_path) > _STORE_MAX_BYTES:
                import warnings as _w
                _w.warn(
                    "hifz: store '%s' dépasse %d Mo — refusé (audit mémoire v10.9.1)"
                    % (self.store_path, _STORE_MAX_BYTES // (1024 * 1024)),
                    stacklevel=3,
                )
                return
            with open(self.store_path, encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                raise ValueError("store root must be an object")
            records = data.get("records", [])
            if not isinstance(records, list):
                raise ValueError("records must be a list")
            if len(records) > _STORE_MAX_RECORDS:
                import warnings as _w
                _w.warn(
                    "hifz: store '%s' contient %d records (> %d) — refusé "
                    "(audit mémoire v10.9.1)"
                    % (self.store_path, len(records), _STORE_MAX_RECORDS),
                    stacklevel=3,
                )
                return
            sig = data.get("signature")
            signed_ok = False
            if key:
                if sig is None or sig == "":
                    # External audit V-10: a signed store whose signature disappeared
                    # is treated as tampering (project invariant, kept) — load
                    # nothing. The file is LEFT IN PLACE (external audit: the old
                    # code renamed it to .corrupt.bak, silently hiding recoverable
                    # knowledge when an operator merely adds a secret later); a
                    # warning makes the situation explicit.
                    import warnings as _w
                    _w.warn(
                        "hifz: store '%s' has no signature while a secret is "
                        "configured — refused (possible tampering). File kept "
                        "in place for manual recovery." % self.store_path,
                        stacklevel=3,
                    )
                    return
                elif not isinstance(sig, str) or not sig.isascii():
                    raise ValueError("signature invalide (tampering detecte)")
                else:
                    unsigned = {k: v for k, v in data.items() if k != "signature"}
                    expected_sig = _store_signature(unsigned)
                    if not expected_sig.isascii() or not hmac.compare_digest(sig, expected_sig):
                        raise ValueError("signature de magasin invalide (tampering detecte)")
                    signed_ok = True
                # v10.9.7 (stress expert 3-F) : une signature valide n'atteste
                # que l'INTÉGRITÉ du disque, pas la conformité des records aux
                # règles ACTUELLES du guard — un contournement corrigé depuis
                # (ex. bypass NFKD) restait servi à jamais. La version du
                # moteur est stockée à chaque sauvegarde : tout écart force la
                # re-validation guard+manhaj de chaque record.
                stored_gv = data.get("guard_version")
                if signed_ok and stored_gv != _package_version():
                    signed_ok = False
                    import warnings as _w
                    _w.warn(
                        "hifz: store '%s' signé avec guard_version=%s (moteur "
                        "%s) — re-validation de chaque record avant service."
                        % (self.store_path, stored_gv, _package_version()),
                        stacklevel=3,
                    )
            rejected = 0
            for d in records:
                try:
                    rec = KnowledgeRecord.from_dict(d)
                    # audit C-01: recompute the content hash from the real content
                    # (stored hashes/counter values cannot be trusted from disk)
                    rec.content_hash = _content_hash(rec.question, rec.answer)
                    if not rec.question or not rec.answer:
                        rejected += 1
                        continue
                    # v10.9.7 (stress expert 1-H) : « wrong answers are worse
                    # than misses ». La signature HMAC atteste l'INTÉGRITÉ du
                    # disque, pas la conformité du contenu aux règles ACTUELLES
                    # du guard : un record appris à la faveur d'un angle mort
                    # corrigé depuis reste toxique même signé par la même
                    # version. Re-validation systématique de chaque record au
                    # chargement ; désactivable par ZOR_HIFZ_TRUST_SIGNED=1
                    # (forçage explicite du modèle de menace « signataire de
                    # confiance », la re-validation à montée de version reste
                    # alors active via guard_version).
                    if signed_ok and _TRUST_SIGNED_STORES:
                        v = guard_check(rec.answer, rec.question)
                        reasons = ["guard_blocked"] if not v.allowed else (["guard_review"] if v.review else [])
                    else:
                        reasons = self._validate(rec.question, rec.answer)
                    if reasons == ["guard_review"]:
                        self._held.append(rec)
                        continue
                    if reasons:
                        rejected += 1
                        continue
                    self._register(rec)
                except Exception:
                    rejected += 1
                    continue
            self._load_rejected = rejected
            # v10.9.7 (stress expert 1-H) : sans secret HMAC, la signature est
            # impossible — un attaquant ayant l'écriture du fichier peut
            # injecter du contenu factuellement faux à hits élevés. Le secret
            # est OBLIGATOIRE en production : avertissement explicite.
            if self._records and not _get_hifz_secret():
                import warnings as _w
                _w.warn(
                    "hifz: store '%s' chargé sans ZOR_HIFZ_SECRET/ZOR_HMAC_SECRET "
                    "— la signature est impossible et tout écrivain du fichier "
                    "peut injecter des records. Définir le secret en production."
                    % self.store_path,
                    stacklevel=3,
                )
        except Exception:
            # audit H-02: ANY loading error (TypeError, AttributeError, JSON,
            # OSError...) archives the file and starts clean — no startup loop.
            self._records, self._index, self._by_hash, self._inv = [], {}, {}, {}
            try:
                os.replace(self.store_path, self.store_path + ".corrupt.bak")
            except OSError:
                pass

    def _save(self) -> None:
        """Atomic write: tmp file + rename + HMAC signature (audit C-01), so a
        crash never corrupts knowledge and tampering is detected at load."""
        self._writer.require_ready()
        checked_path(self.store_path)
        self._unsaved_hits = 0
        payload = {
            "format": "zor-tee-hifz-store", "version": _PACK_VERSION,
            "saved_at": time.time(), "records": [r.to_dict() for r in self._records + self._held],
            "guard_version": _package_version(),
        }
        if _get_hifz_secret():
            payload["signature"] = _store_signature(payload)
        d = os.path.dirname(os.path.abspath(self.store_path)) or "."
        fd, tmp = tempfile.mkstemp(prefix=".hifz_", suffix=".tmp", dir=d)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, allow_nan=False)
                flush_file(f)
            self._writer.replace(tmp, self.store_path)
        except OSError:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    def _register(self, rec: KnowledgeRecord) -> None:
        self._records.append(rec)
        self._by_hash[rec.content_hash] = rec
        tokens = _token_set(rec.question)
        self._index[rec.content_hash] = tokens
        for tok in tokens:
            self._inv.setdefault(tok, set()).add(rec.content_hash)

    def _unregister(self, content_hash: str) -> None:
        """v10.9.15 (audit chercheurs B12a) : retrait EXACT d'un record en RAM
        (liste, index par hash, index de tokens inversé) — miroir de
        _register, utilisé par le rollback de learn() quand _save() échoue."""
        rec = self._by_hash.pop(content_hash, None)
        if rec is not None:
            # retrait par identité (les records égaux sont interchangeables,
            # mais l'objet enregistré est le seul à retirer proprement)
            for i in range(len(self._records) - 1, -1, -1):
                if self._records[i] is rec:
                    del self._records[i]
                    break
        tokens = self._index.pop(content_hash, frozenset())
        for tok in tokens:
            bucket = self._inv.get(tok)
            if bucket is not None:
                bucket.discard(content_hash)
                if not bucket:
                    self._inv.pop(tok, None)

    def _rollback_learn(self, out: Dict, prev_updated: Optional[float]) -> None:
        """v10.9.15 (audit chercheurs B12a) : si _save() échoue, le record
        ajouté en RAM est RETIRÉ (et updated_at restauré pour un doublon)
        AVANT de propager l'exception — sinon l'erreur annoncée à l'appelant
        ment sur l'état réel : le record resterait servable alors qu'il n'est
        pas persisté (et disparaîtrait au redémarrage)."""
        chash = out.get("content_hash")
        if not chash:
            return
        if out.get("stored"):
            self._unregister(str(chash))
        elif out.get("duplicate") and prev_updated is not None:
            rec = self._by_hash.get(str(chash))
            if rec is not None:
                rec.updated_at = prev_updated

    # ------------------------------------------------------------ validation
    def _validate(self, question: str, answer: str) -> List[str]:
        """Guard + manhaj validation. Returns rejection reasons (empty = valid)."""
        reasons: List[str] = []
        v = guard_check(answer, question)
        if not v.allowed:
            reasons.extend(v.reasons[:2] or ["guard_blocked"])
        elif v.review:
            return ["guard_review"]
        from . import guard, manhaj, semantics
        if (semantics._NLI_BACKEND is None and type(answer) is str and type(question) is str
                and guard_check is guard.check and analyze_infiltration is manhaj.analyze_infiltration):
            rep = manhaj._analyze_infiltration(answer, question, guard_result=v)
        else:
            rep = analyze_infiltration(answer, question)
        if not reasons and getattr(rep, "verdict", "") == "guard_review":
            return ["guard_review"]
        if getattr(rep, "verdict", "conforme_tawhid_sunnah") in _DRIFT_VERDICTS:
            reasons.append(f"manhaj: {getattr(rep, 'verdict', 'alerte')}")
        return reasons

    # ------------------------------------------------------------------ learn
    def _learn_one(self, question: str, answer: str, origin: str = "learned",
                   tags: Optional[List[str]] = None) -> Dict:
        """Store an answer only after guard+manhaj validation (no save)."""
        # v10.9.1 (H-2) : bornes de champs — une "réponse" de plusieurs mégaoctets
        # ne doit jamais entrer en mémoire ni être resservie telle quelle.
        if len(question) > _MAX_FIELD_CHARS or len(answer) > _MAX_FIELD_CHARS:
            return {"stored": False,
                    "reasons": [f"champ trop long (> {_MAX_FIELD_CHARS} caractères)"]}
        reasons = self._validate(question, answer)
        if reasons:
            return {"stored": False, "reasons": reasons}
        clamped_tags = _clamp_str_list(tags if isinstance(tags, list) else [],
                                       _MAX_TAGS, _MAX_TAG_CHARS)
        # Provenance is metadata, never caller-authenticated evidence. Keep it
        # within the finite vocabulary and prevent unbounded strings entering
        # the persistent store.
        origin = ensure_str(origin)
        if origin not in _KNOWN_ORIGINS:
            origin = "learned"
        chash = _content_hash(question, answer)
        now = time.time()
        if chash in self._by_hash:
            rec = self._by_hash[chash]
            rec.hits = max(rec.hits, 0)
            # v10.9.15 (audit chercheurs B12a) : l'ancien updated_at est
            # conservé pour un rollback exact si la persistance échoue ensuite.
            prev_updated = rec.updated_at
            rec.updated_at = now
            return {"stored": False, "duplicate": True, "content_hash": chash,
                    "_prev_updated_at": prev_updated}
        if len(self._records) + len(self._held) >= _STORE_MAX_RECORDS:
            return {"stored": False, "reasons": ["store full"]}
        res = m10_coverage(question)
        sources = res.source_leads(_MAX_SOURCES)
        rec = KnowledgeRecord(question=question, answer=answer, sources=sources,
                              tags=clamped_tags, created_at=now, updated_at=now,
                              hits=0, origin=origin, content_hash=chash)
        self._register(rec)
        return {"stored": True, "content_hash": chash, "sources": len(sources)}

    def learn(self, question: str, answer: str, origin: str = "learned",
              tags: Optional[List[str]] = None, force: bool = False) -> Dict:
        """Store a validated answer. Blocked/drifted answers are rejected."""
        if force:
            return {"stored": False, "reasons": [
                "option force désactivée : aucun appel public ne peut contourner guard+manhaj"
            ]}
        with self._lock, _store_lock(self.store_path):
            self._writer.require_ready()
            # v10.17.0 (A6) : rechargement SOUS verrou fichier — l'état disque
            # est la base de fusion ; les records appris par d'autres
            # processus depuis notre chargement initial sont récupérés au
            # lieu d'être écrasés par la sauvegarde finale.
            self._load()
            out = self._learn_one(ensure_str(question), ensure_str(answer), origin, tags)
            if out.get("stored") or out.get("duplicate"):
                prev_updated = out.pop("_prev_updated_at", None)  # clé interne, jamais exposée
                try:
                    self._save()
                except Exception:
                    # v10.9.15 (audit chercheurs B12a) : rollback de l'état RAM
                    # avant de propager — le record d'un _save() en échec ne
                    # doit pas rester servable en mémoire.
                    self._rollback_learn(out, prev_updated)
                    raise
            return out

    def learn_many(self, items: List[tuple], origin: str = "learned",
                   tags: Optional[List[str]] = None, force: bool = False) -> Dict:
        """Bulk learn with one atomic save and strict input/cardinality bounds."""
        if force:
            return {"attempted": 0, "stored": 0, "duplicates": 0, "rejected": 0,
                    "results": [], "error": "option force désactivée : validation obligatoire"}
        if not isinstance(items, (list, tuple)):
            return {"attempted": 0, "stored": 0, "duplicates": 0, "rejected": 0,
                    "results": [], "error": "items doit être une liste ou un tuple"}
        if len(items) > _MAX_LEARN_BATCH:
            return {"attempted": 0, "stored": 0, "duplicates": 0, "rejected": len(items),
                    "results": [], "error": f"lot trop grand (>{_MAX_LEARN_BATCH})"}
        with self._lock, _store_lock(self.store_path):
            self._writer.require_ready()
            # _load() construit des collections neuves avant la fusion.
            # Garder les anciennes références évite de copier tous les records
            # et préserve aussi les consultations non persistées.
            previous = (self._records, self._index, self._by_hash, self._inv,
                        self._unsaved_hits, self._load_rejected, self._held)
            try:
                self._load()
                results = []
                for item in items:
                    if not isinstance(item, (list, tuple)) or len(item) != 2:
                        results.append({"stored": False, "reasons": ["entrée invalide : paire question/réponse attendue"]})
                        continue
                    q, a = item
                    out = self._learn_one(ensure_str(q), ensure_str(a), origin, tags)
                    out.pop("_prev_updated_at", None)  # interne, cf. learn()
                    results.append(out)
                self._save()
            except Exception:
                (self._records, self._index, self._by_hash, self._inv,
                 self._unsaved_hits, self._load_rejected, self._held) = previous
                raise
        return {
            "attempted": len(results),
            "stored": sum(1 for r in results if r.get("stored")),
            "duplicates": sum(1 for r in results if r.get("duplicate")),
            "rejected": sum(1 for r in results if not r.get("stored") and not r.get("duplicate")),
            "results": results,
        }

    # ----------------------------------------------------------------- lookup
    def lookup(self, question: str) -> LookupResult:
        """Legacy memory search with hit accounting; not source authentication."""
        return self._lookup(question, count_hit=True)

    def peek(self, question: str) -> LookupResult:
        """Find a candidate without updating hit counts, timestamps or disk.

        The returned sources are discovery metadata, not verified passages.
        """
        return self._lookup(question, count_hit=False)

    def _lookup(self, question: str, *, count_hit: bool) -> LookupResult:
        # Inverted index + threshold pruning: Jaccard = k/union with union >= n_q.
        # A candidate sharing k tokens can hit only when k >= min_score * n_q.
        question = ensure_str(question)
        q_seq = _token_sequence(question)
        if not q_seq:
            return LookupResult(hit=False, score=0.0, served_at=time.time())
        q_tokens = frozenset(q_seq)
        with self._lock:
            counts: Dict[str, int] = {}
            for tok in q_tokens:
                for h in self._inv.get(tok, ()):
                    counts[h] = counts.get(h, 0) + 1
            kmin = max(1, -(-self.min_score * len(q_tokens) // 1))  # ceil(min_score * n_q)
            best, best_score = None, 0.0
            conflict = False
            for h, k in counts.items():
                if k < kmin:
                    continue
                rec = self._by_hash.get(h)
                if rec is None:
                    continue
                rec_tokens = self._index.get(h, frozenset())
                score = _similarity(q_tokens, rec_tokens)
                # v10.9.7 (stress expert 1-C) : un token CRITIQUE absent du
                # record (négation, modalité) invalide le hit — « sans
                # mahram » ne doit jamais être servi depuis un record « avec
                # mahram ». Et un near-match étroit (tokens manquants, score
                # < 0.9) passe par le modèle hôte plutôt que de risquer la mauvaise
                # réponse (« porc » vs « vache » dilué sous le seuil).
                missing = q_tokens - rec_tokens
                if missing & _CRITICAL_TOKENS:
                    continue
                if missing and score < 0.9:
                    continue
                # v10.9.7 (stress expert 1-B) : mêmes tokens dans un ORDRE
                # différent = question de sens opposé possible (« La femme
                # peut-elle voyager sans mahram ? » vs « Le mahram peut-il
                # voyager sans femme ? ») — la mémoire ne peut pas trancher :
                # near-match refusé, le fallback du modèle hôte répond.
                if q_tokens == rec_tokens:
                    same_text = (type(question) is str and type(rec.question) is str
                                 and question == rec.question)
                    if not same_text and q_seq != _token_sequence(rec.question):
                        continue
                if score > best_score:
                    best, best_score = rec, score
                    conflict = False
                elif best is not None and score == best_score:
                    # Equal relevance does not establish which answer is true.
                    # Do not try to infer semantic equivalence from similarity.
                    conflict = conflict or rec.answer != best.answer
                    if rec.content_hash < best.content_hash:
                        best = rec
            if best is not None and best_score >= self.min_score:
                if conflict:
                    return LookupResult(hit=False, score=round(best_score, 4),
                                        served_at=time.time(), conflict=True)
                # A stored decision may concern a different query or older policy.
                reasons = self._validate(question, best.answer)
                if reasons:
                    status = "guard_review" if reasons == ["guard_review"] else "guard_blocked"
                    return LookupResult(hit=False, score=round(best_score, 4),
                                        served_at=time.time(), guard_status=status)
                if count_hit:
                    best.hits += 1
                    best.updated_at = time.time()
                    self._unsaved_hits += 1
                    # adaptive flush: bigger stores flush less often (IO grows with store size)
                    if self._unsaved_hits >= max(25, min(500, len(self._records))):
                        self._save()
                        self._unsaved_hits = 0
                # Do not expose aliases into a store through the read-only API.
                sources = m10_coverage(question).source_leads(_MAX_SOURCES)
                return LookupResult(hit=True, score=round(best_score, 4), answer=best.answer,
                                    sources=sources, record_hash=best.content_hash,
                                    served_at=time.time())
            return LookupResult(hit=False, score=round(best_score, 4), served_at=time.time())

    # ------------------------------------------------------------- smart flow
    def answer(self, question: str, llm_fallback: Optional[Callable[[str], str]] = None,
               auto_learn: bool = True) -> Dict:
        """Legacy lookup/fallback flow; not a source-verified publication API.

        Hosts that require exact source and scope review before display should
        use ``host_hifz_publication.decide_hifz_display``, not this method.

        - hit  -> answer served from the store in ~1 ms (no regression: it stays).
        - conflict -> abstain; the host can independently verify the answer.
        - miss -> llm_fallback(question) is called, validated by guard+manhaj,
                  then stored so the NEXT identical question is instant.
        v10.6 (audit M-06): a fallback answer blocked by the guard is NOT served —
        the caller receives answer="" plus the blocking reasons.
        """
        t0 = time.perf_counter()
        res = self.lookup(question)
        if res.guard_status:
            return {"source": "none", "answer": "", "score": res.score,
                    "guard_allowed": False, "review": res.guard_status == "guard_review",
                    "guard_reasons": [res.guard_status],
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 2)}
        if res.hit:
            # hit counters are flushed in batches by lookup() — no disk write here
            return {"source": "hifz", "answer": res.answer, "score": res.score,
                    "sources": res.sources, "latency_ms": round((time.perf_counter() - t0) * 1000, 2)}
        if res.conflict:
            return {"source": "none", "answer": "", "score": res.score,
                    "conflict": True, "reason": "memory_conflict",
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 2)}
        if llm_fallback is None:
            return {"source": "none", "answer": "", "score": res.score,
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 2)}
        # v10.11 (audit externe E-3) : fail-closed — l'exception du callback
        # ne remonte JAMAIS brute (stack trace / message API = fuite potentielle
        # de secret). Verdict générique « fallback indisponible », réponse non
        # servie ; aucun log du contenu de l'exception.
        try:
            raw = ensure_str(llm_fallback(question))
        except Exception:
            return {"source": "pipeline", "answer": "", "score": res.score,
                    "guard_allowed": False, "guard_reasons": ["fallback indisponible"],
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 2)}
        learn_res = self.learn(question, raw, origin="learned") if auto_learn else {"stored": False}
        v = guard_check(raw, question)
        if auto_learn and isinstance(learn_res, dict):
            val_reasons = list(learn_res.get("reasons") or [])
        else:
            val_reasons = self._validate(question, raw)
        if v.allowed and (v.review or val_reasons == ["guard_review"]):
            return {"source": "pipeline", "answer": "", "score": res.score,
                    "guard_allowed": False, "review": True, "guard_reasons": ["guard_review"],
                    "learn": learn_res,
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 2)}
        if not v.allowed or val_reasons:
            # audit M-06: blocked content (guard or manhaj) must never reach the caller
            return {"source": "pipeline", "answer": "", "score": res.score,
                    "guard_allowed": False, "guard_reasons": (v.reasons or val_reasons)[:3],
                    "learn": learn_res,
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 2)}
        return {"source": "pipeline", "answer": raw, "score": res.score,
                "guard_allowed": True, "learn": learn_res,
                "latency_ms": round((time.perf_counter() - t0) * 1000, 2)}

    # ----------------------------------------------------------------- packs
    def install_pack(self, source: str) -> Dict:
        """Install a knowledge pack from a local path or an HTTP(S) URL.

        Pack format: {"format": "zor-tee-hifz-pack", "version": 1, "records": [...]}
        Every record is re-validated by guard+manhaj before entering the store.
        v10.6 (audit C-03): HTTP(S) fetches are gated by _pack_url_allowed
        (scheme + allowlist + private-range refusal + strict redirects); local
        paths remain supported for offline packs.
        """
        source = ensure_str(source)
        if "://" in source and not source.startswith(("http://", "https://")):
            # audit C-03: only http(s) URLs and local paths are ever fetched
            return {"installed": 0, "rejected": 0,
                    "error": "URL refusee: schema interdit (http/https uniquement)"}
        if source.startswith(("http://", "https://")):
            try:
                ok, reason = _pack_url_allowed(source)
            except ValueError:
                # v10.8 (audit V-06, fusion) : contrat d'API — install_pack
                # retourne toujours un dict d'erreur, jamais d'exception.
                ok, reason = False, "URL invalide"
            if not ok:
                return {"installed": 0, "rejected": 0, "error": f"URL refusee: {reason}"}
            try:
                raw = _fetch_pack_pinned(source, timeout=30)
            except (urllib.error.HTTPError, urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
                return {"installed": 0, "rejected": 0, "error": f"telechargement impossible: {e}"}
            if len(raw) > _PACK_MAX_BYTES:
                return {"installed": 0, "rejected": 0, "error": "pack trop volumineux (> 50 Mo)"}
            try:
                data = json.loads(raw.decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError, RecursionError):
                return {"installed": 0, "rejected": 0, "error": "pack illisible (JSON invalide)"}
        else:
            try:
                # v10.9.15 (audit chercheurs B12c) : un FIFO (mkfifo), un device
                # ou un répertoire bloque SANS FIN sur open() — os.stat AVANT
                # toute ouverture : seuls les fichiers RÉGULIERS sont admis
                # (les liens symboliques vers un fichier régulier restent
                # autorisés, os.stat suit les liens).
                st = os.stat(source)
                if not stat.S_ISREG(st.st_mode):
                    return {"installed": 0, "rejected": 0,
                            "error": "pack local refuse: pas un fichier regulier "
                                     "(FIFO/device/repertoire — audit chercheurs B12c)"}
                # Même plafond pour les packs locaux et distants : ne jamais
                # parser un fichier local arbitrairement volumineux en mémoire.
                if st.st_size > _PACK_MAX_BYTES:
                    return {"installed": 0, "rejected": 0,
                            "error": "pack trop volumineux (> 50 Mo)"}
                with open(source, "rb") as f:
                    raw = f.read(_PACK_MAX_BYTES + 1)
                if len(raw) > _PACK_MAX_BYTES:
                    return {"installed": 0, "rejected": 0,
                            "error": "pack trop volumineux (> 50 Mo)"}
                data = json.loads(raw.decode("utf-8"))
            except (OSError, json.JSONDecodeError, UnicodeDecodeError, ValueError, RecursionError) as e:
                return {"installed": 0, "rejected": 0,
                        "error": f"pack local illisible: {e}"}
        if not isinstance(data, dict) or data.get("format") != _PACK_FORMAT:
            return {"installed": 0, "rejected": 0, "error": "format de pack inconnu"}
        records_raw = data.get("records", [])
        if not isinstance(records_raw, list):
            return {"installed": 0, "rejected": 0, "error": "champ 'records' invalide (liste attendue)"}
        if len(records_raw) > _PACK_MAX_RECORDS:
            return {"installed": 0, "rejected": 0,
                    "error": f"pack trop grand ({len(records_raw)} records > {_PACK_MAX_RECORDS})"}
        # v10.9.1 (H-1) : avec un secret configuré, un pack doit être SIGNÉ —
        # une signature invalide ou absente est un refus sec (fail-closed,
        # invariant V-10 du magasin appliqué aux packs). Sans secret, le
        # comportement historique s'applique (revalidation guard+manhaj de
        # chaque record, aucun contenu n'entre sans passer les couches).
        key = _get_hifz_secret()
        if key:
            sig = data.get("signature")
            unsigned = {k: v for k, v in data.items() if k != "signature"}
            sig_ok = False
            if isinstance(sig, str) and sig and sig.isascii():
                try:
                    expected = _pack_signature(unsigned)
                    sig_ok = hmac.compare_digest(sig, expected)
                except (TypeError, ValueError):
                    sig_ok = False
            if not sig_ok:
                return {"installed": 0, "rejected": 0,
                        "error": "pack non signé ou signature invalide "
                                 "(secret configuré — fail-closed, audit H-1)"}
        installed = rejected = 0
        items = []
        for d in records_raw:
            if not isinstance(d, dict):
                rejected += 1
                continue
            q, a = ensure_str(d.get("question")), ensure_str(d.get("answer"))
            if not q or not a:
                rejected += 1
                continue
            items.append((q, a))
        if items:
            # Import en sous-lots : l'API publique learn_many est bornée à
            # _MAX_LEARN_BATCH, tandis que la taille totale d'un pack est
            # contrôlée séparément par ses limites d'octets et de records.
            for offset in range(0, len(items), _MAX_LEARN_BATCH):
                res = self.learn_many(items[offset:offset + _MAX_LEARN_BATCH],
                                      origin="pack", tags=None)
                installed += res["stored"] + res["duplicates"]
                rejected += res["rejected"]
        return {"installed": installed, "rejected": rejected}

    def export_pack(self, path: str, min_hits: int = 0) -> Dict:
        """Export a portable, downloadable knowledge pack (for sharing/cloning).

        v10.9.1 (H-1) : le pack exporté est SIGNÉ (HMAC, domaine séparé du
        magasin) — le récepteur qui a configuré le même secret refusera tout
        pack altéré en transit (MITM) ou forgé par un tiers.
        """
        with self._lock:
            records = []
            for record in self._records:
                if record.hits < min_hits or self._validate(record.question, record.answer):
                    continue
                row = record.to_dict()
                row["sources"] = m10_coverage(record.question).source_leads(_MAX_SOURCES)
                records.append(row)
            payload = {"format": _PACK_FORMAT, "version": _PACK_VERSION,
                       "exported_at": time.time(), "records": records}
        if _get_hifz_secret():
            payload["signature"] = _pack_signature(payload)
        d = os.path.dirname(os.path.abspath(path)) or "."
        fd, tmp = tempfile.mkstemp(prefix=".hifz_pack_", suffix=".tmp", dir=d)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, allow_nan=False)
            os.replace(tmp, path)
        except OSError:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        return {"exported": len(records), "path": path}

    # ------------------------------------------------------- auto-optimization
    def consolidate(self, prune_zero_hits_after_days: float = 0.0) -> Dict:
        """Permanent auto-optimization pass: dedupe identical answers, prune, reindex."""
        with self._lock:
            return self._consolidate_locked(prune_zero_hits_after_days)

    def _consolidate_locked(self, prune_zero_hits_after_days: float = 0.0) -> Dict:
        before = len(self._records)
        now = time.time()
        # v10.9.15 (audit chercheurs B12a) : snapshot de l'état RAM avant
        # reconstruction — si _save() échoue, cet état antérieur est restauré
        # (fail-closed : l'appelant voit une exception, l'état servable reste
        # celui déjà persisté). Best effort : les compteurs hits fusionnés sur
        # des records partagés pendant la déduplication ne sont pas restaurés
        # (métadonnées bornées _MAX_HITS, sans effet sur le contenu servi).
        _snap_records, _snap_by_hash, _snap_index, _snap_inv = (
            self._records[:], dict(self._by_hash), dict(self._index),
            {t: set(b) for t, b in self._inv.items()},
        )
        # 1. dedupe by content hash (keep the most-hit record)
        seen: Dict[str, KnowledgeRecord] = {}
        for rec in self._records:
            h = rec.content_hash
            if h in seen:
                seen[h].hits += rec.hits
            else:
                seen[h] = rec
        # 2. Deduplicate reformulations only if the answer is identical.
        # Distinct answers are retained for review, not ranked by popularity.
        by_qa: Dict[Tuple[tuple, str], KnowledgeRecord] = {}
        for rec in seen.values():
            key = (_token_sequence(rec.question), rec.answer)
            cur = by_qa.get(key)
            if cur is None or rec.content_hash < cur.content_hash:
                by_qa[key] = rec
        kept = list(by_qa.values())
        # 3. Optional pruning must not silently resolve a known conflict by age.
        pruned = 0
        if prune_zero_hits_after_days > 0:
            deadline = now - prune_zero_hits_after_days * 86400
            question_counts: Dict[tuple, int] = {}
            for seq, _ in by_qa:
                question_counts[seq] = question_counts.get(seq, 0) + 1
            kept2 = [r for (seq, _), r in by_qa.items()
                     if question_counts[seq] > 1 or r.hits > 0 or r.updated_at > deadline]
            pruned = len(kept) - len(kept2)
            kept = kept2
        self._records, self._by_hash, self._index, self._inv = [], {}, {}, {}
        for rec in kept:
            self._register(rec)
        try:
            self._save()
        except Exception:
            # v10.9.15 (audit chercheurs B12a) : restauration de l'état RAM
            # antérieur — la consolidation n'est « réelle » qu'une fois
            # persistée ; sinon l'appelant reçoit une exception ET un état
            # reconsolidé jamais écrit sur disque.
            self._records, self._by_hash, self._index, self._inv = (
                _snap_records, _snap_by_hash, _snap_index, _snap_inv,
            )
            raise
        return {"before": before, "after": len(self._records),
                "removed_duplicates": before - len(kept) + pruned, "pruned": pruned}

    def stats(self) -> Dict:
        """Store health report."""
        with self._lock:
            if not self._records:
                return {"records": 0, "total_hits": 0, "by_origin": {}, "pending_review": len(self._held)}
            return {
                "records": len(self._records),
                "pending_review": len(self._held),
                "total_hits": sum(r.hits for r in self._records),
                "by_origin": {o: sum(1 for r in self._records if r.origin == o)
                              for o in {r.origin for r in self._records}},
                "store_bytes": os.path.getsize(self.store_path) if os.path.exists(self.store_path) else 0,
            }

    def seed_from_corpus(self, limit: int = 200) -> Dict:
        """Seed the store from the manhaj presets (curated, pre-validated cases)."""
        from .manhaj import get_manhaj_presets
        stored = 0
        for p in get_manhaj_presets()[:limit]:
            out = self.learn(p["query"], p["text"], origin="seeded",
                             tags=[p.get("category", "")])
            stored += 1 if out.get("stored") else 0
        return {"seeded": stored}


# module-level default store (lazy singleton)
_DEFAULT: Optional[HifzStore] = None
_STORE_LOCK = threading.Lock()


def get_store(store_path: str = "hifz_store.json") -> HifzStore:
    """Default shared store (persists across calls in one process AND across restarts).

    v10.9.1 (H-6) : ZOR_HIFZ_STORE_PATH remplace le chemin par défaut (relatif
    au CWD, prévisible et altérable par tout processus écrivant le répertoire
    courant) quand aucun chemin explicite n'est passé.
    """
    global _DEFAULT
    if not store_path or store_path == "hifz_store.json":
        store_path = os.environ.get("ZOR_HIFZ_STORE_PATH") or store_path
    target_abs = os.path.abspath(store_path)
    with _STORE_LOCK:
        if _DEFAULT is None or os.path.abspath(_DEFAULT.store_path) != target_abs:
            _DEFAULT = HifzStore(store_path)
        return _DEFAULT


def install_pack(source: str, store_path: str = "hifz_store.json") -> Dict:
    return get_store(store_path).install_pack(source)


def learn(question: str, answer: str, store_path: str = "hifz_store.json") -> Dict:
    return get_store(store_path).learn(question, answer)


def learn_many(items, origin="learned", store_path="hifz_store.json", tags=None, force=False):
    return get_store(store_path).learn_many(items, origin=origin, tags=tags, force=force)


def lookup(question: str, store_path: str = "hifz_store.json") -> LookupResult:
    return get_store(store_path).lookup(question)


def answer(question: str, llm_fallback: Optional[Callable[[str], str]] = None,
           store_path: str = "hifz_store.json", auto_learn: bool = True) -> Dict:
    return get_store(store_path).answer(question, llm_fallback, auto_learn)


def consolidate(store_path: str = "hifz_store.json") -> Dict:
    return get_store(store_path).consolidate()


def stats(store_path: str = "hifz_store.json") -> Dict:
    return get_store(store_path).stats()

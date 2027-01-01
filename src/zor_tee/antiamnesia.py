# -*- coding: utf-8 -*-
"""zor_tee.antiamnesia — Module Anti-Amnésie (v10.9.14).

Capture, déduplique, horodate et conserve des fiches admises par les
contrôles locaux (Guard, Minhāj, référence et source déclarée). Ni l'admission
ni le stockage ne prouvent la fidélité au passage source : ce module ne
résout pas les sources. L'état de preuve reste ``non_verifie``.

Garantie centrale (fail-closed) :
  - un contenu qui ne passe PAS ``guard.check()`` est rejeté avec la couche
    fautive (P-035 tawhid, P-096 injection, P-098 infiltration, ...) ;
  - un contenu qui n'est PAS orthodoxe au sens manhaj est rejeté ;
  - un contenu SANS source déclarée est rejeté ;
  - un contenu marqué ``verified=False`` par l'appelant est rejeté ;
  - un contenu dont la citation coranique est hors corpus est rejeté (P-097).

Persistance : JSON scellé HMAC-SHA256 (secret dédié ``ZOR_AMNESIA_SECRET``
puis repli ``ZOR_HMAC_SECRET``), écritures atomiques et refus de chargement
sans déplacer ni remplacer un fichier illisible ou non vérifiable. Les secrets
configurés doivent compter au moins 32 octets UTF-8. Re-validation
guard+manhaj de chaque record au chargement,
bornes strictes (cardinalité, taille de champ, rate limit capture).

Sans secret configuré, l'intégrité repose sur le scellement dérivé du chemin
(store integrity key) + un avertissement explicite — même fail-soft documenté
que hifz ; avec un secret, toute altération invalide le scellement.

Découplé du moteur : aucune autre dépendance que les garde-fous (guard,
manhaj, axiome pour le digest du noyau dans les métadonnées).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
from ._local_storage import checked_path, flush_file, SnapshotWriter
import re
import time
import unicodedata
import uuid
import tempfile
import threading
from collections import deque
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from ._textnorm import arabic_lexical_tokens

logger = logging.getLogger("zor_tee.antiamnesia")

# ---------------------------------------------------------------------------
# Bornes strictes (anti-DoS, cohérentes avec hifz / cascade)
# ---------------------------------------------------------------------------
_STORE_MAX_RECORDS = 10_000       # records maximum persistés
_MAX_CONTENT_CHARS = 4_000        # taille maximale d'un contenu capturé
_MAX_SOURCE_CHARS = 200           # taille maximale d'une référence de source
_MAX_QUERY_CHARS = 2_000          # taille maximale de la requête associée
_KINDS = ("fact", "decision", "rule")
_RECENT_WINDOW_S = 60.0           # fenêtre du rate limit
_RECENT_MAX = 120                 # captures maximales par fenêtre
_LOAD_WARN_BYTES = 200_000_000    # refus de chargement au-delà (mémoire)

_SECRET_ENV_DEDICATED = "ZOR_AMNESIA_SECRET"
_SECRET_ENV_FALLBACK = "ZOR_HMAC_SECRET"
_OPTOUT_ENV = "ZOR_AMNESIA"


class AntiAmnesiaError(Exception):
    """Erreur de configuration ou d'intégrité du magasin (fail-closed)."""


@dataclass
class CaptureRecord:
    """Fiche contrôlée localement, horodatée et conservée.

    Les booléens historiques `verified` et `auto_verified` ne certifient
    pas que la fiche corresponde à un passage source indépendant.
    """
    record_id: str
    kind: str
    content: str
    source: str
    ts_utc: str
    content_hash: str
    verified: bool = True
    auto_verified: bool = False
    query: str = ""
    sig: str = ""
    meta: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict:
        """Format disque et export historique ; aucun statut dérivé ajouté."""
        return asdict(self)

    @property
    def evidence_state(self) -> str:
        """AntiAmnesia ne résout ni ne compare un passage source."""
        return "non_verifie"


@dataclass
class CaptureResult:
    """Résultat de stockage local, distinct de la fidélité à une source."""
    accepted: bool
    reason: str
    record_id: str = ""
    duplicate: bool = False
    guard_layer: str = ""
    details: List[str] = field(default_factory=list)

    @property
    def status(self) -> str:
        if not self.accepted:
            return "refused"
        return "duplicate" if self.duplicate else "captured"

    @property
    def stored(self) -> bool:
        """Vrai seulement si cette opération a écrit une nouvelle fiche."""
        return self.status == "captured"

    @property
    def evidence_state(self) -> str:
        return "non_verifie"

    def to_report(self) -> Dict:
        return {**asdict(self), "status": self.status, "stored": self.stored,
                "evidence_state": self.evidence_state}


@dataclass
class IntegrityReport:
    """Rapport de re-validation intégrale du magasin."""
    records: int
    valid: int
    invalid: List[str] = field(default_factory=list)
    sealed: bool = False
    seal_ok: bool = False
    archived_corrupt: bool = False


def _ensure_str(value) -> str:
    """Coercition défensive (v10.6, audit H-04) : jamais d'objet non-str."""
    if value is None:
        return ""
    if not isinstance(value, str):
        try:
            return str(value)
        except Exception:
            return ""
    return value


def _zor_version() -> str:
    """Version du paquet zor_tee (import paresseux anti-cycle)."""
    try:
        from . import __version__ as _v
        return _v
    except Exception:  # pragma: no cover
        return "11.23.1"


def _now_utc() -> str:
    """Horodatage UTC canonique (comparable, sans microsecondes flottantes)."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _get_amnesia_secret() -> Optional[bytes]:
    """Secret dédié d'abord (ZOR_AMNESIA_SECRET), repli ZOR_HMAC_SECRET."""
    for var in (_SECRET_ENV_DEDICATED, _SECRET_ENV_FALLBACK):
        raw = os.environ.get(var)
        if raw:
            key = raw.encode("utf-8")
            if len(key) < 32:
                raise AntiAmnesiaError(f"{var} doit contenir au moins 32 octets UTF-8")
            return key
    logger.warning(
        "Aucun secret anti-amnésie (%s/%s) — magasin scellé par clé d'intégrité "
        "dérivée du chemin (tampering détectable localement, pas par un attaquant "
        "qui réécrit le fichier entier).",
        _SECRET_ENV_DEDICATED, _SECRET_ENV_FALLBACK,
    )
    return None


def _store_integrity_key(store_path: str) -> bytes:
    """Clé d'intégrité de repli dérivée du chemin (scellement local)."""
    return hashlib.sha256(
        ("zor-tee-antiamnesia-integrity:" + str(store_path)).encode("utf-8")
    ).digest()


def _normalize_content(text: str) -> str:
    """Normalisation canonique pour le dédup (NFKC, NFC, espaces compactés)."""
    from ._textnorm import ensure_str
    text = ensure_str(text)
    text = unicodedata.normalize("NFKC", text)
    text = unicodedata.normalize("NFC", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def _content_hash(content_norm: str, kind: str) -> str:
    """Hash de dédup : contenu normalisé + kind (un fait ≠ une règle)."""
    return hashlib.sha256(f"{kind}\x1f{content_norm}".encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Rate limiter borné (anti-rafale)
# ---------------------------------------------------------------------------
class _RateLimiter:
    def __init__(self, window_s: float = _RECENT_WINDOW_S, max_events: int = _RECENT_MAX):
        self._window = float(window_s)
        self._max = int(max_events)
        self._events: deque = deque()

    def allow(self, now: Optional[float] = None) -> Tuple[bool, str]:
        cur = time.time() if now is None else float(now)
        while self._events and cur - self._events[0] > self._window:
            self._events.popleft()
        if len(self._events) >= self._max:
            return False, (
                f"rate limit anti-amnésie: {self._max} captures / {int(self._window)}s dépassées"
            )
        self._events.append(cur)
        return True, "ok"


# ---------------------------------------------------------------------------
# Magasin
# ---------------------------------------------------------------------------
class MemoryStore:
    """Magasin anti-amnésie : capture vérifiée, dédup, horodatage, scellement.

    Tout le chemin est fail-closed : un contenu non conforme aux garde-fous
    doctrinaux, sans source, non vérifié, hors bornes ou en rafale est rejeté
    avec une raison explicite — jamais stocké « pour mémoire ».
    """

    def __init__(self, store_path: Optional[str] = None, secret: Optional[str] = None,
                 max_records: int = _STORE_MAX_RECORDS, *,
                 legacy_store_path: Optional[str] = None):
        """Ouvrir un magasin, sans écriture au chargement.

        Pour un ancien magasin sans secret, ``legacy_store_path`` est
        exactement la chaîne de chemin utilisée lors du scellement ancien.
        Elle ne sert pas à ouvrir un second fichier. Une sauvegarde demandée
        ultérieurement emploie la clé du chemin absolu canonique.
        """
        if os.environ.get(_OPTOUT_ENV) == "0":
            raise AntiAmnesiaError("antiamnesia désactivé par ZOR_AMNESIA=0 (opt-out)")
        self.store_path = str(Path(store_path or os.environ.get(
            "ZOR_AMNESIA_STORE", "antiamnesia_state.json"
        )).resolve())
        self._secret = (
            _get_amnesia_secret() if secret in (None, "") else str(secret).encode("utf-8")
        )
        if self._secret is not None and len(self._secret) < 32:
            raise AntiAmnesiaError("secret anti-amnésie : minimum 32 octets UTF-8")
        if legacy_store_path is not None and (self._secret is not None or not legacy_store_path):
            raise AntiAmnesiaError("chemin de scellement historique invalide ou incompatible avec un secret")
        self._legacy_key = None
        legacy_key = _store_integrity_key(legacy_store_path) if legacy_store_path is not None else None
        self.max_records = int(max_records) if int(max_records) > 0 else _STORE_MAX_RECORDS
        self._held = []
        self._records: Dict[str, CaptureRecord] = {}
        self._by_hash: Dict[str, str] = {}
        self._rate = _RateLimiter()
        # L'indicateur public archived_corrupt reste présent par compatibilité.
        self._lock = threading.RLock()
        self._archived_corrupt = False
        self._writer = SnapshotWriter()
        _parent = Path(self.store_path).parent
        if str(_parent) not in ("", "."):
            _parent.mkdir(parents=True, exist_ok=True)
        self._load(legacy_key=legacy_key)

    # ------------------------------------------------------- scellement
    def _seal_payload(self, payload: Dict, *, key: Optional[bytes] = None) -> str:
        body = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
        key = key or self._secret or _store_integrity_key(self.store_path)
        return hmac.new(key, body, hashlib.sha256).hexdigest()

    def _check_seal(self, payload: Dict, seal: str, *, key: Optional[bytes] = None) -> bool:
        expected = self._seal_payload(payload, key=key)
        if not isinstance(seal, str) or not seal.isascii():
            return False
        return hmac.compare_digest(expected, seal)

    # ------------------------------------------------------- persistance
    def _save(self) -> None:
        payload = {
            "tool": "zor-tee-antiamnesia",
            "version": _zor_version(),
            "records": [r.to_dict() for r in self._records.values()] + [r.to_dict() for r in self._held],
            "saved_utc": _now_utc(),
        }
        seal = self._seal_payload(payload)
        blob = json.dumps({"seal": seal, "payload": payload}, ensure_ascii=False,
                          sort_keys=True).encode("utf-8")
        # v10.9.15 (B8a) : tmp unique via mkstemp, sous verrou.
        with self._lock:
            self._writer.require_ready()
            _p = checked_path(self.store_path)
            _fd, _tmp = tempfile.mkstemp(dir=str(_p.parent or "."), prefix=_p.name + ".", suffix=".tmp")
            try:
                with os.fdopen(_fd, "wb") as fh:
                    fh.write(blob)
                    flush_file(fh)
                self._writer.replace(_tmp, self.store_path)
                self._legacy_key = None
            except Exception:
                try:
                    os.unlink(_tmp)
                except OSError:
                    pass
                raise

    def _load(self, *, legacy_key: Optional[bytes] = None) -> None:
        """Chargement fail-closed : scellement + re-validation de chaque record."""
        p = Path(self.store_path)
        if not p.exists():
            return
        size = p.stat().st_size
        if size > _LOAD_WARN_BYTES:
            raise AntiAmnesiaError(
                f"magasin anti-amnésie trop gros ({size} octets > {_LOAD_WARN_BYTES}) — refus"
            )
        try:
            blob = json.loads(p.read_text(encoding="utf-8"))
            payload = blob["payload"]
            seal = blob.get("seal", "")
            if not isinstance(payload, dict) or not isinstance(payload.get("records"), list):
                raise ValueError("format de magasin invalide")
        except (OSError, ValueError, KeyError, AttributeError, TypeError) as exc:
            raise AntiAmnesiaError("magasin anti-amnésie illisible ; original conservé") from exc
        if not self._check_seal(payload, seal):
            if legacy_key is None or not self._check_seal(payload, seal, key=legacy_key):
                raise AntiAmnesiaError(
                    "scellement anti-amnésie invalide ; original conservé. "
                    "Pour un ancien magasin sans secret, fournir son chemin historique exact."
                )
            self._legacy_key = legacy_key
        records = payload["records"]
        if len(records) > self.max_records:
            raise AntiAmnesiaError(
                f"magasin %s: {len(records)} records > cap {self.max_records} — refus"
                % self.store_path
            )
        for rd in records:
            rec = self._revive_record(rd, key=self._legacy_key)
            if rec is None:
                continue
            # re-validation doctrinale au chargement (hifz H-02) : un record
            # validé hier peut violer un garde-fou renforcé aujourd'hui.
            reason, layer = self._doctrinal_check(rec.content, rec.kind, rec.query)
            if layer == "guard_review":
                if self._legacy_key is not None:
                    rec.sig = self._record_sig(rec)
                self._held.append(rec)
                continue
            if reason:
                logger.warning(
                    "record %s rejeté au chargement (%s) — garde-fou renforcé", rec.record_id, reason
                )
                continue
            if self._legacy_key is not None:
                rec.sig = self._record_sig(rec)
            self._records[rec.record_id] = rec
            self._by_hash.setdefault(rec.content_hash, rec.record_id)

    def _revive_record(self, rd: Dict, *, key: Optional[bytes] = None) -> Optional[CaptureRecord]:
        try:
            content = _ensure_str(rd.get("content"))
            if not content or len(content) > _MAX_CONTENT_CHARS:
                return None
            rec = CaptureRecord(
                record_id=_ensure_str(rd.get("record_id"))[:64],
                kind=_ensure_str(rd.get("kind")),
                content=content,
                source=_ensure_str(rd.get("source"))[:_MAX_SOURCE_CHARS],
                ts_utc=_ensure_str(rd.get("ts_utc"))[:32],
                content_hash=_ensure_str(rd.get("content_hash"))[:64],
                verified=bool(rd.get("verified", False)),
                auto_verified=bool(rd.get("auto_verified", False)),
                query=_ensure_str(rd.get("query"))[:_MAX_QUERY_CHARS],
                sig=_ensure_str(rd.get("sig"))[:128],
                meta={_ensure_str(k)[:40]: _ensure_str(v)[:120]
                      for k, v in dict(rd.get("meta") or {}).items()},
            )
            if (not rec.record_id or rec.kind not in _KINDS or not rec.content_hash
                    or not rec.ts_utc or rec.sig != self._record_sig(rec, rd.get("_sig_meta", ""), key=key)):
                return None
            return rec
        except Exception:
            return None

    def _record_sig(self, rec: CaptureRecord, sig_meta: str = "", *, key: Optional[bytes] = None) -> str:
        # le champ sig est EXCLU du HMAC : il ne peut pas sceller lui-même
        # (sinon la re-validation au chargement compare un HMAC à lui-même).
        body = json.dumps(
            {k: v for k, v in rec.to_dict().items() if k != "sig"},
            sort_keys=True, ensure_ascii=False,
        ).encode("utf-8")
        key = key or self._secret or _store_integrity_key(self.store_path)
        return hmac.new(key, body, hashlib.sha256).hexdigest()

    # ------------------------------------------------------- garde-fous
    def _doctrinal_check(self, content: str, kind: str, query: str) -> Tuple[str, str]:
        """Blocage STRICT : guard 18 couches + manhaj. Retourne (raison, couche)."""
        from . import guard as _guard, manhaj as _manhaj
        verdict = _guard.check(content, query)
        if not verdict.allowed:
            layer = verdict.reasons[0].split(":")[0] if verdict.reasons else "guard"
            return (f"guard blocked: {layer}", layer)
        if verdict.review:
            return ("guard_review", "guard_review")
        report = _manhaj.analyze_infiltration(content, query)
        if getattr(report, "verdict", "") == "guard_review":
            return ("guard_review", "guard_review")
        if not report.orthodox_aligned:
            return ("manhaj: infiltration sectaire détectée", "manhaj")
        return ("", "")

    # ------------------------------------------------------- API publique
    def capture(self, content: str, kind: str = "fact", source: str = "",
                query: str = "", verified: bool = True,
                meta: Optional[Dict[str, str]] = None) -> CaptureResult:
        """Capturer une connaissance durable — STRICT : rejet si non conforme.

        ``verified`` est un signal historique de l'appelant : False
        ou une source vide impliquent un refus. Une source déclarée et les
        contrôles locaux ne sont pas une vérification indépendante du texte.
        """
        if self._writer.uncertain:
            return CaptureResult(False, "commit uncertain: reopen and verify store")
        content = _ensure_str(content)
        kind = _ensure_str(kind).strip().lower()
        source = _ensure_str(source).strip()
        query = _ensure_str(query)[:_MAX_QUERY_CHARS]

        ok, why = self._rate.allow()
        if not ok:
            return CaptureResult(False, why, details=["rate_limit"])

        if not content:
            return CaptureResult(False, "empty_content")
        if len(content) > _MAX_CONTENT_CHARS:
            return CaptureResult(False,
                                 f"content too large ({len(content)} > {_MAX_CONTENT_CHARS} chars)")
        if kind not in _KINDS:
            return CaptureResult(False, f"invalid kind '{kind}' (attendus: {_KINDS})")
        if not source:
            return CaptureResult(False, "missing_source (non vérifiable → non capturable)",
                                 details=["strict_verified"])
        if len(source) > _MAX_SOURCE_CHARS:
            return CaptureResult(False, f"source too large ({len(source)} > {_MAX_SOURCE_CHARS})")
        if not verified:
            return CaptureResult(False, "unverified content refused (blocage strict)",
                                 details=["strict_verified"])

        reason, layer = self._doctrinal_check(content, kind, query)
        if reason:
            return CaptureResult(False, reason, guard_layer=layer, details=[layer if layer == "guard_review" else "guard_fou_blocked"])

        content_norm = _normalize_content(content)
        chash = _content_hash(content_norm, kind)
        existing = self._by_hash.get(chash)
        if existing:
            rec = self._records[existing]
            return CaptureResult(True, "duplicate (déjà capturé)", record_id=existing,
                                 duplicate=True,
                                 details=[f"first captured at {rec.ts_utc}"])

        if len(self._records) + len(self._held) >= self.max_records:
            return CaptureResult(False,
                                 f"cap atteint ({self.max_records} records) — capture refusée")

        rec = CaptureRecord(
            record_id=uuid.uuid4().hex[:16],
            kind=kind,
            content=content,
            source=source,
            ts_utc=_now_utc(),
            content_hash=chash,
            verified=True,
            auto_verified=True,
            query=query,
            sig="",
            meta={_ensure_str(k)[:40]: _ensure_str(v)[:120] for k, v in dict(meta or {}).items()},
        )
        rec.sig = self._record_sig(rec)
        self._records[rec.record_id] = rec
        self._by_hash[chash] = rec.record_id
        try:
            self._save()
        except Exception as exc:
            self._records.pop(rec.record_id, None)
            self._by_hash.pop(chash, None)
            return CaptureResult(False, f"persist failed: {type(exc).__name__}")
        return CaptureResult(True, "captured", record_id=rec.record_id)

    def _readable(self, rec, query=None):
        reason, _ = self._doctrinal_check(rec.content, rec.kind, rec.query)
        if not reason and query is not None and query != rec.query:
            reason, _ = self._doctrinal_check(rec.content, rec.kind, query)
        return not reason

    def get(self, record_id: str) -> Optional[CaptureRecord]:
        rec = self._records.get(_ensure_str(record_id)[:64])
        return CaptureRecord(**rec.to_dict()) if rec and self._readable(rec) else None

    def recent(self, n: int = 20) -> List[CaptureRecord]:
        """Les N records les plus récents (horodatage UTC décroissant)."""
        n = max(0, min(int(n), len(self._records)))
        recs = sorted(self._records.values(), key=lambda r: r.ts_utc, reverse=True)
        return [CaptureRecord(**r.to_dict()) for r in recs[:n] if self._readable(r)]

    def find(self, text: str, top_k: int = 5, min_score: float = 0.55) -> List[Tuple[CaptureRecord, float]]:
        """Recherche par similarité token-set (jaccard) — même mécanique hifz."""
        text = _ensure_str(text)
        if not text:
            return []
        # tokenisation SANS ponctuation (les « commerciales. » ≠ « commerciales »
        # cassaient le jaccard) + stopwords légers, cohérent avec rag._tokens.
        stopwords = frozenset(
            "le la les un une des du de d l et ou mais donc or ni car que qui quoi dont "
            "a au aux avec sans sur sous dans pour par en y est sont il elle ils elles je "
            "tu nous vous on ce cet cette ces son sa ses the of to and is are it this that".split()
        )

        def _tok(t: str) -> frozenset:
            norm = _normalize_content(t)
            toks = set(re.findall(r"[a-z\u00e0-\u00ff0-9]+", norm))
            toks.update(arabic_lexical_tokens(norm))
            return frozenset(t for t in toks if t not in stopwords)

        tokens = _tok(text)
        if not tokens:
            return []
        scored: List[Tuple[float, str]] = []
        for rec in self._records.values():
            rtokens = _tok(rec.content)
            union = tokens | rtokens
            score = len(tokens & rtokens) / len(union) if union else 0.0
            if score >= min_score:
                scored.append((score, rec.record_id))
        scored.sort(reverse=True)
        return [(CaptureRecord(**rec.to_dict()), sc)
                for sc, rid in scored[:max(1, min(int(top_k), 20))]
                if self._readable(rec := self._records[rid], text)]

    def verify_integrity(self) -> IntegrityReport:
        """Re-sceller chaque record + re-valider les garde-fous + vérifier le
        SCELLEMENT DU FICHIER DISQUE (v10.9.15, audit chercheurs B8c : le
        seal_ok était codé en dur sans jamais relire le fichier)."""
        invalid: List[str] = []
        seal_ok = True
        try:
            blob = json.loads(Path(self.store_path).read_text(encoding="utf-8"))
            payload, seal = blob.get("payload", {}), blob.get("seal", "")
            if not self._check_seal(payload, seal) and (
                self._legacy_key is None or not self._check_seal(payload, seal, key=self._legacy_key)
            ):
                seal_ok = False
                invalid.append("store_file:seal_invalid (tampering disque)")
        except FileNotFoundError:
            pass
        except Exception:
            seal_ok = False
            invalid.append("store_file:unreadable")
        for rec in list(self._records.values()):
            if rec.sig != self._record_sig(rec):
                invalid.append(f"{rec.record_id}:signature")
                continue
            reason, _ = self._doctrinal_check(rec.content, rec.kind, rec.query)
            if reason:
                invalid.append(f"{rec.record_id}:{reason}")
        return IntegrityReport(
            records=len(self._records),
            valid=len(self._records) - len(invalid),
            invalid=invalid,
            sealed=self._secret is not None,
            seal_ok=seal_ok,
            archived_corrupt=self._archived_corrupt,
        )

    def export_sealed(self) -> Dict:
        """Pack scellé pour transfert (cascade) — re-vérifiable à l'arrivée."""
        payload = {
            "tool": "zor-tee-antiamnesia-pack",
            "version": _zor_version(),
            "records": [r.to_dict() for r in self._records.values() if self._readable(r)],
            "exported_utc": _now_utc(),
        }
        return {"seal": self._seal_payload(payload), "payload": payload}

    def import_sealed(self, pack: Dict, require_valid_signature: bool = True) -> Tuple[int, str]:
        """Importer un pack scellé — refus si scellement invalide (fail-closed)."""
        if not isinstance(pack, dict) or "payload" not in pack:
            return 0, "invalid pack"
        if pack.get("seal"):
            if not self._check_seal(pack["payload"], pack.get("seal", "")):
                return 0, "seal invalid (tampering)"
        elif require_valid_signature:
            return 0, "unsigned pack refused (require_valid_signature=True)"
        records = pack["payload"].get("records", [])
        if len(records) > self.max_records:
            return 0, "pack too large"
        if self._writer.uncertain:
            return 0, "commit uncertain: reopen and verify store"
        pending = []
        for rd in records:
            if len(self._records) + len(self._held) >= self.max_records:
                break
            rec = self._revive_record(rd)
            if rec is None:
                continue
            reason, _ = self._doctrinal_check(rec.content, rec.kind, rec.query)
            if reason:
                continue
            if rec.record_id in self._records or rec.content_hash in self._by_hash:
                continue
            rec.sig = self._record_sig(rec)
            self._records[rec.record_id] = rec
            self._by_hash[rec.content_hash] = rec.record_id
            pending.append(rec)
        if pending:
            try:
                self._save()
            except Exception:
                for rec in pending:
                    self._records.pop(rec.record_id, None)
                    self._by_hash.pop(rec.content_hash, None)
                raise
        return len(pending), "ok"

    def stats(self) -> Dict:
        by_kind: Dict[str, int] = {}
        for rec in self._records.values():
            by_kind[rec.kind] = by_kind.get(rec.kind, 0) + 1
        return {
            "records": len(self._records),
            "pending_review": len(self._held),
            "evidence_state": "non_verifie",
            "by_kind": by_kind,
            "max_records": self.max_records,
            "sealed": self._secret is not None,
            "store_path": self.store_path,
            "axiome_core_digest": _core_digest_safe(),
        }


def _core_digest_safe() -> str:
    try:
        from .axiome import core_digest
        return core_digest()
    except Exception:
        return ""


# ---------------------------------------------------------------------------
# Fonctions module-level (style hifz)
# ---------------------------------------------------------------------------
_DEFAULT_STORE: Optional[MemoryStore] = None


def get_store(store_path: Optional[str] = None, secret: Optional[str] = None) -> MemoryStore:
    global _DEFAULT_STORE
    if store_path is None and secret is None and _DEFAULT_STORE is not None:
        return _DEFAULT_STORE
    store = MemoryStore(store_path, secret)
    if store_path is None and secret is None:
        _DEFAULT_STORE = store
    return store


def capture(content: str, kind: str = "fact", source: str = "", query: str = "",
            verified: bool = True, meta: Optional[Dict[str, str]] = None) -> CaptureResult:
    return get_store().capture(content, kind, source, query, verified, meta)


def memory_stats() -> Dict:
    return get_store().stats()

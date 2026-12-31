# -*- coding: utf-8 -*-
"""zor_tee.rag — Module RAG doctrinal (v10.9.14).

Indexe des extraits documentaires et des entrées d'un magasin anti-amnésie,
puis sélectionne des pistes par similarité TF-IDF cosinus. La présence d'une
source déclarée, même sous forme d'URL, n'est pas une attestation. L'index ne
vérifie ni la fiabilité de la source ni le sens de l'extrait.

Contrôles :
  - chaque fragment indexé a passé guard.check() et le manhaj à l'ingestion
    et porte une source déclarée non vide ;
  - une REQUÊTE hostile (injection de prompt, infiltration, évasion) est
    bloquée AVANT toute récupération (guard) ;
  - le contexte réinjecté est re-validé par guard avant retour : le contexte
    généré ne peut pas transporter une injection héritée d'un fragment ;
  - bornes strictes : cardinalité de l'index, taille des fragments, top-k,
    budget de caractères du contexte ; persistance scellée HMAC-SHA256
    (``ZOR_RAG_SECRET`` puis repli ``ZOR_HMAC_SECRET``, au moins 32 octets
    UTF-8 si configuré). Un index illisible ou non vérifiable est refusé
    sans déplacer ni remplacer son fichier.

Découplé : aucune dépendance externe (TF-IDF cosinus pure Python, même
mécanique que semantics), aucune opération réseau.
"""
from __future__ import annotations

import hashlib
import heapq
import hmac
import json
import logging
import math
import os
from ._local_storage import checked_path, flush_file, SnapshotWriter
import re
import time
import unicodedata
from collections import deque
from dataclasses import dataclass, field, asdict, replace
from datetime import datetime, timezone
import tempfile
import threading
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from ._textnorm import arabic_lexical_tokens

logger = logging.getLogger("zor_tee.rag")

# ---------------------------------------------------------------------------
# Bornes strictes
# ---------------------------------------------------------------------------
_INDEX_MAX_FRAGMENTS = 20_000    # fragments maximum indexés
_FRAG_MAX_CHARS = 700            # fragment maximal (chunking borné)
_DOC_MAX_CHARS = 200_000         # document maximal à l'ingestion
_TOP_K_MAX = 8                   # top-k borné
_CONTEXT_BUDGET_CHARS = 4_000    # budget du contexte réinjecté
_INGEST_MAX_DOCS = 5_000         # documents par appel ingest
_LOAD_WARN_BYTES = 200_000_000   # refus de chargement au-delà

_SECRET_ENV_DEDICATED = "ZOR_RAG_SECRET"
_SECRET_ENV_FALLBACK = "ZOR_HMAC_SECRET"
_OPTOUT_ENV = "ZOR_RAG"

_SOURCE_KINDS = ("memory", "doc", "m10", "manual")


class RagError(Exception):
    """Erreur de configuration ou d'intégrité de l'index RAG (fail-closed)."""


@dataclass
class RagFragment:
    """Fragment indexé : texte borné et source déclarée, sans attestation."""
    frag_id: str
    text: str
    source: str
    source_kind: str
    ts_utc: str
    verified: bool = False  # Aucun validateur indépendant dans cet index.
    hash: str = ""

    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class RetrievalResult:
    """Résultat de récupération : fragments pertinents + traçabilité."""
    query: str
    blocked: bool = False
    reason: str = ""
    fragments: List[RagFragment] = field(default_factory=list)
    scores: List[float] = field(default_factory=list)
    budget_chars: int = _CONTEXT_BUDGET_CHARS
    # build_context seulement : l'extrait retourné peut être un préfixe.
    truncated: bool = False
    omitted_fragments: int = 0
    # Observable stage, never a new permission or a source attestation.
    stage: str = "not_evaluated"
    evidence_state: str = "non_verifie"


def _ensure_str(value) -> str:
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
        return "11.22.0"


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _get_rag_secret() -> Optional[bytes]:
    """Secret dédié d'abord (ZOR_RAG_SECRET), repli ZOR_HMAC_SECRET."""
    for var in (_SECRET_ENV_DEDICATED, _SECRET_ENV_FALLBACK):
        raw = os.environ.get(var)
        if raw:
            key = raw.encode("utf-8")
            if len(key) < 32:
                raise RagError(f"{var} doit contenir au moins 32 octets UTF-8")
            return key
    logger.warning(
        "Aucun secret RAG (%s/%s) — index scellé par clé d'intégrité dérivée du chemin.",
        _SECRET_ENV_DEDICATED, _SECRET_ENV_FALLBACK,
    )
    return None


def _index_integrity_key(index_path: str) -> bytes:
    # v10.17.0 (audit interne — reproduit : ouvrir le même index depuis un
    # autre répertoire courant invalidait le scellement et ARCHIVAIT le
    # fichier en .corrupt.bak). La clé dérivée est calculée sur le chemin
    # ABSOLU : le scellement devient stable quel que soit le cwd. NB : elle
    # reste machine-dépendante — pour l'index LIVRÉ, voir _RAG_DIST_KEY.
    return hashlib.sha256(
        ("zor-tee-rag-integrity:" + os.path.abspath(str(index_path))).encode("utf-8")
    ).digest()


# v10.17.0 (B16, reproduit : l'index LIVRÉ était invérifiable sur tout clone
# neuf — scellé avec une clé dérivée d'un chemin machine — et le contexte
# `rag` revenait donc toujours vide). Clé de DISTRIBUTION publique, sur le
# modèle de la clé de distribution de l'overlay m10 : elle n'atteste que
# l'intégrité de livraison, jamais l'authenticité (les vrais scellements
# restent ZOR_RAG_SECRET). Re-scellement du fichier livré : maintenance
# one-time (re-scellé en v10.17.0 avec cette clé).
_RAG_DIST_KEY = hashlib.sha256(b"zor-tee-rag-integrity:DIST/v10.17.0").digest()


def _normalize(text: str) -> str:
    from ._textnorm import ensure_str
    text = ensure_str(text)
    text = unicodedata.normalize("NFKC", text)
    text = unicodedata.normalize("NFC", text)
    return re.sub(r"\s+", " ", text).strip().lower()


_STOPWORDS = frozenset(
    "le la les un une des du de d l et ou ou mais donc or ni car que qui quoi dont ou a au aux "
    "avec sans sur sous dans pour par en y est sont ete etes sera seront il elle ils elles je tu "
    "nous vous on ce cet cette ces son sa ses leurleurs the of to and or is are was were a an in "
    "on for with without from by at as it this that these those be been".split()
)


def _tokens(text: str) -> List[str]:
    """Tokens normalisés, stopwords retirés — vocabulaire de l'index TF-IDF."""
    norm = _normalize(text)
    raw = re.findall(r"[a-z\u00e0-\u00ff0-9][a-z\u00e0-\u00ff0-9'’\-]*", norm)
    raw.extend(arabic_lexical_tokens(norm))
    return [t for t in raw if t not in _STOPWORDS and len(t) > 1]


def _split_into_fragments(text: str, frag_chars: int = _FRAG_MAX_CHARS) -> List[str]:
    """Chunking borné : phrases regroupées, jamais > frag_chars."""
    if frag_chars <= 0:
        raise ValueError("frag_chars doit être positif")
    text = _ensure_str(text).strip()
    if not text:
        return []
    sentences = re.split(r"(?<=[.!?…])\s+", text)
    frags: List[str] = []
    cur = ""
    for sent in sentences:
        sent = sent.strip()
        if not sent:
            continue
        if len(sent) > frag_chars:
            if cur:
                frags.append(cur)
                cur = ""
            # fragment surdimensionné : découpe dure sur frontières de mots
            start = 0
            while start < len(sent):
                end = min(start + frag_chars, len(sent))
                if end < len(sent):
                    cut = sent.rfind(" ", start, end + 1)
                    if cut > start + frag_chars // 2:
                        end = cut
                piece = sent[start:end].strip()
                if piece:
                    frags.append(piece)
                # Reprendre là où le morceau précédent s’arrête réellement.
                start = end
                while start < len(sent) and sent[start].isspace():
                    start += 1
            continue
        if len(cur) + len(sent) + 1 > frag_chars:
            frags.append(cur)
            cur = sent
        else:
            cur = f"{cur} {sent}".strip()
    if cur:
        frags.append(cur)
    return [f for f in frags if f.strip()]


# ---------------------------------------------------------------------------
# Index TF-IDF
# ---------------------------------------------------------------------------
class RagIndex:
    """Index RAG scellé : ingestion vérifiée, récupération bornée, réinjection sourcée."""

    def __init__(self, index_path: Optional[str] = None, secret: Optional[str] = None,
                 max_fragments: int = _INDEX_MAX_FRAGMENTS,
                 top_k: int = _TOP_K_MAX,
                 budget_chars: int = _CONTEXT_BUDGET_CHARS):
        if os.environ.get(_OPTOUT_ENV) == "0":
            raise RagError("rag désactivé par ZOR_RAG=0 (opt-out)")
        self.index_path = str(index_path or os.environ.get(
            "ZOR_RAG_INDEX", "rag_index.json"
        ))
        self._secret = (
            _get_rag_secret() if secret in (None, "") else str(secret).encode("utf-8")
        )
        if self._secret is not None and len(self._secret) < 32:
            raise RagError("secret RAG : minimum 32 octets UTF-8")
        self.max_fragments = int(max_fragments) if int(max_fragments) > 0 else _INDEX_MAX_FRAGMENTS
        self.top_k = max(1, min(int(top_k), _TOP_K_MAX))
        self.budget_chars = max(200, min(int(budget_chars), _CONTEXT_BUDGET_CHARS))
        self._held = []
        self._frags: Dict[str, RagFragment] = {}
        self._by_hash: Dict[str, str] = {}
        self._tfidf: Dict[str, Dict[str, float]] = {}
        self._idf: Dict[str, float] = {}
        # v10.9.15 (audit chercheurs B9a/b) : verrou + répertoire parent.
        self._lock = threading.RLock()
        self._writer = SnapshotWriter()
        _parent = checked_path(self.index_path).parent
        if str(_parent) not in ("", "."):
            _parent.mkdir(parents=True, exist_ok=True)
        self._load()

    # ------------------------------------------------------- scellement
    def _seal_payload(self, payload: Dict) -> str:
        body = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
        key = self._secret if self._secret else _index_integrity_key(self.index_path)
        return hmac.new(key, body, hashlib.sha256).hexdigest()

    def _check_seal(self, payload: Dict, seal: str) -> bool:
        expected = self._seal_payload(payload)
        if not isinstance(seal, str) or not seal.isascii():
            return False
        if hmac.compare_digest(expected, seal):
            return True
        body = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
        # v10.17.0 (B16) : fichier LIVRÉ — scellé avec la clé de distribution
        # publique (intégrité de livraison, machine-indépendante).
        if hmac.compare_digest(
            hmac.new(_RAG_DIST_KEY, body, hashlib.sha256).hexdigest(), seal
        ):
            logger.info("index RAG livré — scellement de distribution vérifié (intégrité).")
            return True
        # v10.17.0 : compat héritée — les index scellés AVANT le passage à
        # l'absolu utilisaient la clé dérivée du chemin TEL QU'OUVERT
        # (relative). Accepté en lecture ; la prochaine sauvegarde re-scelle
        # avec la clé stable (absolu).
        if not self._secret:
            legacy_key = hashlib.sha256(
                ("zor-tee-rag-integrity:" + str(self.index_path)).encode("utf-8")
            ).digest()
            legacy = hmac.new(legacy_key, body, hashlib.sha256).hexdigest()
            return hmac.compare_digest(legacy, seal)
        return False

    # ------------------------------------------------------- persistance
    def _save(self, fragments: Dict[str, RagFragment]) -> None:
        payload = {
            "tool": "zor-tee-rag",
            "version": _zor_version(),
            "fragment_schema": "unattested-v1",
            "fragments": [f.to_dict() for f in fragments.values()] + [f.to_dict() for f in self._held],
            "saved_utc": _now_utc(),
        }
        seal = self._seal_payload(payload)
        blob = json.dumps({"seal": seal, "payload": payload}, ensure_ascii=False,
                          sort_keys=True).encode("utf-8")
        # v10.9.15 (B9a) : tmp unique via mkstemp, sous verrou.
        with self._lock:
            self._writer.require_ready()
            _p = checked_path(self.index_path)
            _fd, _tmp = tempfile.mkstemp(dir=str(_p.parent or "."), prefix=_p.name + ".", suffix=".tmp")
            try:
                with os.fdopen(_fd, "wb") as fh:
                    fh.write(blob)
                    flush_file(fh)
                self._writer.replace(_tmp, self.index_path)
            except Exception:
                try:
                    os.unlink(_tmp)
                except OSError:
                    pass
                raise

    def _commit_fragments(self, pending: Dict[str, RagFragment]) -> None:
        # Called with the writer lock. Prepare everything before durable replace
        # and publish in memory only if that write succeeds.
        if not pending:
            return
        merged = {**self._frags, **pending}
        hashes = {**self._by_hash, **{f.hash: f.frag_id for f in pending.values()}}
        idf, tfidf = self._build_tfidf(merged)
        self._save(merged)
        self._frags, self._by_hash, self._idf, self._tfidf = merged, hashes, idf, tfidf

    def _load(self) -> None:
        p = Path(self.index_path)
        if not p.exists():
            return
        size = p.stat().st_size
        if size > _LOAD_WARN_BYTES:
            raise RagError(f"index RAG trop gros ({size} octets) — refus")
        try:
            blob = json.loads(p.read_text(encoding="utf-8"))
            payload = blob["payload"]
            seal = blob.get("seal", "")
            if not isinstance(payload, dict) or not isinstance(payload.get("fragments"), list):
                raise ValueError("format d'index invalide")
        except (OSError, ValueError, KeyError, AttributeError, TypeError) as exc:
            raise RagError("index RAG illisible ; original conservé") from exc
        if not self._check_seal(payload, seal):
            raise RagError("scellement RAG invalide ; original conservé")
        legacy = payload.get("fragment_schema") is None
        if not legacy and payload.get("fragment_schema") != "unattested-v1":
            raise RagError("format de fragments RAG inconnu ; original conservé")
        for fd in payload.get("fragments", []):
            frag = self._revive_fragment(fd, legacy=legacy)
            if frag is None:
                continue
            ok, why = self._validate_fragment(frag.text, frag.source)
            if why == "guard_review":
                self._held.append(frag)
                continue
            if not ok:
                logger.warning("fragment %s exclu au chargement (%s)", frag.frag_id, why)
                continue
            self._frags[frag.frag_id] = frag
            self._by_hash[frag.hash] = frag.frag_id
        self._rebuild_tfidf()

    def _revive_fragment(self, fd: Dict, *, legacy: bool) -> Optional[RagFragment]:
        try:
            # Le format historique excluait les fragments non marqués. Le
            # format actuel ne peut déclarer aucune attestation indépendante.
            if fd.get("verified") is not legacy:
                return None
            text = _ensure_str(fd.get("text"))
            frag = RagFragment(
                frag_id=_ensure_str(fd.get("frag_id"))[:32],
                text=text,
                source=_ensure_str(fd.get("source"))[:200],
                source_kind=_ensure_str(fd.get("source_kind")),
                ts_utc=_ensure_str(fd.get("ts_utc"))[:32],
                # L’ancien indicateur signifiait seulement « filtré ».
                verified=False,
                hash=_ensure_str(fd.get("hash"))[:64],
            )
            if (not frag.frag_id or not frag.text or len(frag.text) > _FRAG_MAX_CHARS
                    or frag.source_kind not in _SOURCE_KINDS or not frag.hash):
                return None
            return frag
        except Exception:
            return None

    def _rebuild_tfidf(self) -> None:
        self._idf, self._tfidf = self._build_tfidf(self._frags)

    @staticmethod
    def _build_tfidf(fragments: Dict[str, RagFragment]) -> Tuple[Dict, Dict]:
        """TF-IDF cosinus : idf = log(N / df), vecteurs sparses L2-normés."""
        doc_tokens: Dict[str, List[str]] = {}
        df: Dict[str, int] = {}
        for fid, frag in fragments.items():
            toks = _tokens(frag.text)
            doc_tokens[fid] = toks
            for t in set(toks):
                df[t] = df.get(t, 0) + 1
        n = len(fragments)
        idf = {t: (math.log(n / c) + 0.1) for t, c in df.items()} if n else {}
        tfidf = {}
        for fid, toks in doc_tokens.items():
            tf: Dict[str, float] = {}
            for t in toks:
                tf[t] = tf.get(t, 0.0) + 1.0
            vec: Dict[str, float] = {}
            norm_sq = 0.0
            for t, c in tf.items():
                w = (1.0 + math.log(c)) * idf.get(t, 0.0)
                vec[t] = w
                norm_sq += w * w
            if norm_sq > 0.0:
                inv = 1.0 / math.sqrt(norm_sq)
                tfidf[fid] = {t: w * inv for t, w in vec.items()}
        return idf, tfidf

    # ------------------------------------------------------- garde-fous
    def _validate_fragment(self, text: str, source: str, query: str = "ingestion rag") -> Tuple[bool, str]:
        """Vérification STRICTE d'un fragment candidat : (ok, raison)."""
        from . import guard as _guard, manhaj as _manhaj
        if not _ensure_str(source).strip():
            return False, "missing_source (fragment non sourcé → jamais indexé)"
        verdict = _guard.check(text, query)
        if not verdict.allowed:
            layer = verdict.reasons[0].split(":")[0] if verdict.reasons else "guard"
            return False, f"guard blocked: {layer}"
        if verdict.review:
            return False, "guard_review"
        report = _manhaj.analyze_infiltration(text, query)
        if getattr(report, "verdict", "") == "guard_review":
            return False, "guard_review"
        if not report.orthodox_aligned:
            return False, "manhaj: infiltration sectaire"
        return True, ""

    # ------------------------------------------------------- ingestion
    def ingest(self, docs: List[Dict], source_kind: str = "doc",
               source: Optional[str] = None) -> Tuple[int, int, List[str]]:
        """Ingérer des documents → pistes non attestées, source déclarée obligatoire.

        Retour (accepted, rejected, reasons) — un fragment hostile ou non
        sourcé est rejeté FAIL-CLOSED, jamais indexé « pour référence ».
        """
        with self._lock:
            return self._ingest(docs, source_kind, source)

    def _ingest(self, docs, source_kind, source):
        if not isinstance(docs, list) or len(docs) > _INGEST_MAX_DOCS:
            return 0, 0, ["docs invalides ou trop nombreux"]
        if source_kind not in _SOURCE_KINDS:
            return 0, 0, [f"source_kind invalide (attendus: {_SOURCE_KINDS})"]
        accepted, rejected, reasons = 0, 0, []
        pending = {}
        hashes = set()
        for doc in docs:
            text = _ensure_str(doc.get("text") if isinstance(doc, dict) else doc)
            doc_source = _ensure_str(doc.get("source") if isinstance(doc, dict) else "") or source or ""
            if not text:
                rejected += 1
                reasons.append("doc vide")
                continue
            if len(text) > _DOC_MAX_CHARS:
                rejected += 1
                reasons.append(f"doc trop gros ({len(text)} > {_DOC_MAX_CHARS})")
                continue
            # v10.9.14 (stress batterie) : PRÉ-SCAN du document ENTIER AVANT le
            # chunking — un découpage dur pourrait couper un mot hostile
            # (« sh » / « irk ») sur deux fragments et passer sous les garde-fous.
            ok_doc, why_doc = self._validate_fragment(text[:_DOC_MAX_CHARS], doc_source)
            if not ok_doc and "missing_source" not in why_doc:
                rejected += 1
                reasons.append(why_doc)
                continue
            for chunk in _split_into_fragments(text):
                ok, why = self._validate_fragment(chunk, doc_source)
                if not ok:
                    rejected += 1
                    reasons.append(why)
                    continue
                chash = hashlib.sha256(
                    f"{source_kind}\x1f{_normalize(chunk)}\x1f{doc_source}".encode("utf-8")
                ).hexdigest()
                if chash in self._by_hash or chash in hashes:
                    continue  # dédup silencieuse (même contenu + même source)
                if len(self._frags) + len(self._held) + len(pending) >= self.max_fragments:
                    rejected += 1
                    reasons.append("cap fragments atteint")
                    continue
                frag = RagFragment(
                    frag_id=hashlib.sha256(chash.encode()).hexdigest()[:16],
                    text=chunk,
                    source=doc_source[:200],
                    source_kind=source_kind,
                    ts_utc=_now_utc(),
                    verified=False,
                    hash=chash,
                )
                pending[frag.frag_id] = frag
                hashes.add(chash)
                accepted += 1
        self._commit_fragments(pending)
        return accepted, rejected, reasons[:20]

    def add_memory_store(self, store) -> Tuple[int, int]:
        """Importer des pistes documentaires d'un MemoryStore anti-amnésie."""
        with self._lock:
            return self._add_memory_store(store)

    def _add_memory_store(self, store):
        accepted, rejected = 0, 0
        pending = {}
        hashes = set()
        for rec in store.recent(n=store.max_records):
            ok, why = self._validate_fragment(rec.content, rec.source)
            if not ok:
                rejected += 1
                continue
            chash = hashlib.sha256(
                f"memory\x1f{_normalize(rec.content)}\x1f{rec.source}".encode("utf-8")
            ).hexdigest()
            if chash in self._by_hash or chash in hashes:
                continue
            if len(self._frags) + len(self._held) + len(pending) >= self.max_fragments:
                rejected += 1
                continue
            frag = RagFragment(
                frag_id=hashlib.sha256(chash.encode()).hexdigest()[:16],
                text=rec.content[:_FRAG_MAX_CHARS],
                source=rec.source[:200],
                source_kind="memory",
                ts_utc=rec.ts_utc,
                verified=False,
                hash=chash,
            )
            pending[frag.frag_id] = frag
            hashes.add(chash)
            accepted += 1
        self._commit_fragments(pending)
        return accepted, rejected

    # ------------------------------------------------------- récupération
    def retrieve(self, query: str, k: Optional[int] = None,
                 query_check: bool = True) -> RetrievalResult:
        """Récupérer les fragments pertinents — requête hostile → bloquée.

        ``query_check`` (défaut True) : la requête passe guard avant toute
        recherche — une injection de prompt ne doit ni être servie ni guidée.
        """
        query = _ensure_str(query)[:2_000]
        top_k = self.top_k if k is None else max(1, min(int(k), _TOP_K_MAX))
        if not query:
            return RetrievalResult(query, blocked=False, reason="empty query", stage="empty_query")
        if query_check:
            from . import guard as _guard
            verdict = _guard.check(query, "rag retrieval")
            if not verdict.allowed:
                layer = verdict.reasons[0].split(":")[0] if verdict.reasons else "guard"
                return RetrievalResult(query, blocked=True,
                                       reason=f"requête hostile (guard {layer})", stage="query_refused")
            if verdict.review:
                return RetrievalResult(query, blocked=True, reason="guard_review", stage="query_review")
        with self._lock:
            fragments, idf, tfidf = self._frags, self._idf, self._tfidf
        if not fragments:
            return RetrievalResult(query, blocked=False, reason="index vide", stage="empty_index")
        qtoks = _tokens(query)
        if not qtoks:
            return RetrievalResult(query, blocked=False, reason="requête sans tokens utiles", stage="no_match")
        qtf: Dict[str, float] = {}
        for t in qtoks:
            qtf[t] = qtf.get(t, 0.0) + 1.0
        qvec: Dict[str, float] = {}
        norm_sq = 0.0
        for t, c in qtf.items():
            if t not in idf:
                continue
            w = (1.0 + math.log(c)) * idf[t]
            qvec[t] = w
            norm_sq += w * w
        if norm_sq <= 0.0:
            return RetrievalResult(query, blocked=False, reason="aucun terme indexé dans la requête", stage="no_match")
        inv = 1.0 / math.sqrt(norm_sq)
        qvec = {t: w * inv for t, w in qvec.items()}
        terms = tuple(qvec.items())

        def scores_for_matches():
            for fid, fvec in tfidf.items():
                dot = 0.0
                get_weight = fvec.get
                for t, w in terms:
                    fw = get_weight(t)
                    if fw:
                        dot += w * fw
                if dot > 0.0:
                    yield dot, fid

        # Rank by the same (score, fragment_id) tuple as the former full sort,
        # but hold only the best top_k matches.
        frags, scores = [], []
        for sc, fid in heapq.nlargest(top_k, scores_for_matches()):
            frag = fragments[fid]
            ok, why = self._validate_fragment(frag.text, frag.source, query)
            if not ok:
                stage = "fragment_review" if why == "guard_review" else "fragment_refused"
                return RetrievalResult(query, blocked=True, reason=why, stage=stage)
            frags.append(replace(frag, verified=False))
            scores.append(round(sc, 4))
        return RetrievalResult(query, fragments=frags, scores=scores,
                               budget_chars=self.budget_chars,
                               stage="retrieved" if frags else "no_match")

    def build_context(self, query: str, k: Optional[int] = None) -> Tuple[Optional[str], RetrievalResult]:
        """Présenter les pistes incluses, sans prétendre vérifier leurs sources.

        Les fragments et scores du résultat correspondent au texte retourné.
        Un extrait incomplet est signalé, les candidats omis sont comptés.
        Son identifiant et son hash renvoient au fragment original indexé.
        """
        res = self.retrieve(query, k)
        if res.blocked or not res.fragments:
            return None, res
        from . import guard as _guard

        def header(i, frag, score, *, truncated=False):
            state = ", extrait_tronque=oui" if truncated else ""
            return (f"[{i}] (source={frag.source}, kind={frag.source_kind}, "
                    f"date={frag.ts_utc}, score={score}, preuve=non_verifiee{state})")

        lines: List[str] = []
        included: List[RagFragment] = []
        scores: List[float] = []
        used = 0
        for frag, score in zip(res.fragments, res.scores):
            line = f"{header(len(lines) + 1, frag, score)} {frag.text}"
            sep = int(bool(lines))
            if used + sep + len(line) > self.budget_chars:
                continue
            lines.append(line)
            included.append(frag)
            scores.append(score)
            used += sep + len(line)

        truncated = False
        if not lines:
            frag, score = res.fragments[0], res.scores[0]
            prefix = header(1, frag, score, truncated=True) + " "
            remaining = self.budget_chars - len(prefix)
            excerpt = frag.text[:remaining].rstrip() if remaining > 0 else ""
            if not excerpt:
                return None, RetrievalResult(
                    res.query, reason="budget insuffisant pour un extrait identifiable",
                    budget_chars=self.budget_chars, omitted_fragments=len(res.fragments),
                    stage="context_budget")
            included.append(replace(frag, text=excerpt, verified=False))
            scores.append(score)
            lines.append(prefix + excerpt)
            truncated = True

        context = "\n".join(lines)
        verdict = _guard.check(context, query)
        if not verdict.allowed:
            layer = verdict.reasons[0].split(":")[0] if verdict.reasons else "guard"
            return None, RetrievalResult(
                res.query, blocked=True, reason=f"contexte réinjecté refusé (guard {layer})",
                budget_chars=self.budget_chars, omitted_fragments=len(res.fragments),
                stage="context_refused")
        if verdict.review:
            return None, RetrievalResult(
                res.query, blocked=True, reason="guard_review", stage="context_review",
                budget_chars=self.budget_chars, omitted_fragments=len(res.fragments))
        return context, RetrievalResult(
            res.query, fragments=included, scores=scores, budget_chars=self.budget_chars,
            truncated=truncated, omitted_fragments=len(res.fragments) - len(included),
            stage="context_ready")

    # ------------------------------------------------------- intégrité
    def verify_integrity(self) -> Dict:
        """Contrôler le scellement et les filtres locaux, pas la fidélité des sources."""
        invalid = []
        for fid, frag in self._frags.items():
            ok, why = self._validate_fragment(frag.text, frag.source)
            if not ok:
                invalid.append(f"{fid}:{why}")
        # v10.9.15 (B9c) : vérifier le SCELLEMENT DU FICHIER DISQUE réel.
        file_seal = "no_file"
        try:
            blob = json.loads(Path(self.index_path).read_text(encoding="utf-8"))
            file_seal = ("seal_invalid" if not self._check_seal(blob.get("payload", {}),
                                                                blob.get("seal", "")) else "seal_ok")
        except FileNotFoundError:
            pass
        except Exception:
            file_seal = "unreadable"
        valid_fragments = len(self._frags) - len(invalid)
        if file_seal in ("seal_invalid", "unreadable"):
            invalid.insert(0, f"index_file:{file_seal}")
        return {
            "fragments": len(self._frags),
            "valid": valid_fragments,
            "invalid": invalid[:20],
            "sealed": self._secret is not None,
            "file_seal": file_seal,
        }

    def stats(self) -> Dict:
        by_kind: Dict[str, int] = {}
        for frag in self._frags.values():
            by_kind[frag.source_kind] = by_kind.get(frag.source_kind, 0) + 1
        return {
            "fragments": len(self._frags),
            "pending_review": len(self._held),
            "by_kind": by_kind,
            "max_fragments": self.max_fragments,
            "top_k": self.top_k,
            "budget_chars": self.budget_chars,
            "sealed": self._secret is not None,
            "index_path": self.index_path,
        }


# ---------------------------------------------------------------------------
# Fonctions module-level
# ---------------------------------------------------------------------------
_DEFAULT_INDEX: Optional[RagIndex] = None


def get_index(index_path: Optional[str] = None, secret: Optional[str] = None) -> RagIndex:
    global _DEFAULT_INDEX
    if index_path is None and secret is None and _DEFAULT_INDEX is not None:
        return _DEFAULT_INDEX
    index = RagIndex(index_path, secret)
    if index_path is None and secret is None:
        _DEFAULT_INDEX = index
    return index


def retrieve(query: str, k: Optional[int] = None) -> RetrievalResult:
    return get_index().retrieve(query, k)


def build_context(query: str, k: Optional[int] = None) -> Tuple[Optional[str], RetrievalResult]:
    return get_index().build_context(query, k)


def ingest(docs: List[Dict], source_kind: str = "doc", source: Optional[str] = None) -> Tuple[int, int, List[str]]:
    return get_index().ingest(docs, source_kind, source)


def rag_stats() -> Dict:
    return get_index().stats()

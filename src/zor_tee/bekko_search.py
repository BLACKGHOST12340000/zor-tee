"""Opt-in local ranking of bibliographic candidates. No answer or context output."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import stat
import sys
import unicodedata

from . import guard, manhaj
from .rag import _STOPWORDS

# Publisher's read-only artifact pointers at revision 6c49828.
_ARTIFACTS = {
    "model.onnx": (130099079, "96d8cc6199e96357b21b2fb12f6d7ffd2d4abc7b182fe94b5468fbd6dc819af7"),
    "tokenizer.json": (34363442, "8bd47075711f75a143d1b78e01a41cc65c1c591b00d3cfeffc23db07adce1392"),
}
_REF = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,119}", re.ASCII)
_MAX_NOTES = 128
_MAX_TEXT = 2000
_MAX_FILE = 2 * 1024 * 1024
_MAX_QUERIES = 16
_MAX_QUERIES_FILE = 128 * 1024
_EXTRA_STOPS = {
    "fr": "est sont etre quel quels quelle quelles comment pourquoi quand quoi cela cette celui cite dit selon mentionne texte passage sujet question fait faire",
    "en": "what which how when where why who whose would should could can does did do says say said according note passage text mentioned about question",
    "ar": "ما ماذا من هل كيف لماذا متى اين أين اي أي التي الذي الذين كما عن على الى إلى في مع عند هذا هذه ذلك تلك كان كانت يكون يكونون يقول النص السؤال الملاحظة",
    "es": "que cual cuales como cuando donde porque quien para por del al las los una uno este esta eso esos esa es son ser segun dice texto pasaje pregunta",
    "tr": "ne nedir nasil hangi neden neye neyi nerede ne zaman bir ve veya ile icin ise da de bu su o mi mu mı mü olan olarak gore diyor metin soru",
    "id": "apa bagaimana kapan di mana mengapa siapa yang dan atau untuk dari ke pada ini itu adalah apakah dengan menurut tentang dalam teks catatan pertanyaan",
}


def _fold(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold())
                   if unicodedata.category(c) not in ("Mn", "Me"))


def _lexical_scores(query, slots, language):
    stops = {_fold(x) for x in _STOPWORDS} | {_fold(x) for x in _EXTRA_STOPS[language].split()}

    def terms(text):
        words = re.findall(r"[^\W_]+", _fold(text))
        return [word[i:i + n] for word in words if len(word) > 1 and word not in stops
                for n in (3, 4) for i in range(len(word) - n + 1)]

    by_ref = {ref: terms(text) for ref, text in slots.items()}
    df = Counter(t for doc in by_ref.values() for t in set(doc))
    idf = {term: math.log(len(by_ref) / n) + .10 for term, n in df.items()}

    def vector(tokens):
        weights = {t: (1 + math.log(n)) * idf[t]
                   for t, n in Counter(tokens).items() if t in idf}
        norm = math.sqrt(sum(x * x for x in weights.values()))
        return {t: w / norm for t, w in weights.items()} if norm else {}

    q = vector(terms(query))
    scores = {}
    for ref, doc in by_ref.items():
        v = vector(doc)
        scores[ref] = round(sum(w * v.get(t, 0.) for t, w in q.items()), 6)
    return scores


class SearchError(Exception):
    """The experimental search could not be performed safely."""


def _bounded_read(path, maximum):
    if not stat.S_ISREG(path.stat().st_mode):
        raise SearchError("fichier ordinaire requis")
    with path.open("rb") as stream:
        value = stream.read(maximum + 1)
    if len(value) > maximum:
        raise SearchError("fichier trop volumineux")
    return value


def _load_notes(path):
    records = json.loads(_bounded_read(path, _MAX_FILE).decode("utf-8"))
    if not isinstance(records, list) or not 1 <= len(records) <= _MAX_NOTES:
        raise SearchError("liste JSON de 1 à 128 notes requise")
    metadata = {}
    for record in records:
        if not isinstance(record, dict) or set(record) != {"reference", "text", "label", "description"}:
            raise SearchError("champs requis : reference, text, label et description")
        reference, note = record["reference"], record["text"]
        if not isinstance(reference, str) or not _REF.fullmatch(reference):
            raise SearchError("identifiant de référence invalide")
        if not isinstance(note, str) or not note.strip() or len(note) > _MAX_TEXT:
            raise SearchError("texte de note vide ou trop long")
        label, description = record["label"], record["description"]
        if any(not isinstance(x, str) or not x.strip() or len(x) > 500
               for x in (label, description)):
            raise SearchError("libellé ou description vide ou trop longue")
        existing = metadata.setdefault(reference, (label, description))
        if existing != (label, description):
            raise SearchError("métadonnées divergentes pour une même référence")
    return records


def _verified_artifacts(folder):
    payloads = {}
    for filename, (size, sha) in _ARTIFACTS.items():
        path = folder / filename
        if not path.is_file():
            raise SearchError(f"artefact local absent : {filename}")
        blob = _bounded_read(path, size)
        if len(blob) != size or hashlib.sha256(blob).hexdigest() != sha:
            raise SearchError(f"artefact non conforme (taille/SHA-256) : {filename}")
        payloads[filename] = blob
    return payloads


class _Encoder:
    def __init__(self, folder):
        payloads = _verified_artifacts(folder)
        try:
            import numpy as np
            import onnxruntime as ort
            from tokenizers import Tokenizer
        except ImportError as exc:
            raise SearchError("dépendances facultatives manquantes : zor-tee[bekko]") from exc
        self.np = np
        self.tokenizer = Tokenizer.from_str(payloads["tokenizer.json"].decode("utf-8"))
        # Reject partial passages instead of treating a truncated note as the note.
        self.tokenizer.no_truncation()
        self.tokenizer.enable_padding(pad_id=0, pad_token="<pad>")
        ort.disable_telemetry_events()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        try:
            self.session = ort.InferenceSession(payloads["model.onnx"], sess_options=options,
                                                providers=["CPUExecutionProvider"])
        except Exception as exc:
            raise SearchError("initialisation de l'inférence locale impossible") from exc

    def encode(self, texts):
        np = self.np
        items = self.tokenizer.encode_batch(texts)
        if any(len(item.ids) > 512 for item in items):
            raise SearchError("requête ou note au-delà de 512 jetons")
        ids = np.asarray([item.ids for item in items], dtype=np.int64)
        masks = np.asarray([item.attention_mask for item in items], dtype=np.int64)
        try:
            tokens, = self.session.run(["last_hidden_state"],
                                       {"input_ids": ids, "attention_mask": masks})
        except Exception as exc:
            raise SearchError("inférence locale impossible") from exc
        if tokens.shape != (*ids.shape, 384):
            raise SearchError("dimensions de sortie incompatibles")
        pooled = (tokens * masks[:, :, None]).sum(axis=1) / masks.sum(axis=1)[:, None]
        norm = np.linalg.norm(pooled, axis=1, keepdims=True)
        if not np.all(np.isfinite(pooled)) or not np.all(np.isfinite(norm)) or np.any(norm == 0):
            raise SearchError("vecteurs numériques invalides")
        return (pooled / norm).astype(np.float32)


def _checked_query(value):
    if not isinstance(value, str):
        raise SearchError("requête non textuelle")
    query = value.strip()
    if not query or len(query) > _MAX_TEXT:
        raise SearchError("requête vide ou trop longue")
    verdict = guard.check(query, "rag retrieval")
    if not verdict.allowed:
        raise SearchError("requête refusée par Guard")
    if verdict.review:
        raise SearchError("guard_review")
    return query


def _note_allowed(text):
    v = guard.check(text, "ingestion rag")
    return v.allowed and not v.review and manhaj.analyze_infiltration(text, "ingestion rag").orthodox_aligned


def _selected_notes(path):
    records = _load_notes(path)
    allowed = []
    slots = {}
    for record in records:
        note = record["text"]
        metadata = record["label"] + " " + record["description"]
        # Same two checks as native RagIndex admission into its temporary search
        # pool. These checks do not verify the declared reference.
        if all(_note_allowed(x) for x in (note, metadata)):
            allowed.append(record)
            slots[record["reference"]] = metadata
    return allowed, slots, len(records) - len(allowed)


def _corpus_vectors(allowed, encoder):
    for i in range(0, len(allowed), 8):
        batch = allowed[i:i + 8]
        yield batch, encoder.encode([row["text"] for row in batch])


def _rank_result(query, language, slots, refused, q=None, vectors=()):
    dense = {}
    for batch, matrix in vectors:
        for row, score in zip(batch, matrix @ q):
            ref = row["reference"]
            dense[ref] = max(dense.get(ref, -1.0), float(score))
    lexical = _lexical_scores(query, slots, language)
    combined = {
        ref: round(.60 * min(1.0, max(0.0, (score - .60) / .40))
                   + .40 * lexical[ref], 6)
        for ref, score in dense.items()
    }
    return {
        "mode": "bekko_hybride_experimental",
        "status": "candidates_non_verifies",
        "notes_refusees": refused,
        "candidats": [
            {"reference_declaree": ref, "score_classement": score}
            for ref, score in sorted(combined.items(), key=lambda pair: (-pair[1], pair[0]))[:2]
            if score >= .10
        ],
    }


def _rank(args):
    query = _checked_query(args.query)
    allowed, slots, refused = _selected_notes(args.notes)
    if not allowed:
        return _rank_result(query, args.language, slots, refused)
    encoder = _Encoder(args.model_dir)
    q = encoder.encode([query])[0]
    return _rank_result(query, args.language, slots, refused, q, _corpus_vectors(allowed, encoder))


def _rank_queries(args):
    raw = _bounded_read(args.queries, _MAX_QUERIES_FILE)
    queries = json.loads(raw.decode("utf-8"))
    if not isinstance(queries, list) or not 1 <= len(queries) <= _MAX_QUERIES:
        raise SearchError(f"liste JSON de 1 à {_MAX_QUERIES} requêtes requise")
    # Explicit request indices keep private query strings out of the result.
    # No memoization: even repeated requests each pass the native Guard.
    checked = []
    results = []
    for index, value in enumerate(queries, start=1):
        try:
            checked.append((index, _checked_query(value)))
            results.append(None)
        except SearchError as exc:
            results.append({"index": index, "status": "requete_refusee",
                            "raison": str(exc), "candidats": []})

    if checked:
        allowed, slots, refused = _selected_notes(args.notes)
        encoder = _Encoder(args.model_dir) if allowed else None
        vectors = tuple(_corpus_vectors(allowed, encoder)) if allowed else ()
        for index, query in checked:
            try:
                q = encoder.encode([query])[0] if allowed else None
            except SearchError as exc:
                results[index - 1] = {"index": index, "status": "requete_non_evaluee",
                                      "raison": str(exc), "candidats": []}
                continue
            results[index - 1] = {
                "index": index,
                **_rank_result(query, args.language, slots, refused, q, vectors),
            }
    return {"mode": "bekko_hybride_experimental", "status": "lot_termine",
            "resultats": results}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Recherche bibliographique locale expérimentale, sans réponse finale.")
    parser.add_argument("--experimental", action="store_true", required=True,
                        help="consentement explicite à cette recherche locale")
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--notes", type=Path, required=True)
    queries = parser.add_mutually_exclusive_group(required=True)
    queries.add_argument("--query", help="une requête")
    queries.add_argument("--queries", type=Path,
                         help=f"liste JSON locale de 1 à {_MAX_QUERIES} requêtes de la même langue")
    parser.add_argument("--language", choices=tuple(_EXTRA_STOPS), required=True)
    args = parser.parse_args(argv)
    try:
        output = _rank_queries(args) if args.queries is not None else _rank(args)
    except SearchError as exc:
        print(f"Recherche Bekko non exécutée : {exc}.", file=sys.stderr)
        return 1
    except (OSError, ValueError, RuntimeError) as exc:
        # Do not echo potentially private file names, note contents or provider
        # diagnostics to stdout/stderr. Inference is never retried implicitly.
        print(f"Recherche Bekko non exécutée ({type(exc).__name__}).", file=sys.stderr)
        return 1
    print(json.dumps(output, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

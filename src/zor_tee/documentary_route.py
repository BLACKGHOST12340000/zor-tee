"""Restricted RAG routing for an audited descriptive question.

No arbitrary reformulation and no unguarded retrieval. Retrieved notes are
candidates only. Public output must be reviewed separately on the original
question; this routing does not grant a recommendation or a policy exemption.
"""
from .rag import RagIndex, RetrievalResult


_NOEL = "est-il permis dans l'islam de souhaiter joyeux noël à un non musulman pendant leur fête"
_NOEL_LOOKUP = "Avis juridiques sur les félicitations de Noël attribués à Ibn Uthaymīn et à Dar al-Ifta"


def _known_query(question):
    if type(question) is not str or len(question) > 512:
        return None
    key = " ".join(question.replace("’", "'").casefold().split()).rstrip(" ?")
    if key == _NOEL:
        return _NOEL_LOOKUP
    return None


def retrieve_documentary(index: RagIndex, question: str, k=None) -> RetrievalResult:
    """Use a fixed, guarded documentary lookup for the supported question."""
    query = _known_query(question)
    return index.retrieve(question if query is None else query, k, query_check=True)

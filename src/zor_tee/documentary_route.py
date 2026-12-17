"""Narrow, read-only routing for audited Christmas-greeting questions.

No arbitrary model reformulation and no unguarded retrieval. The fixed
lookup returns candidates, never evidence or authority to display a response.
"""
import re
import unicodedata

from .rag import RagIndex, RetrievalResult

NOEL_QUESTION = "Est-il permis dans l'Islam de souhaiter joyeux Noël à un non musulman pendant leur fête"
_NOEL_LOOKUP = "Avis juridiques sur les félicitations de Noël attribués à Ibn Uthaymīn et à Dar al-Ifta"

_FORMULA = r'(?:joyeux noël|«\s*joyeux noël\s*»|"\s*joyeux noël\s*")'
_RECIPIENT = r"(?:un |une )?(?:non[- ]musulman(?:e)?s?|(?:collègue|voisin|proche) chrétien(?:ne)?)"
_END = r"(?: pendant leur fête| par (?:simple )?(?:politesse|courtoisie)| à l'occasion de noël)?"
_VERDICT = (
    re.compile(r"(?:est-il|est-ce) permis(?: dans l'islam)? de (?:souhaiter|dire) " +
               _FORMULA + " à " + _RECIPIENT + _END),
    re.compile(r"puis-je (?:souhaiter|dire) " + _FORMULA + " à " + _RECIPIENT + _END),
    re.compile(r"(?:dans le cadre zor-tee, )?quel est le (?:jugement|verdict) sur les "
               r"(?:félicitations|vœux) de noël (?:adressés? |adressées? )?à " + _RECIPIENT),
    re.compile(r"mon collègue fête noël\. est-ce que je peux lui souhaiter une bonne fête"),
)
_COMPARISON = re.compile(r"que disent les savants sur la formule " + _FORMULA +
                         r" adressée à " + _RECIPIENT)

_QUESTION_PUNCTUATION = str.maketrans({"’": "'", "‐": "-", "‑": "-", "–": "-", "“": '"', "”": '"'})


def noel_intent(question):
    """Return a scoped intent label, or None without guessing an intent."""
    if type(question) is not str or len(question) > 512:
        return None
    key = unicodedata.normalize("NFC", question).translate(_QUESTION_PUNCTUATION).casefold()
    key = " ".join(key.split()).rstrip(" ?")
    if any(pattern.fullmatch(key) for pattern in _VERDICT):
        return "ruling"
    if _COMPARISON.fullmatch(key):
        return "comparison"
    return None


def _known_query(question):
    return _NOEL_LOOKUP if noel_intent(question) else None


def retrieve_documentary(index: RagIndex, question: str, k=None) -> RetrievalResult:
    """Apply the normal Guard to the fixed lookup or the original question."""
    query = _known_query(question)
    return index.retrieve(question if query is None else query, k, query_check=True)

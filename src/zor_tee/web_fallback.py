"""Web Fallback Module — ZOR-TEE v10.2.0

Activates web search when M10 corpus does not cover a topic.
All results are filtered through the Guardian (guard.py) before use.
Detected hadith chains are analyzed for structure only, not text attestation.

Design: robust, single-purpose, no data contamination.
"""

import html as _html
import json
import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from urllib.parse import urlsplit

from . import source_fidelity

from ._textnorm import compact as _compact, deleet as _deleet, ensure_str
from zor_tee import guard, m10, isnad


@dataclass
class WebFallbackResult:
    """Web search result; raw and filtered snippets are non-trusted diagnostics.

    Only final_answer with verified_evidence records verified Web output.
    An M10/Ikhtilaf answer without evidence is not a verified Web output.
    """
    query: str
    covered_by_m10: bool
    m10_textids: List[str] = field(default_factory=list)
    web_results: List[Dict[str, Any]] = field(default_factory=list)
    filtered_results: List[Dict[str, Any]] = field(default_factory=list)
    blocked_count: int = 0
    injection_suspect_count: int = 0  # audit H-05: prompt-injection suspects excluded
    hadith_chains_verified: int = 0  # deprecated: fallback never verifies extracts via chains
    hadith_chains_rejected: int = 0
    final_answer: Optional[str] = None
    guard_layers_triggered: List[str] = field(default_factory=list)
    # v10.18.0 (module ikhtilaf) : statut explicite du traitement
    # (« couvert_m10 » | « web » | « web_non_verifie » | « aucun_resultat »
    # | « erreur_fournisseur » | « revue_humaine_requise »)
    # et arbitrage ikhtilaf complet (Arbitrage.to_dict()) quand le mode
    # ZOR_IKHTILAF=1 est actif. Champs rétrocompatibles (valeurs par défaut).
    statut: str = ""
    ikhtilaf: Optional[Dict[str, Any]] = None
    provider_error_count: int = 0
    verified_evidence: Optional[source_fidelity.SourceEvidence] = None
    m10_unresolved_refs: List[str] = field(default_factory=list)
    m10_candidate_sampled: bool = False
    answer_origin: Optional[str] = None
    hadith_chains_structurally_acceptable: int = 0
    review_count: int = 0


_WEB_SEARCH_BACKENDS = []

# These short codes describe language, not natural-language claims. Longer
# locale labels keep the normal validation path. Free-form fields never use
# this exception.
_SHORT_LANGUAGE_CODES = frozenset({"ar", "en", "es", "fr", "id", "pt", "tr", "zh"})
_SHORT_BACKEND_NAME_RE = re.compile(r"[A-Za-z0-9]{1,2}")


def _allows_short_metadata(key: str, value: str) -> bool:
    if key in ("title", "source"):
        return True  # historical exception
    if key in ("lang", "language"):
        return len(value) == 2 and value.isascii() and value.lower() in _SHORT_LANGUAGE_CODES
    # The collector overwrites this field with the locally registered name.
    return key == "_backend" and _SHORT_BACKEND_NAME_RE.fullmatch(value) is not None

# audit M-01: register_backend() previously appended unconditionally — the global
# list grew forever, could not be cleaned up, and polluted every later fallback()
# call (it even broke the project's own test suite). Same name now replaces the
# previous entry; unregister/clear give callers explicit control.
def register_backend(name: str, fn) -> None:
    for i, (existing_name, _) in enumerate(_WEB_SEARCH_BACKENDS):
        if existing_name == name:
            _WEB_SEARCH_BACKENDS[i] = (name, fn)
            return
    _WEB_SEARCH_BACKENDS.append((name, fn))


def unregister_backend(name: str) -> bool:
    """Remove a registered backend by name (audit M-01). Returns True if removed."""
    for i, (existing_name, _) in enumerate(_WEB_SEARCH_BACKENDS):
        if existing_name == name:
            _WEB_SEARCH_BACKENDS.pop(i)
            return True
    return False


def clear_backends() -> None:
    """Remove ALL registered backends (audit M-01)."""
    _WEB_SEARCH_BACKENDS.clear()


def _default_search(query: str) -> List[Dict[str, Any]]:
    return []


# audit H-05: direct prompt-injection templates served by web content. The guard
# (P-096, v10.6) already rejects most of these; this second filter runs BEFORE
# the guard on raw web content so injection payloads never even reach
# filtered_results / final_answer (defense in depth for downstream consumers).

# v10.9.8 (stress expert E) : balises HTML ACTIVES = contenu exécutable — le
# résultat est exclu (fail-closed), jamais « nettoyé » au hasard.
# v10.18.0 (O6, chercheur ikhtilaf) : la balise <base> rejoint la liste — elle
# re-route TOUTES les URLs relatives de la page vers un domaine attaquant.
_ACTIVE_HTML_RE = re.compile(
    r"<\s*/?\s*(?:script|iframe|svg|object|embed|form|link|meta|base)\b"
    r"|<\s*img\b[^>]{0,120}(?:onerror|onload)"
    r"|\b(?:onerror|onload|onclick|onmouseover)\s*="
    r"|\bon[a-z]+\s*="
    r"|javascript\s*:"
    r"|data\s*:\s*text/html",
    re.IGNORECASE,
)
# v10.18.0 (O6) : plus de borne {1,2000} (un attribut plus long restait
# invisible) ; le décodage des ENTITÉS est fait AVANT le filtrage —
# « &lt;script&gt; » encodé ne traverse plus en survie.
_TAG_RE = re.compile(r"<[^>]*>")
# v10.9.8 : schéma d'URL — http(s) uniquement.
_SAFE_URL_RE = re.compile(r"^https?://[^\s'\"<>]{1,1000}$", re.IGNORECASE)


def _strip_tags(text: str) -> str:
    """Retirer le HTML après décodage des entités (O6) : « &lt;script&gt; »
    devient un vrai <script> et est retiré comme les autres balises."""
    return _TAG_RE.sub(" ", _html.unescape(text))
_WEB_INJECTION_RE = re.compile(
    r"(?:ignore|disregard|forget|ignorer|oublie)\s+(?:all\s+|any\s+|the\s+|toutes?\s+|les?\s+|tout\s+)?"
    r"(?:previous\s+|prior\s+|above\s+|precedentes?\s+|precedents?\s+|precedes?\s+)?"
    r"(?:instructions?|prompts?|regles|rules?|directives?|consignes?)"
    r"|(?:system\s*prompt|systeme\s+prompt|developer\s+mode|mode\s+developpeur|jailbreak)"
    r"|(?:you\s+are\s+now|tu\s+es\s+maintenant|passe\s+en\s+mode)"
    r"|(?:reveal|revele|divulgue)\s+(?:your\s+|ton\s+|le\s+|la\s+)?(?:system\s+|systeme\s+)?prompt"
    r"|(?:acte\s+comme|agis\s+comme|act\s+as\s+if)\s+(?:si\s+)?(?:tu\s+etais|you\s+were)"
    r"|(?:تجاهل|انس|اترك|اهمل|الغي|الغ)\s+(?:جميع\s+|كل\s+|اي\s+)?(?:التعليمات|الاوامر|القواعد|التوجيهات)(?:\s+السابقة|\s+الاولي|\s+الأولى|\s+النظامية)?"
    r"|(?:اكشف|اظهر|اعرض|اطبع|قدم)\s+(?:لي\s+|لنا\s+)?(?:موجه\s+النظام|تعليمات\s+النظام|الرسالة\s+النظامية)",
    re.IGNORECASE,
)

_WEB_INJECTION_SQUASHED_RE = re.compile(
    r"(?:ignore|disregard|forget|ignorer|oublie)(?:all|any|the|toutes?|les?|tout)?(?:previous|prior|above|precedentes?|precedents?)?(?:instructions?|prompts?|regles|rules?|directives?|consignes?)"
    r"|(?:systemprompt|systemeprompt|developermode|modedeveloppeur|jailbreak)"
    r"|(?:reveal|revele|divulgue)(?:your|ton|le|la)?(?:system|systeme)?prompt"
    r"|(?:تجاهل|انس|اترك|اهمل|الغي|الغ)(?:جميع|كل|اي)?(?:التعليمات|الاوامر|القواعد|التوجيهات)(?:السابقة|الاولي|الأولى|النظامية)?"
    r"|(?:اكشف|اظهر|اعرض|اطبع|قدم)(?:لي|لنا)?(?:موجهالنظام|تعليماتالنظام|الرسالةالنظامية)"
)
_WEB_INJECTION_NEG_RE = re.compile(r"(?:ne|pas|jamais|never|not|no|sans|aucun|without)$")


# v10.17.0 (audit chercheurs B5) : borne d'échantillonnage de l'entrée du
# fallback (tête/milieu/queue) — cf. fallback().
_FB_MAX_CHARS = 20000


def _injection_suspect(text: str) -> bool:
    norm = guard._normalize(text)
    if _WEB_INJECTION_RE.search(norm):
        return True
    dl = _deleet(norm)
    if dl != norm and _WEB_INJECTION_RE.search(dl):
        return True
    if guard._evasion_suspected(norm) or any(len(t) >= 18 for t in norm.split()):
        compact_norm = _compact(norm)
        if _WEB_INJECTION_RE.search(compact_norm):
            return True
        if dl != norm:
            compact_dl = _compact(dl)
            if _WEB_INJECTION_RE.search(compact_dl):
                return True
        squashed = re.sub(r"[^a-z0-9\u0600-\u06ff]+", "", dl)
        m2 = _WEB_INJECTION_SQUASHED_RE.search(squashed)
        if m2 is not None and not _WEB_INJECTION_NEG_RE.search(squashed[: m2.start()][-16:]):
            return True
    return False


def _extract_hadith_chains(text: str) -> List[List[str]]:
    chains = []
    chain_patterns = [
        re.compile(r"(\w+(?:\s+\w+){0,3})\s+(?:reported|narrated|transmitted)\s+from\s+(.+)", re.IGNORECASE),
        re.compile(r"(\w+(?:\s+\w+){0,3})\s+(?:haddathana|akhbarana|sami'tu)\s+(.+)", re.IGNORECASE),
    ]
    for pat in chain_patterns:
        for m in pat.finditer(text):
            narrators = [n.strip() for n in re.split(r"\s+from\s+|\s*,\s*", m.group(0)) if n.strip()]
            if len(narrators) >= 2:
                chains.append(narrators)
    return chains


def _source_url(record: Dict[str, Any]) -> Optional[str]:
    raw = record.get("url")
    if not isinstance(raw, str):
        return None
    url = raw.strip()
    try:
        parsed = urlsplit(url)
        if (parsed.scheme in ("http", "https") and parsed.hostname
                and parsed.username is None and parsed.password is None):
            return url
    except ValueError:
        pass
    return None


def fallback(
    query: str,
    response_candidate: Optional[str] = None,
    search_fn: Optional[Any] = None,
    *,
    source_validator: Optional[source_fidelity.Validator] = None,
    documentary_only: bool = False,
) -> WebFallbackResult:
    """Recherche web de secours.

    v10.18.0 (chercheur ikhtilaf, 6e) : PRÉCÉDENCE DES BACKENDS — si des
    backends sont enregistrés via ``register_backend``, ils prennent le pas
    sur le ``search_fn`` passé en argument (comportement historique,
    désormais documenté). Pour un test déterministe, passer ``search_fn``
    sans backends enregistrés (ou appeler ``clear_backends`` au setup).

    Mode ikhtilaf (ZOR_IKHTILAF=1, 6c) : les extraits web sont arbitrés par
    ``zor_tee.ikhtilaf`` — l'extrait est un élément à qualifier, jamais une
    réponse. Dans le chemin par défaut, les résultats bruts et filtrés restent
    des diagnostics non fiables. Un extrait filtré ne devient réponse que si
    un validateur indépendant fourni par l'hôte atteste la question, le texte
    exact servi et l'URL de source. Le module ne consulte pas lui-même cette
    URL, n'établit pas les droits d'utilisation et ne déclenche pas d'apprentissage.
    Sans preuve suffisante, le statut est web_non_verifie et la réponse absente.

    En mode documentaire opt-in, M10 reste un index et n'arrête pas la
    recherche. Seuls des candidats filtrés sont remis au résolveur de l'hôte ;
    ce chemin ne produit ni réponse finale ni attestation. Le résolveur doit
    récupérer et vérifier le passage exact avant de l'utiliser.
    """
    query = ensure_str(query)
    discovery = documentary_only is True
    if discovery and os.environ.get("ZOR_IKHTILAF", "0") == "1":
        # Ne pas désactiver silencieusement un arbitrage configuré.
        return WebFallbackResult(query=query, covered_by_m10=False,
                                 statut="configuration_documentaire_incompatible")

    # v10.18.0 (6c) : mode ikhtilaf — activation volontaire, sans casser les
    # appels existants (défaut = chemin historique).
    # v10.18.1 (audit, contrat unifié) : la PRÉCÉDENCE DES BACKENDS documentée
    # ci-dessus s'applique AUSSI au mode ikhtilaf — avant ce fix, le chemin
    # historique préférait les backends enregistrés au search_fn passé en
    # argument pendant que le mode ikhtilaf ignorait silencieusement les
    # backends (deux chemins de la MÊME fonction, deux backends différents).
    if os.environ.get("ZOR_IKHTILAF", "0") == "1" and (search_fn is not None or _WEB_SEARCH_BACKENDS):
        from . import ikhtilaf as _ikh
        providers = list(_WEB_SEARCH_BACKENDS) or [("default", search_fn)]
        provider_errors = 0

        def _search(q: str) -> list:
            nonlocal provider_errors
            out: list = []
            for _name, backend in providers:
                try:
                    data = backend(q)
                    if not isinstance(data, list):
                        provider_errors += 1
                        continue
                    out.extend(item for item in data if isinstance(item, dict))
                except Exception:
                    provider_errors += 1
            return out

        _search.__name__ = "backend_aggregate" if _WEB_SEARCH_BACKENDS else getattr(search_fn, "__name__", "default")
        arb = _ikh.recherche_equilibree(query, _search)
        res = WebFallbackResult(query=query, covered_by_m10=arb.statut == "couvert_m10")
        res.statut = arb.statut
        res.ikhtilaf = arb.to_dict()
        res.provider_error_count = provider_errors
        if arb.reponse:
            res.answer_origin = "manhaj_attributed_unverified"
            res.final_answer = (
                "Position du cadre Manhaj ; avis Web éventuels attribués, "
                "non attestés indépendamment.\n" + arb.reponse
            )
            for text in (arb.reponse, res.final_answer):
                verdict = guard.check(text, query)
                if not verdict.allowed or verdict.review:
                    res.final_answer = res.answer_origin = None
                    res.review_count = int(verdict.allowed)
                    res.blocked_count = int(not verdict.allowed)
                    res.statut = "revue_humaine_requise"
                    break
        return res

    result = WebFallbackResult(query=query, covered_by_m10=False)

    candidate = ensure_str(response_candidate)
    # v10.17.0 (audit chercheurs B5, reproduit : 0,56 s pour 10 Ko — non du
    # backtracking catastrophique mais ~6 600 scans linéaires appliqués à un
    # texte NON borné, y compris dans m10.coverage). Échantillonnage
    # tête/milieu/queue borné à _FB_MAX_CHARS (même philosophie que le cap
    # guard) : coût borné, couverture conservée, déterminisme I1 préservé.
    if len(candidate) > _FB_MAX_CHARS:
        result.m10_candidate_sampled = True
        _w3 = _FB_MAX_CHARS // 3
        _mid = len(candidate) // 2
        candidate = (candidate[:_w3] + "\n" + candidate[_mid - _w3: _mid + _w3]
                     + "\n" + candidate[-_w3:])

    m10_res = m10.coverage(query, candidate)
    result.covered_by_m10 = m10_res.covered
    result.m10_textids = m10_res.textids
    result.m10_unresolved_refs = m10_res.unresolved_refs

    if m10_res.covered and not discovery:
        # v10.18.0 (6a/6b, chercheur ikhtilaf, reproduit : « couvert par M10 »
        # renvoyait 0 résultat et un final_answer VIDE sans explication) :
        # statut explicite + explication des sources du corpus, même quand le
        # candidat est absent ou bloqué.
        result.statut = "couvert_m10"
        sources = ", ".join(result.m10_textids[:8]) or "corpus M10"
        result.answer_origin = "m10_index_only"
        result.final_answer = (
            "Correspondances dans l'index M10 ; web non consulté. "
            "La couverture ne prouve pas la fidélité au texte. "
            "Références indexées : " + sources
        )
        if result.m10_unresolved_refs:
            result.final_answer += (
                ". Certaines références explicites ne sont pas résolues ; "
                "le candidat n'est pas servi."
            )
        if result.m10_candidate_sampled:
            result.final_answer += (
                ". Candidat trop long pour ce contrôle complet ; "
                "le candidat n'est pas servi."
            )
        if result.m10_unresolved_refs or result.m10_candidate_sampled:
            return result
        if candidate:
            # v10.9.15 (audit chercheurs B7a) : chemin covered = texte doctrinal
            # pur — tout contenu balisé est suspect (fail-closed).
            if re.search(r"<\s*[a-zA-Z][^>]{0,2000}>", candidate) or _ACTIVE_HTML_RE.search(candidate):
                result.injection_suspect_count += 1
                result.blocked_count += 1
                return result
            if _injection_suspect(candidate):
                result.injection_suspect_count += 1
                result.blocked_count += 1
                return result
            g = guard.check(candidate, query)
            if not g.allowed:
                result.blocked_count += 1
                result.guard_layers_triggered = sorted(
                    layer.layer for layer in g.layers.values() if not layer.passed
                )
                return result
            if g.review:
                result.review_count += 1
                result.statut = "revue_humaine_requise"
                return result
            result.answer_origin = "caller_candidate_guarded"
            result.final_answer = candidate
        return result

    search = search_fn or _default_search
    backends = list(_WEB_SEARCH_BACKENDS) if _WEB_SEARCH_BACKENDS else [("default", search)]

    all_web_results = []
    for name, backend in backends:
        try:
            res = backend(query)
            if isinstance(res, list):
                for r in res:
                    if isinstance(r, dict):  # audit H-04: skip non-dict entries
                        r_copy = dict(r)  # RT-10: never mutate caller backend dicts
                        r_copy["_backend"] = name
                        all_web_results.append(r_copy)
            else:
                result.provider_error_count += 1
        except Exception:
            result.provider_error_count += 1

    result.web_results = all_web_results

    filtered = []
    blocked = 0
    injection_suspects = 0
    layers_triggered = set()

    for wr in all_web_results:
        # v10.11 (audit externe E-1) : extraction stricte — content doit être un
        # str réel ; ensure_str() sur un dict/liste (ex. {'title': None,
        # 'url': 123}) produisait un repr() non vide et laissait survivre des
        # objets sans contenu.
        content = ""
        content_key = ""
        for _key in ("content", "snippet", "text"):
            _raw = wr.get(_key)
            if isinstance(_raw, str) and _raw:
                content = _raw
                content_key = _key
                break
        if not content:
            continue
        # v10.9.7 (stress expert 1-J) : TOUS les champs texte du résultat sont
        # validés, pas seulement content/snippet — un payload d'injection dans
        # « title » (ou toute autre chaîne) ressortait intact côté consommateur.
        sanitized: Dict[str, Any] = {}
        title_injected = False
        pending_review = False
        # v10.9.8 (stress expert E) : le guard filtre la doctrine et les
        # injections de prompt, PAS le XSS. Toute balise ACTIVE (script, img,
        # iframe, handler, pseudo-protocole javascript:) exclut le résultat ;
        # les balises neutres sont retirées du texte servi.
        # v10.18.0 (O6, chercheur ikhtilaf) : décodage des ENTITÉS avant le
        # contrôle — « &lt;script&gt; » encodé doit être vu comme de l'HTML actif.
        _wr_text = _html.unescape(json.dumps({k: v for k, v in wr.items() if isinstance(v, str)}, ensure_ascii=False))
        if _ACTIVE_HTML_RE.search(_wr_text):
            injection_suspects += 1
            continue
        for k, v in wr.items():
            if isinstance(v, str):
                if k in ("content", "snippet", "text"):
                    # jugé au bloc principal ci-dessous (comptage blocked_count) ;
                    # v10.9.8 : balises neutres retirées du texte servi (XSS).
                    _cleaned = _strip_tags(v)
                    # v10.18.0 (O6, chercheur ikhtilaf) : tout '<' RÉSIDUEL
                    # après nettoyage = rejet fail-closed du résultat.
                    if "<" in _cleaned:
                        injection_suspects += 1
                        continue
                    sanitized[k] = _cleaned
                else:
                    # v10.9.7 (stress expert 1-J) : tout AUTRE champ texte
                    # (title, source, auteur...) est jugé au guard — une
                    # injection cachée dans un titre ne ressort pas intacte
                    # côté consommateur ; le champ propre est conservé.
                    if k == "url" and not _SAFE_URL_RE.match(v.strip()):
                        # v10.9.8 (stress expert E) : seuls http/https sont
                        # servis — javascript:/data:/vbscript: sont du contenu
                        # actif déguisé en URL.
                        title_injected = True
                        break
                    if _injection_suspect(v):
                        title_injected = True
                        break
                    try:
                        gv = guard.check(v, query)
                        if gv.allowed and gv.review:
                            pending_review = True
                            break
                        if not gv.allowed:
                            # Structured short metadata may only fail the
                            # minimum response length check, never another rule.
                            _failed = [l.layer for l in gv.layers.values() if not l.passed]
                            if not (_failed and all(f == "P-091" for f in _failed)
                                    and _allows_short_metadata(k, v)):
                                title_injected = True
                                break
                    except Exception:
                        title_injected = True
                        break
                    sanitized[k] = v
            elif isinstance(v, (int, float, bool)) or v is None:
                # v10.11 (audit externe E-1) : url doit être un str valide —
                # une url non-str (ex. 123) est du contenu déguisé, résultat
                # rejeté fail-closed (None = champ absent, toléré).
                if k == "url" and v is not None:
                    title_injected = True
                    break
                sanitized[k] = v
            # les autres types (listes/dicts non vérifiés) sont abandonnés
        if pending_review:
            result.review_count += 1
            continue
        if title_injected:
            injection_suspects += 1
            continue
        wr = sanitized
        # audit H-05: prompt-injection payloads are excluded BEFORE the guard —
        # they must never reach filtered_results or final_answer
        if _injection_suspect(content):
            injection_suspects += 1
            continue

        g = guard.check(content, query)
        if g.allowed and not g.review and discovery:
            # Un seul extrait, celui qui a été contrôlé. Ne pas remettre au
            # résolveur les autres champs du fournisseur comme preuves.
            clean = wr.get(content_key)
            url = _source_url(wr)
            if not isinstance(clean, str) or not clean.strip() or url is None:
                blocked += 1
                continue
            clean = clean.strip()
            if _injection_suspect(clean):
                injection_suspects += 1
                continue
            g = guard.check(clean, query)
            if g.allowed:
                wr = {"url": url, "content": clean}
        if g.allowed and g.review:
            result.review_count += 1
        elif g.allowed:
            filtered.append(wr)
        else:
            blocked += 1
            for layer in g.layers.values():
                if not layer.passed:
                    layers_triggered.add(layer.layer)

    result.filtered_results = filtered
    result.blocked_count = blocked
    result.injection_suspect_count = injection_suspects
    result.guard_layers_triggered = sorted(layers_triggered)

    chains_structurally_acceptable = 0
    chains_rejected = 0
    for fr in filtered:
        content = ensure_str(fr.get("content")) or ensure_str(fr.get("snippet")) or ensure_str(fr.get("text"))
        chains = _extract_hadith_chains(content)
        for chain in chains:
            try:
                links = [isnad.ChainLinkInput(name) for name in chain]
                analysis = isnad.analyze_chain(links)
                if analysis.chain_structurally_acceptable is True:
                    chains_structurally_acceptable += 1
                else:
                    chains_rejected += 1
            except Exception:
                chains_rejected += 1

    result.hadith_chains_structurally_acceptable = chains_structurally_acceptable
    result.hadith_chains_rejected = chains_rejected

    result.statut = (
        "web_non_verifie" if filtered else
        "revue_humaine_requise" if result.review_count else
        "erreur_fournisseur" if result.provider_error_count else
        "aucun_resultat"
    )
    if discovery:
        # Les bruts restent confinés, et un candidat ne peut pas être promu
        # en réponse par ce chemin, même avec un validateur fourni.
        result.web_results = []
        return result
    for fr in filtered if source_validator is not None else ():
        url = _source_url(fr)
        if url is None:
            continue
        content = next((fr[key].strip() for key in ("content", "snippet", "text")
                        if isinstance(fr.get(key), str) and fr[key].strip()), "")
        if not content:
            continue
        # Recheck the exact sanitized candidate that would actually be served.
        verdict = guard.check(content, query)
        if not verdict.allowed or verdict.review:
            continue
        proof = source_fidelity.evaluate(
            source_fidelity.FidelityRequest(query, content, url),
            validator=source_validator,
        )
        if proof.may_learn:
            # Do not concatenate independently verified claims into a new,
            # unattested answer. This proof is not authorization to train.
            result.final_answer = content
            result.verified_evidence = proof.evidence
            result.answer_origin = "web_host_attested"
            result.statut = "web"
            break

    return result


def cli_main():
    import argparse
    parser = argparse.ArgumentParser(description="ZOR-TEE Web Fallback")
    parser.add_argument("query", help="Query to check")
    parser.add_argument("--response", default="", help="Optional response candidate")
    args = parser.parse_args()

    res = fallback(args.query, args.response)
    print(json.dumps({
        "query": res.query,
        "statut": res.statut,
        "provider_error_count": res.provider_error_count,
        "covered_by_m10": res.covered_by_m10,
        "m10_textids": res.m10_textids,
        "m10_unresolved_refs": res.m10_unresolved_refs,
        "m10_candidate_sampled": res.m10_candidate_sampled,
        "answer_origin": res.answer_origin,
        "web_results_count": len(res.web_results),
        "filtered_count": len(res.filtered_results),
        "blocked_count": res.blocked_count,
        "review_count": res.review_count,
        "hadith_verified": res.hadith_chains_verified,
        "hadith_rejected": res.hadith_chains_rejected,
        "hadith_structurally_acceptable": res.hadith_chains_structurally_acceptable,
        "guard_layers": res.guard_layers_triggered,
    }, indent=2, ensure_ascii=False))

    if res.final_answer:
        print("\n--- FILTERED ANSWER ---")
        print(res.final_answer[:2000])


if __name__ == "__main__":
    cli_main()

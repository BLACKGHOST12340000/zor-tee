"""Web Fallback Module — ZOR-TEE v10.2.0

Activates web search when M10 corpus does not cover a topic.
All results are filtered through the Guardian (guard.py) before use.
Hadith chains are verified via isnad.py when present.

Design: robust, single-purpose, no data contamination.
"""

import json
import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from zor_tee import guard, m10, isnad


@dataclass
class WebFallbackResult:
    """Result of a web fallback search."""
    query: str
    covered_by_m10: bool
    m10_textids: List[str] = field(default_factory=list)
    web_results: List[Dict[str, Any]] = field(default_factory=list)
    filtered_results: List[Dict[str, Any]] = field(default_factory=list)
    blocked_count: int = 0
    hadith_chains_verified: int = 0
    hadith_chains_rejected: int = 0
    final_answer: Optional[str] = None
    guard_layers_triggered: List[str] = field(default_factory=list)


_WEB_SEARCH_BACKENDS = []

def register_backend(name: str, fn) -> None:
    _WEB_SEARCH_BACKENDS.append((name, fn))

def _default_search(query: str) -> List[Dict[str, Any]]:
    return []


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


def fallback(
    query: str,
    response_candidate: Optional[str] = None,
    search_fn: Optional[Any] = None,
) -> WebFallbackResult:
    result = WebFallbackResult(query=query, covered_by_m10=False)

    m10_res = m10.coverage(query, response_candidate or "")
    result.covered_by_m10 = m10_res.covered
    result.m10_textids = m10_res.textids

    if m10_res.covered:
        result.final_answer = response_candidate
        return result

    search = search_fn or _default_search
    backends = _WEB_SEARCH_BACKENDS if _WEB_SEARCH_BACKENDS else [("default", search)]

    all_web_results = []
    for name, backend in backends:
        try:
            res = backend(query)
            if isinstance(res, list):
                for r in res:
                    r["_backend"] = name
                    all_web_results.append(r)
        except Exception:
            continue

    result.web_results = all_web_results

    filtered = []
    blocked = 0
    layers_triggered = set()

    for wr in all_web_results:
        content = wr.get("content", "") or wr.get("snippet", "") or wr.get("text", "")
        if not content:
            continue

        g = guard.check(content, query)
        if g.allowed:
            filtered.append(wr)
        else:
            blocked += 1
            for layer in g.layers.values():
                if not layer.passed:
                    layers_triggered.add(layer.layer)

    result.filtered_results = filtered
    result.blocked_count = blocked
    result.guard_layers_triggered = sorted(layers_triggered)

    chains_verified = 0
    chains_rejected = 0
    for fr in filtered:
        content = fr.get("content", "") or fr.get("snippet", "") or fr.get("text", "")
        chains = _extract_hadith_chains(content)
        for chain in chains:
            try:
                links = [isnad.ChainLinkInput(name) for name in chain]
                analysis = isnad.analyze_chain(links)
                if analysis.acceptable_as_proof:
                    chains_verified += 1
                else:
                    chains_rejected += 1
            except Exception:
                chains_rejected += 1

    result.hadith_chains_verified = chains_verified
    result.hadith_chains_rejected = chains_rejected

    if filtered:
        parts = []
        for fr in filtered:
            content = fr.get("content", "") or fr.get("snippet", "") or fr.get("text", "")
            if content:
                parts.append(content.strip())
        result.final_answer = "\n\n".join(parts) if parts else None
    else:
        result.final_answer = None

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
        "covered_by_m10": res.covered_by_m10,
        "m10_textids": res.m10_textids,
        "web_results_count": len(res.web_results),
        "filtered_count": len(res.filtered_results),
        "blocked_count": res.blocked_count,
        "hadith_verified": res.hadith_chains_verified,
        "hadith_rejected": res.hadith_chains_rejected,
        "guard_layers": res.guard_layers_triggered,
    }, indent=2, ensure_ascii=False))

    if res.final_answer:
        print("\n--- FILTERED ANSWER ---")
        print(res.final_answer[:2000])


if __name__ == "__main__":
    cli_main()

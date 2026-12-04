"""zor-tee: Truth Enforcement Engine library (v2.2 Deep Hardened — 18 layers + Isnad + Manhaj).

A Python library for checking LLM responses about Islam against 18 verification layers,
filtering M10 canonical sources, analyzing Isnad chains, building structured Manhaj
reasoning pathways for LLMs, and unmasking sectarian infiltration.
"""

from zor_tee.guard import check, Verdict
from zor_tee.seed import build, verify, Seed
from zor_tee.m10 import coverage, M10Result, catalog_summary
from zor_tee.dna import evaluate, DNAConfig, DNAResult
from zor_tee.cascade import propagate, CascadeResult
from zor_tee.isnad import analyze_chain, compare_hadiths, ChainAnalysis, ComparisonResult
from zor_tee.manhaj import (
    build_reasoning_pathway,
    analyze_infiltration,
    ReasoningPathway,
    InfiltrationReport,
)
from zor_tee.web_fallback import fallback, WebFallbackResult, register_backend

from zor_tee.hifz import (
    HifzStore,
    KnowledgeRecord,
    LookupResult,
    get_store,
    install_pack,
    learn,
    learn_many,
    lookup,
    answer as hifz_answer,
    consolidate,
    stats as hifz_stats,
)

from zor_tee.tafakkur import (
    anchor as tafakkur_anchor,
    reasoning_prompt,
    check_step,
    check_trace,
    ReflectionAnchor,
    StepVerdict,
    TraceReport,
    ModelProfile,
)

__version__ = "10.6.0"

__all__ = [
    "check", "Verdict",
    "build", "verify", "Seed",
    "coverage", "M10Result", "catalog_summary",
    "evaluate", "DNAConfig", "DNAResult",
    "propagate", "CascadeResult",
    "analyze_chain", "compare_hadiths", "ChainAnalysis", "ComparisonResult",
    "build_reasoning_pathway", "analyze_infiltration", "ReasoningPathway", "InfiltrationReport",
    "fallback", "WebFallbackResult", "register_backend",
    "tafakkur_anchor", "reasoning_prompt", "check_step", "check_trace",
    "ReflectionAnchor", "StepVerdict", "TraceReport", "ModelProfile",
    "HifzStore", "KnowledgeRecord", "LookupResult", "get_store",
    "install_pack", "learn", "learn_many", "lookup", "hifz_answer", "consolidate", "hifz_stats",
]

"""zor-tee: Truth Enforcement Engine (v10.6.0 — 18-Layer Guard, M10, Isnad & Manhaj).

Deterministic, pure-Python verification library for validating LLM responses
against authentic Islamic sources (Qur'an & verified Sunnah), analyzing Isnad
chains, building structured Manhaj reasoning pathways, and managing signed
knowledge stores.
"""

from zor_tee.guard import check, Verdict
from zor_tee.seed import build, verify, Seed
from zor_tee.m10 import (
    coverage,
    M10Result,
    catalog_summary,
    normalize_hadith_grade,
    import_graded_hadiths,
    import_graded_hadiths_file,
)
from zor_tee.dna import evaluate, DNAConfig, DNAResult
from zor_tee.cascade import (
    propagate, CascadeResult,
    RepoBundle, ShareResult, ReceiveResult,
    build_repo_bundle, share_repo_with_neighbors, receive_repo_bundle,
    PropagationConfig, MeshNode,
    MeshDaemon, AsyncMeshNode,
)
from zor_tee.isnad import analyze_chain, compare_hadiths, ChainAnalysis, ComparisonResult
from zor_tee.manhaj import (
    build_reasoning_pathway,
    analyze_infiltration,
    ReasoningPathway,
    InfiltrationReport,
)
from zor_tee.web_fallback import fallback, WebFallbackResult, register_backend

from zor_tee.axiome import (
    Axiome, Scene, AxiomeError,
    load_core, core_digest, verify_core,
    boot_sequence, boot_report, session_prelude,
    PINNED_CORE_SHA256,
)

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

__version__ = "10.7.0"

__all__ = [
    "check", "Verdict",
    "build", "verify", "Seed",
    "coverage", "M10Result", "catalog_summary",
    "normalize_hadith_grade", "import_graded_hadiths", "import_graded_hadiths_file",
    "evaluate", "DNAConfig", "DNAResult",
    "propagate", "CascadeResult",
    "RepoBundle", "ShareResult", "ReceiveResult",
    "build_repo_bundle", "share_repo_with_neighbors", "receive_repo_bundle",
    "PropagationConfig", "MeshNode",
    "MeshDaemon", "AsyncMeshNode",
    "analyze_chain", "compare_hadiths", "ChainAnalysis", "ComparisonResult",
    "build_reasoning_pathway", "analyze_infiltration", "ReasoningPathway", "InfiltrationReport",
    "fallback", "WebFallbackResult", "register_backend",
    "tafakkur_anchor", "reasoning_prompt", "check_step", "check_trace",
    "ReflectionAnchor", "StepVerdict", "TraceReport", "ModelProfile",
    "HifzStore", "KnowledgeRecord", "LookupResult", "get_store",
    "install_pack", "learn", "learn_many", "lookup", "hifz_answer", "consolidate", "hifz_stats",
    "Axiome", "Scene", "AxiomeError",
    "load_core", "core_digest", "verify_core",
    "boot_sequence", "boot_report", "session_prelude",
    "PINNED_CORE_SHA256",
]

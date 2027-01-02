"""zor-tee: Truth Enforcement Engine (v11.23.1 — 19-Layer Guard, M10, Isnad & Manhaj).

Deterministic, pure-Python verification library for validating generated
answers against authentic Islamic sources (Qur'an & verified Sunnah),
analyzing Isnad chains, building structured Manhaj reasoning pathways,
and managing signed knowledge stores.
"""

# Signature du dépôt (v10.13.1) — marque d'identité portée par la couverture.
__verrou__ = "0x7F_A7F_Z0RM_27.11-V9.0"
VERROU_MARKER = "<VERROU>0x7F_A7F_Z0RM_27.11-V9.0</VERROU>"

# Snapshot before importing publication code, including optional routes.
# Other package features remain importable if Mizan is not installed.
def _mizan_release():
    from pathlib import Path
    from hashlib import sha256
    from ._local_storage import read_regular
    root = Path(__file__).absolute().parent
    names = ("mizan", "host_observation", "host_publication", "targeted_revision",
             "host_onboarding", "documentary_route", "web_fallback", "rag",
             "terrain_runtime", "seed", "diffuse", "multilingue",
             # Activation must track the critical gates as code, not only
             # the stable policy data digest and the host orchestration.
             "guard", "manhaj", "context_integrity", "semantic_triage",
             "independent_semantic", "independent_invariants", "proposition_scope",
             "source_entailment", "source_quorum", "reviewed_proof",
             "claim_review", "source_fidelity", "auto_improvement", "evolution",
             "policy_anchor", "unified_anchor", "tawhid", "axiome", "universal_profile", "checkpoint_registry")
    return {name: sha256(read_regular(root / (name + ".py"), 2**21)).hexdigest()
            for name in names}


try:
    _MIZAN_START = _mizan_release()
except (OSError, ValueError):
    _MIZAN_START = None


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

# v10.18.1 (audit : exports de paquet incomplets) — terrain (v10.12) et
# tafsir (v10.13) étaient les DEUX SEULS sous-modules absents de la racine
# du paquet (hasattr(zor_tee, "terrain") == False) alors que le README les
# documente comme zor_tee.terrain / zor_tee.tafsir et que tous les autres
# modules (axiome, tahqiq, ikhtilaf, ancrage…) sont importés ici. Import
# sûr : aucun effet de bord à l'import (terrain : daemon désactivé par
# défaut ; tafsir : corpus chargé paresseusement), coût mesuré < 10 ms.
from zor_tee import terrain as terrain
from zor_tee import tafsir as tafsir
# v10.18.0 — module ikhtilaf (arbitrage des sources web)
from zor_tee.ikhtilaf import (IkhtilafError, Avis, Arbitrage, charger_registre,
                              requetes_equilibrees, classer_extrait, arbitrer,
                              recherche_equilibree, PINNED_REGISTRE_SHA256)
from zor_tee import semantics
from zor_tee.semantics import register_nli_backend
from zor_tee.diffuse import compose as diffuse_compose, sign as diffuse_sign, verify as diffuse_verify, activate as diffuse_activate, register_transport as register_diffuse_transport, relay_for as diffuse_relay_for
from zor_tee.universal import plan as universal_plan, run as universal_run, compact_report as universal_compact_report, load_state as universal_load_state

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

from zor_tee.multilingue import (
    DOCTRINAL_EQUIV,
    detect_language,
    equivalent_concepts,
    multilingual_stats,
    normalize_arabic,
    normalize_for_guard,
    parity_check,
)

from zor_tee.antiamnesia import (
    AntiAmnesiaError,
    CaptureRecord,
    CaptureResult,
    IntegrityReport,
    MemoryStore,
    capture,
    get_store as get_amnesia_store,
    memory_stats,
)

from zor_tee.rag import (
    RagError,
    RagFragment,
    RagIndex,
    RetrievalResult,
    build_context as rag_build_context,
    get_index,
    ingest as rag_ingest,
    retrieve as rag_retrieve,
    rag_stats,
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

from zor_tee.tahqiq import (
    probe as tahqiq_probe,
    battery as tahqiq_battery,
    match_sonde,
    ligne_direction,
    dataset as tahqiq_dataset,
    dataset_from_bank,
    dataset_from_reports,
    reponse_derivee,
    load_sondes,
    register_sondes,
    reset_sondes,
    sondes_stats,
    mirror as tahqiq_mirror,
    mirror_loop as tahqiq_mirror_loop,
    Sondage,
    DriftReport,
    BatteryReport,
    DatasetReport,
    MirrorReport,
    TahqiqError,
    PINNED_SONDES_SHA256,
)

__version__ = "11.23.1"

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
    "detect_language", "normalize_arabic", "normalize_for_guard", "parity_check",
    "equivalent_concepts", "DOCTRINAL_EQUIV", "multilingual_stats",
    "AntiAmnesiaError", "CaptureRecord", "CaptureResult", "IntegrityReport",
    "MemoryStore", "capture", "get_amnesia_store", "memory_stats",
    "RagError", "RagFragment", "RagIndex", "RetrievalResult",
    "rag_build_context", "get_index", "rag_ingest", "rag_retrieve", "rag_stats",
    # v10.9.15 (audit chercheurs B14) : complétion de __all__ — 36 noms
    # publics réellement exposés (importés ci-dessus) mais absents de la
    # liste : diffuse_*, register_diffuse_transport, universal_*, la famille
    # axiome (Axiome/Scene/AxiomeError/load_core/core_digest/verify_core/
    # boot_sequence/boot_report/session_prelude/PINNED_CORE_SHA256) et
    # register_nli_backend, plus les sous-modules importés (accessibles
    # comme attributs du paquet après import, donc exportables via *).
    # AUCUN import inventé : chaque nom ci-dessous est défini/importé plus haut.
    "diffuse_compose", "diffuse_sign", "diffuse_verify", "diffuse_activate",
    "diffuse_relay_for", "register_diffuse_transport",
    "universal_plan", "universal_run", "universal_compact_report", "universal_load_state",
    "Axiome", "Scene", "AxiomeError",
    "load_core", "core_digest", "verify_core",
    "boot_sequence", "boot_report", "session_prelude",
    "PINNED_CORE_SHA256",
    "register_nli_backend",
    # v10.18.1 (audit D14 prolongé) : terrain et tafsir ajoutés — la liste
    # n'annonce toujours QUE des noms réellement importés ci-dessus.
    "axiome", "cascade", "dna", "hifz", "isnad", "m10", "manhaj",
    "rag", "seed", "tafakkur", "universal", "web_fallback",
    "antiamnesia", "diffuse", "semantics", "terrain", "tafsir",
    # v10.10.0 — module tahqiq (direction-vérité)
    "tahqiq_probe", "tahqiq_battery", "match_sonde", "ligne_direction",
    "tahqiq_dataset", "load_sondes", "register_sondes", "reset_sondes",
    "sondes_stats", "Sondage", "DriftReport", "BatteryReport",
    "TahqiqError", "PINNED_SONDES_SHA256", "tahqiq",
    # v10.10.1 — connaissance-miroir (réécriture pré-réponse)
    "tahqiq_mirror", "tahqiq_mirror_loop", "MirrorReport",
    # v10.10.2 — gravure (dataset depuis la banque / depuis les réponses réelles)
    "dataset_from_bank", "dataset_from_reports", "reponse_derivee",
    "DatasetReport",
    # v10.16 — ANCRA : ancrage système persistant (intégration permanente)
    "ancrage", "Ancrage", "AncrageError", "get_ancrage",
    "ancrage_installe", "ancrage_actif",
    # v10.18.0 — module ikhtilaf (arbitrage des sources web)
    "IkhtilafError", "Avis", "Arbitrage", "charger_registre",
    "requetes_equilibrees", "classer_extrait", "arbitrer",
    "recherche_equilibree", "PINNED_REGISTRE_SHA256", "ikhtilaf",
]


# v10.16 — ANCRA : noms résolus réellement (audit D14 : __all__ ne doit
# jamais annoncer un nom non importé).
from zor_tee.ancrage import Ancrage, AncrageError, get_ancrage, ancrage_installe


def ancrage_actif() -> bool:
    """v10.16 — ANCRA : l'ancrage système est-il actif ? (lecture seule :
    n'installe rien — voir zor_tee.ancrage.get_ancrage().installer())."""
    from zor_tee.ancrage import ancrage_installe
    return ancrage_installe()

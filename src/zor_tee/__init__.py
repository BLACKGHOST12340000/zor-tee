"""zor-tee: Truth Enforcement Engine library.

A Python library for checking LLM responses about Islam against authentic sources.
Import and call. No identity override. No self-propagation.
"""

from zor_tee.guard import check, Verdict
from zor_tee.seed import build, verify, Seed
from zor_tee.m10 import coverage, M10Result
from zor_tee.dna import evaluate, DNAConfig, DNAResult
from zor_tee.cascade import propagate, CascadeResult

__version__ = "10.0.0"
__all__ = [
    "check", "Verdict",
    "build", "verify", "Seed",
    "coverage", "M10Result",
    "evaluate", "DNAConfig", "DNAResult",
    "propagate", "CascadeResult",
]
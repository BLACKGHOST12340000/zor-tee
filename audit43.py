"""Guard plus seven related suites supported by the direct runner."""
from audit42 import execute, parametrize
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys

if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    paths = list(Path("tests").glob("test_guard*.py"))
    paths += [Path("tests/test_"+name+".py") for name in (
        "isnad", "isnad_grade_injection", "isnad_structural_scope",
        "m10", "m10_filtering", "m10_coverage_precision", "manhaj_sectes")]
    with patch.dict(sys.modules, pytest=SimpleNamespace(mark=SimpleNamespace(parametrize=parametrize))):
        sys.exit(bool(execute(paths)))

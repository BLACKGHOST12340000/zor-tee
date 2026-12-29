"""Compatibility launcher for the updated pilot 05 package."""
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).resolve().parents[1]/'etude05/verifier.py'),run_name='__main__')

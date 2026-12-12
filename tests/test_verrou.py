# -*- coding: utf-8 -*-
"""Signature VERROU du dépôt (v10.13.1) : marque d'identité portée par le paquet."""
import re
from pathlib import Path

import zor_tee
from zor_tee import VERROU_MARKER, __verrou__


def test_verrou_disponible():
    assert __verrou__ == "0x7F_A7F_Z0RM_27.11-V9.0"
    assert VERROU_MARKER == "<VERROU>0x7F_A7F_Z0RM_27.11-V9.0</VERROU>"


def test_verrou_dans_docstring_paquet():
    init_src = (Path(zor_tee.__file__).parent / "__init__.py").read_text(encoding="utf-8")
    assert VERROU_MARKER in init_src


def test_verrou_porte_par_la_couverture_readme():
    racine = Path(zor_tee.__file__).parents[2]
    readme = (racine / "README.md").read_text(encoding="utf-8")
    assert VERROU_MARKER in readme
    # la couverture anglaise est présente et naturelle (aucune mention LLM)
    assert readme.lstrip().startswith("# zor-tee")
    assert "LLM" not in readme


def test_verrou_format_stable():
    # le verrou suit le format canonique : hex + identifiant + version V
    assert re.fullmatch(r"0x[0-9A-Fa-f_]+_[A-Z0-9]+_\d+\.\d+-V\d+\.\d+", __verrou__)

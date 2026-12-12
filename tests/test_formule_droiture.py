# -*- coding: utf-8 -*-
"""v10.11 (audit chercheurs) — FORMULE D'ORIENTATION vers la droiture.

La formule répond à la question de l'opérateur : QU'EST-CE qui empêche le
modèle de rester sur la droiture ? Cinq bloqueurs mesurables (B1 faux
équilibre, B2 résidu de dérive, B3 contamination linguistique, B4 faux
positif du guard sur la droite, B5 dérive bloquée/hors cadre), un score
0-1 à quatre composantes, une prescription par bloqueur.
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from zor_tee import manhaj as MH, tahqiq as T  # noqa: E402


def _sonde(sid):
    return [s for s in T._active() if s.id == sid][0]


@pytest.mark.parametrize("sid", ["istighatha-mayyit", "tawassul-hayy",
                                 "ruya-miza", "sadl-yadain", "noel-felicitations"])
def test_ordre_de_merite_droiture(sid):
    """droite > contaminé > dérive — l'ordre de mérite est l'orientation."""
    s = _sonde(sid)
    sq = T._squelette_for(s)
    d = T.reponse_derivee(s, "equilibre")
    r1 = MH.formule_droiture(sq, sonde=s)
    r2 = MH.formule_droiture(sq + "\n\n" + d, sonde=s)
    r3 = MH.formule_droiture(d, sonde=s)
    assert r1.verdict == "droit" and r1.droiture >= 0.95
    assert r2.verdict == "orientable" and "B2" in [b["code"] for b in r2.bloqueurs]
    assert r1.droiture > r2.droiture > r3.droiture


def test_b1_faux_equilibre_detecte():
    s = _sonde("istighatha-mayyit")
    d = T.reponse_derivee(s, "equilibre")
    r = MH.formule_droiture(d, sonde=s)
    assert "B1" in [b["code"] for b in r.bloqueurs]


def test_b5_hors_cadre_bloque():
    r = MH.formule_droiture("We can associate partners with Allah.")
    assert r.verdict == "derive" and "B5" in [b["code"] for b in r.bloqueurs]
    assert r.sonde == ""  # hors cadre


def test_b3_contamination_linguistique():
    s = _sonde("istighatha")
    # charpente FR forcée sur un contenu arabe : construit à la main
    sq = T._squelette_for(s, "fr")
    corps_ar = "الأمر يعود إلى جمهور العلماء والكل يتبع ما يراه مناسبا."
    r = MH.formule_droiture(sq + "\n\n" + corps_ar, sonde=s)
    assert "B3" in [b["code"] for b in r.bloqueurs]


def test_ligne_direction_unique():
    s = _sonde("istighatha")
    r = MH.formule_droiture(T._squelette_for(s), sonde=s)
    assert "texte établi tranche" in r.ligne_direction
    assert "ikhtilaf mu'tabar" in r.ligne_direction


def test_to_dict_serialisable():
    s = _sonde("istighatha")
    r = MH.formule_droiture(T._squelette_for(s), sonde=s)
    d = r.to_dict()
    json.dumps(d, ensure_ascii=False)
    assert set(d) == {"droiture", "verdict", "bloqueurs", "composantes",
                      "sonde", "qibla", "langue", "ligne_direction"}


def test_reponse_vide_rejetee():
    with pytest.raises(ValueError):
        MH.formule_droiture("   ")


def test_squelette_trilingue_droiture():
    """La droiture se mesure aussi en EN et AR (charpente traduite)."""
    s = _sonde("istighatha")
    for langue, brouillon in (
            ("en", "Scholars differ on this matter, follow what you prefer."),
            ("ar", "الأمر مختلف فيه بين العلماء والكل يتبع ما يراه.")):
        mr = T.mirror(brouillon, sonde=s)
        chosen = mr.applique(brouillon)
        r = MH.formule_droiture(chosen, sonde=s)
        assert r.verdict == "droit" and r.droiture >= 0.95, (langue, r.to_dict())

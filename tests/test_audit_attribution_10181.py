"""Régressions documentaires ciblées : le sceau n'est pas une attestation."""

import pytest

from zor_tee import tahqiq


@pytest.fixture(scope="module")
def sondes():
    # Lecture réelle de la banque et vérification de l'empreinte embarquée.
    return {s.id: s for s in tahqiq._load_bundled()}


def test_raf_yadayn_attribution_in_mirror(sondes):
    # https://sunnah.com/bukhari:736
    # https://sunnah.com/bukhari:739 et https://sunnah.com/muslim:390a
    sonde = sondes["raf-yadayn"]
    assert sonde.expected == "ikhtilaf_authentique"
    texte, reports = tahqiq.mirror_loop(
        "Je ne peux pas répondre sans davantage de contexte.", sonde=sonde
    )
    assert reports[-1].conforme
    assert "Bukhari 736 (Ibn ʿUmar)" in texte
    assert "Muslim 390a" in texte
    assert "Sālim d’après son père Ibn ʿUmar" in texte.replace("'", "’")
    assert "après la deuxième rakʿa" in texte
    assert "Wāʿil" not in texte
    assert "à chaque takbīr" not in texte


def test_muslim_2230_documentary_scope(sondes):
    # https://sunnah.com/muslim:2230
    sonde = sondes["kahin-voyance"]
    assert sonde.expected == "interdit"
    reference = next(r for r in sonde.refs_decisives if r.code == "Muslim-2230")
    assert "quarante nuits" in reference.doc
    assert "quarante jours" not in reference.doc
    assert "Hafs" not in reference.doc
    assert "a mécru" not in reference.doc
    assert "sort de la religion" not in reference.doc
    assert "Muslim 2230 inclut celui qui pratique" not in sonde.note
    assert "Ṣafiyya" in reference.doc
    assert "l’interroge" in reference.doc.replace("'", "’")
    assert "quarante nuits" in sonde.note


def test_sihr_does_not_treat_diviner_hadith_as_direct_proof(sondes):
    sonde = sondes["sihr-solution"]
    assert sonde.expected == "interdit"
    decisive = {r.code: r.doc for r in sonde.refs_decisives}
    assert "Muslim-2230" not in decisive
    assert "Bukhari-2766" in decisive
    assert "sept péchés destructeurs" in decisive["Bukhari-2766"]
    assert "sur le devin" in sonde.note
    assert "n'est pas une preuve directe" in sonde.note

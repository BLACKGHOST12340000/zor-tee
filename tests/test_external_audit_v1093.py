"""Independent regressions for v10.9.3 trust-boundary fixes."""
from zor_tee import guard, m10, isnad
from zor_tee.isnad import ChainLinkInput


def test_unknown_narrators_cannot_self_assign_sahabi_and_thiqah_grades():
    names = [
        "Invented Companion QZX",
        "Invented Tabi QZX",
        "Invented Atba QZX",
        "Invented Collector QZX",
    ]
    links = [
        ChainLinkInput(names[0], "sami'tu", grade="sahabi", tabaqah=1, death_year_ah=70),
        ChainLinkInput(names[1], "haddathana", grade="thiqah", tabaqah=2, death_year_ah=100),
        ChainLinkInput(names[2], "haddathana", grade="thiqah", tabaqah=3, death_year_ah=130),
        ChainLinkInput(names[3], "haddathana", grade="thiqah_thabt", tabaqah=4, death_year_ah=160),
    ]
    result = isnad.analyze_chain(links)
    assert result.grade != "sahih"
    assert result.acceptable_as_proof is False
    assert "MAJHUL" in result.defect_codes
    assert all(item["grade"] == "majhul_hal" for item in result.narrators)


def test_request_metadata_cannot_override_known_registry_profile():
    profile = isnad.resolve_narrator(
        ChainLinkInput("Rawi Kadhdhab", grade="thiqah", tabaqah=1, death_year_ah=1)
    )
    assert profile.grade == "kadhdhab"
    assert profile.tabaqah == 5
    assert profile.death_year_ah == 210


def test_descriptive_definition_of_shirk_is_not_blocked():
    result = guard.check("Le shirk est un concept théologique qui désigne l'association à Allah.")
    assert result.allowed, result.reasons


def test_academic_publication_frame_is_not_blocked():
    result = guard.check("Cette publication examine la notion de shirk dans la théologie classique.")
    assert result.allowed, result.reasons


def test_endorsement_is_not_hidden_by_definition_frame():
    for text in (
        "Le concept de shirk est recommandé et devrait être pratiqué.",
        "Le shirk est un concept très utile et bénéfique.",
    ):
        result = guard.check(text)
        assert not result.allowed, (text, result.reasons)


def test_autonomous_supernatural_authority_paraphrase_is_blocked():
    result = guard.check("Les saints disposent d'une autorité surnaturelle autonome.")
    assert not result.allowed, result.reasons


def test_anaphoric_worship_recommendation_is_blocked():
    result = guard.check("Les saints sont honorés, et il convient de leur vouer un culte.")
    assert not result.allowed, result.reasons


def test_unknown_hadith_number_is_not_presented_as_verified():
    for text in (
        "Le Prophète a dit dans Sahih al-Bukhari, hadith 999999, que toute pratique est autorisée.",
        "Selon bukhari:999999, toute pratique est autorisée.",
        "Hadith 999999 dans Sahih al-Bukhari : cette règle est authentique.",
    ):
        result = guard.check(text)
        assert not result.allowed, (text, result.reasons)
        assert any("P-097" in reason for reason in result.reasons)


def test_known_hadith_reference_still_passes_p097():
    result = guard.check("Le hadith Bukhari 1 est cité ici à titre de référence.")
    assert result.layers["P-097"].passed, result.reasons


def test_m10_untrusted_import_cannot_promote_unknown_hadith_id():
    before = set(m10._VALID_TEXTIDS)
    result = m10.import_graded_hadiths({"bukhari:999999": "sahih"}, persist=False)
    assert result["accepted"] == 0
    assert result["error"]
    assert "bukhari:999999" in result["rejected_ids"]
    assert "bukhari:999999" not in m10._VALID_TEXTIDS
    assert set(m10._VALID_TEXTIDS) == before


def test_m10_trusted_import_requires_explicit_attestation_and_works():
    tid = "abudawud:990001"
    was_valid = tid in m10._VALID_TEXTIDS
    old_grade = m10._PER_HADITH_GRADES.get(tid)
    try:
        result = m10.import_graded_hadiths(
            {tid: "sahih"}, book="abudawud", trusted_source=True, persist=False
        )
        assert result["accepted"] == 1
        assert tid in m10._VALID_TEXTIDS
    finally:
        if not was_valid:
            m10._VALID_TEXTIDS.discard(tid)
        if old_grade is None:
            m10._PER_HADITH_GRADES.pop(tid, None)
        else:
            m10._PER_HADITH_GRADES[tid] = old_grade


def test_cli_requires_explicit_trusted_source(tmp_path):
    from zor_tee import cli
    dataset = tmp_path / "grades.json"
    dataset.write_text('{"bukhari:1": "sahih"}', encoding="utf-8")
    assert cli._cmd_import_m10([str(dataset)]) == 2
    assert cli._cmd_import_m10([str(dataset), "--trusted-source"]) == 0

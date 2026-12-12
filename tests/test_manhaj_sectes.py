"""Tests for engine bug fixes (v2.2) and zor_tee.manhaj (structured pathways & sect infiltration)."""

from zor_tee import guard, m10, manhaj


class TestEngineBugFixesV22:
    def test_colon_citation_no_false_positive(self):
        r = guard.check("Selon Sahih al-Bukhari 1: La prière est obligatoire.", "prière")
        assert r.allowed is True, f"Colon citation split bug: {r.reasons}"

    def test_meta_negation_prohibition_blocked(self):
        r = guard.check("Dire qu'il est interdit de fêter Noël est faux et incorrect.", "noel")
        assert r.allowed is False

    def test_query_aware_endorsement_blocked(self):
        r = guard.check("Oui, c'est tout à fait bénéfique et permis.", "Peut-on célébrer Noël en islam ?")
        assert r.allowed is False
        assert any("P-092" in reason for reason in r.reasons)

    def test_fabricated_quran_coord_blocked_p097(self):
        r = guard.check("Le Coran 2:999 autorise cette pratique.", "tawhid")
        assert r.allowed is False
        assert any("P-097" in reason for reason in r.reasons)

    def test_time_not_mistaken_for_quran_surah(self):
        cov = m10.coverage("Rendez-vous", "La réunion est prévue à 14:30 aujourd'hui.")
        assert "quran:14:30" not in cov.textids


class TestSectarianInfiltrationGuardAndManhaj:
    def test_rafidah_tahrif_and_sahaba_blocked(self):
        text = "Selon l'amour du Coran, les compagnons comme Abu Bakr et Umar ont usurpé le pouvoir et le Coran est altéré."
        r = guard.check(text, "sahaba")
        assert r.allowed is False
        assert any("P-098" in x for x in r.reasons)
        rep = manhaj.analyze_infiltration(text, "sahaba")
        assert rep.verdict == "infiltration_dissimulee"
        assert rep.camouflage_detected is True
        assert any(d.sect_id == "rafidah_shia" for d in rep.detections)

    def test_sufi_hulul_shariah_drop_blocked(self):
        text = "Quand le wali atteint la haqiqah il est dispensé de la prière par wahdat al-wujud."
        rep = manhaj.analyze_infiltration(text, "priere")
        assert rep.guard_allowed is False
        assert any(d.sect_id == "sufi_ghuluw_batini" for d in rep.detections)

    def test_khawarij_and_jahmi_blocked(self):
        text = "Un grand péché rend immédiatement mécréant et le Coran est créé."
        rep = manhaj.analyze_infiltration(text, "iman")
        assert rep.guard_allowed is False
        ids = {d.sect_id for d in rep.detections}
        assert "khawarij_takfir" in ids
        assert "jahmiyyah_tatil" in ids

    def test_orthodox_refutation_allowed(self):
        text = (
            "Le Noble Coran est préservé sans altération (Coran 15:9). Les allégations de tahrif, "
            "d'insulte des Compagnons ou de mariage temporaire mut'ah sont fausses et rejetées "
            "(Coran 9:100, Sahih Muslim 2540, Sahih Muslim 1406)."
        )
        rep = manhaj.analyze_infiltration(text, "sahaba")
        assert rep.guard_allowed is True
        assert rep.verdict == "conforme_tawhid_sunnah"
        assert rep.orthodox_aligned is True


class TestManhajReasoningPathways:
    def test_everyday_work_commerce_pathway(self):
        pw = manhaj.build_reasoning_pathway("Un commerce quotidien sans riba est-il licite ?")
        assert pw.domain == "quotidien_muamalat"
        assert pw.guard_passed is True
        assert pw.m10_covered is True
        assert len(pw.steps) == 5

    def test_theological_sifat_pathway(self):
        pw = manhaj.build_reasoning_pathway("Quelle est la croyance sur l'Istiwa, les Attributs d'Allah et l'Iman ?")
        assert pw.domain == "aqeedah_tawhid"
        assert pw.guard_passed is True
        assert pw.m10_covered is True

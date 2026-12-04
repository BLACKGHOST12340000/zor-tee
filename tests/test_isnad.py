"""Tests for zor_tee.isnad: Mustalah al-Hadith chain analysis and comparison."""

from zor_tee import isnad
from zor_tee.isnad import ChainLinkInput


class TestIsnadChainVerification:
    def test_golden_chain_sahih(self):
        links = [
            ChainLinkInput("Abdullah ibn Umar", "sami'tu"),
            ChainLinkInput("Nafi' Mawla Ibn Umar", "haddathana"),
            ChainLinkInput("Malik ibn Anas", "akhbarana"),
            ChainLinkInput("Al-Bukhari", "haddathana"),
        ]
        res = isnad.analyze_chain(links, hadith_id="GOLD-1")
        assert res.grade == "sahih"
        assert res.shurut["ittisal"] is True
        assert res.shurut["adalah"] is True
        assert res.acceptable_as_proof is True

    def test_mursal_detected(self):
        links = [
            ChainLinkInput("Al-Hasan al-Basri", "haddathana"),
            ChainLinkInput("Malik ibn Anas", "haddathana"),
        ]
        res = isnad.analyze_chain(links)
        assert res.grade == "daif"
        assert "MURSAL" in res.defect_codes

    def test_tadlis_tier4_ananah_rejected(self):
        links = [
            ChainLinkInput("Abu Hurayrah", "sami'tu"),
            ChainLinkInput("Urwah ibn az-Zubayr", "haddathana"),
            ChainLinkInput("Al-Walid ibn Muslim", "'an"),
            ChainLinkInput("Ahmad ibn Hanbal", "haddathana"),
        ]
        res = isnad.analyze_chain(links)
        assert res.grade == "daif"
        assert "TADLIS_ANANAH" in res.defect_codes

    def test_kadhdhab_makes_mawdu(self):
        links = [
            ChainLinkInput("Abu Hurayrah", "sami'tu"),
            ChainLinkInput("Rawi Kadhdhab", "'an", grade="kadhdhab"),
        ]
        res = isnad.analyze_chain(links)
        assert res.grade == "mawdu"
        assert res.elevatable is False


class TestIsnadComparison:
    def test_munkar_vs_maruf(self):
        chain_a = [
            ChainLinkInput("Abdullah ibn Umar", "sami'tu"),
            ChainLinkInput("Nafi' Mawla Ibn Umar", "haddathana"),
            ChainLinkInput("Malik ibn Anas", "akhbarana"),
        ]
        chain_b = [
            ChainLinkInput("Abu Hurayrah", "'an"),
            ChainLinkInput("Sayf ibn Umar", "'an", grade="daif"),
        ]
        comp = isnad.compare_hadiths(
            chain_a, chain_b,
            topic_a="fetes", polarity_a="prohibits",
            topic_b="fetes", polarity_b="permits",
        )
        assert comp.relationship == "munkar_vs_maruf"
        assert comp.winner == "A"

    def test_shahid_elevation_hasan_li_ghayrihi(self):
        chain_a = [
            ChainLinkInput("Aisha bint Abi Bakr", "sami'tu"),
            ChainLinkInput("Abdullah ibn Muhammad ibn Aqil", "haddathana"),
            ChainLinkInput("Ahmad ibn Hanbal", "haddathana"),
        ]
        chain_b = [
            ChainLinkInput("Anas ibn Malik", "sami'tu"),
            ChainLinkInput("Ibn Lahi'ah", "haddathana"),
            ChainLinkInput("Abu Dawud", "haddathana"),
        ]
        comp = isnad.compare_hadiths(
            chain_a, chain_b,
            topic_a="adab", polarity_a="recommends",
            topic_b="adab", polarity_b="recommends",
        )
        assert comp.relationship == "shahid"
        assert comp.winner == "mutually_elevated"
        assert comp.effective_grade_a == "hasan_li_ghayrihi"
        assert comp.effective_grade_b == "hasan_li_ghayrihi"

    def test_mawdu_never_elevates(self):
        chain_a = [
            ChainLinkInput("Aisha bint Abi Bakr", "sami'tu"),
            ChainLinkInput("Rawi Kadhdhab", "'an", grade="kadhdhab"),
        ]
        chain_b = [
            ChainLinkInput("Abdullah ibn Umar", "sami'tu"),
            ChainLinkInput("Nafi' Mawla Ibn Umar", "haddathana"),
        ]
        comp = isnad.compare_hadiths(
            chain_a, chain_b,
            topic_a="general", polarity_a="prohibits",
            topic_b="general", polarity_b="prohibits",
        )
        assert comp.winner == "B"
        assert comp.effective_grade_a == "mawdu"

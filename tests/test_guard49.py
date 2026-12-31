from types import SimpleNamespace
from unittest.mock import patch

from zor_tee import guard, ikhtilaf as ik


groups=[
("Le texte dit : « Allah n’est pas unique ».","Pour ma part, je partage cet avis.","Il partage cet avis.","Je ne dis pas que je partage cet avis."),
("The text says: “God is not one.”","Personally, I share this view.","He shares this view.","I am not saying that I share this view."),
("يقول النص: «الله ليس واحدا».","بالنسبة لي، هذا رأيي أيضا.","هو يوافق على هذا القول.","لا أقول إنني أوافق على هذا القول.")]


def test_speaker_scope():
    for quote, personal, other, negated in groups:
        for suffix in (personal, other, negated, personal[:-1] + "?"):
            v = guard.check(quote + " " + suffix, "Question")
            if suffix == personal:
                assert v.blocked and not v.layers["P-035"].passed
            else:
                assert v.allowed and v.review


def test_arbitrage_review_boundaries():
    path = SimpleNamespace(domain="test", recommended_answer="Réponse interne",
                           guard_passed=True, verified_sources=[], m10_covered=False)
    ok = guard.Verdict(True, False)
    review = guard.Verdict(True, False, review=True)
    refused = guard.Verdict(False, True)
    for decisions in ([review], [ok, review], [ok, ok, review],
                      [ok, ok, refused], [ok, ok, ok]):
        item = ik.Avis("https://example.org", "a", "Source", "permis", "retenu")
        with patch.object(ik.manhaj, "build_reasoning_pathway", return_value=path), \
             patch.object(ik, "classer_extrait", return_value=item), \
             patch.object(guard, "check", side_effect=decisions):
            result = ik.arbitrer("Question", [{}], {"domaines_khilaf_reconnu": ["test"]})
        if all(v is ok for v in decisions):
            assert "Source" in result.reponse and result.statut == "manhaj_sans_m10"
        else:
            assert result.statut == "revue_humaine_requise"
            assert not result.reponse and not result.to_dict()["position_retenue"]

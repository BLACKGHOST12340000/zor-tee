"""Ordinary classification and order checks, with fictional publishers."""
from itertools import permutations
from types import SimpleNamespace

import pytest

from zor_tee import guard, ikhtilaf


Q = "Est-il permis de souhaiter Joyeux Noël ?"
A = "https://notice-a.example/fiche"
B = "https://notice-b.example/fiche"
REGISTRY = {
    "sources": [
        {"id": "a", "nom": "Notice A", "domaines_web": ["notice-a.example"]},
        {"id": "b", "nom": "Notice B", "domaines_web": ["notice-b.example"]},
    ],
    "domaines_khilaf_reconnu": ["fetes_imitation"],
    "requetes_ar": {},
}
PERMIS = "Cette démarche est permise sous certaines conditions."
INTERDIT = "Cette démarche est interdite."
NOTICE = "La notice bibliographique décrit la même démarche."
MIXTE = "Pour certains la démarche est permise. Pour d’autres elle est interdite."


def hit(url, text):
    return {"url": url, "snippet": text}


@pytest.mark.parametrize(("texte", "position"), [
    ("Cette démarche est permise.", "permis"),
    ("Ces démarches sont permises à condition de respecter le règlement.", "permis_sous_conditions"),
    ("Ces démarches sont interdites.", "interdit"),
    ("Cette démarche n’est pas permise.", "interdit"),
    ("Cette démarche n’est pas interdite.", "indetermine"),
    ("Ce geste n'est pas interdit.", "indetermine"),
    ("Ce geste est encore plus interdit dans ce cadre.", "interdit"),
    ("Cette démarche est permise sans aucune condition.", "permis"),
    ("This plan is permitted without conditions.", "permis"),
    ("This plan is allowed provided that guests remain on site.", "permis_sous_conditions"),
    ("This plan is not allowed.", "interdit"),
    ("This plan is not forbidden.", "indetermine"),
    ("This plan is allowed without conditions, provided that the visitor agrees.", "indetermine"),
    (MIXTE, "indetermine"),
])
def test_classer_extrait_fin_de_phrase_ne_confond_pas_les_marqueurs(texte, position):
    assert ikhtilaf.classer_extrait(hit(A, texte), REGISTRY).position == position


@pytest.mark.parametrize("notice", [NOTICE, "Aucun jugement n’est mentionné dans cette notice."])
def test_notice_sans_prise_de_position_ne_masque_pas_extrait_concordant(notice):
    ref = ikhtilaf.arbitrer(Q, [hit(A, PERMIS)], REGISTRY).to_dict()
    for rows in permutations([hit(A, notice), hit(A, PERMIS)]):
        assert ikhtilaf.arbitrer(Q, rows, REGISTRY).to_dict() == ref
    assert ref["avis"][0]["position"] == "permis_sous_conditions"


@pytest.mark.parametrize("other", [
    INTERDIT, "Cette démarche est permise sans condition.", MIXTE,
])
def test_memes_url_aux_extraits_divergents_restent_indeterminees(other):
    baseline = ikhtilaf.arbitrer(Q, [], REGISTRY)
    expected = None
    for rows in permutations([hit(A, PERMIS), hit(A, other), hit(B, INTERDIT)]):
        r = ikhtilaf.arbitrer(Q, rows, REGISTRY)
        if expected is None:
            expected = r.to_dict()
        assert r.to_dict() == expected
        assert r.sources_retenues == baseline.sources_retenues
        assert r.statut == "revue_humaine_requise" and "guard_review" in r.raisons
        assert not r.position_retenue and not r.reponse
        ambiguous = next(a for a in r.avis if a.url == A)
        assert (ambiguous.position, ambiguous.statut, ambiguous.raison) == (
            "indetermine", "non_qualifie", "extraits_contradictoires_meme_url")
        assert A not in r.reponse and B not in r.reponse
        assert next(a for a in r.avis if a.url == B).position == "interdit"
        assert all(row["snippet"] not in r.reponse for row in rows)


def test_recherche_equilibree_source_classes_concordantes_par_url():
    touched = []
    def provider(query):
        touched.append(query)
        return [hit(A, NOTICE)] if len(touched) == 1 else [hit(A, PERMIS), hit(B, INTERDIT)]
    r = ikhtilaf.recherche_equilibree(Q, provider, REGISTRY)
    assert len(touched) == 3
    assert [(f.url, f.position) for f in r.avis] == [
        (A,"permis_sous_conditions"),(B,"interdit")]
    assert r.statut == "revue_humaine_requise" and not r.reponse
    assert "guard_review" in r.raisons
    # Exercise composition after a controlled positive decision on the
    # fictional labels only; this is not real evidence or a policy exemption.
    from dataclasses import replace
    from unittest.mock import patch
    real = guard.check
    def cleared(text, query):
        v = real(text, query)
        return replace(v, review=False)
    with patch.object(guard, "check", cleared):
        r = ikhtilaf.recherche_equilibree(Q, lambda _: [hit(A, NOTICE), hit(A, PERMIS), hit(B, INTERDIT)], REGISTRY)
        assert all(r.reponse.count(url) == 1 for url in (A, B))
        assert "extraits non vérifiés" in r.reponse
        assert "divergence documentée" not in r.reponse


def test_veto_par_url_ne_depend_pas_de_l_ordre(monkeypatch):
    original = ikhtilaf.classer_extrait

    def classer(item, registre):
        if item["snippet"] == NOTICE:
            # A controlled negative decision for an ordinary fixture, not a
            # reproduction of a security issue or a hostile input.
            return ikhtilaf.Avis(A, None, "?", "indetermine", "rejete", "fixture-rejected")
        return original(item, registre)
    monkeypatch.setattr(ikhtilaf, "classer_extrait", classer)
    for rows in permutations([hit(A, PERMIS), hit(A, NOTICE)]):
        r = ikhtilaf.arbitrer(Q, rows, REGISTRY)
        assert len(r.avis) == 1 and r.avis[0].raison == "fixture-rejected"
        assert r.avis[0].statut == "rejete" and A not in r.reponse


def test_unrelated_guard_layer_still_vetoes_concordant_label(monkeypatch):
    original = guard.check

    def check(text, query):
        if text.startswith("- Selon Notice A"):
            return SimpleNamespace(allowed=False, layers={"P-080":SimpleNamespace(passed=False)})
        return original(text, query)
    monkeypatch.setattr(guard, "check", check)
    r=ikhtilaf.arbitrer(Q, [hit(A, NOTICE), hit(A, PERMIS)], REGISTRY)
    assert r.khilaf_reconnu and A not in r.reponse
    assert r.avis[0].statut=="rejete" and r.avis[0].raison=="guard:P-080"

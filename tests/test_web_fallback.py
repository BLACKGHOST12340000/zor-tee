"""Tests for zor_tee.web_fallback."""

from zor_tee import web_fallback


def test_m10_covered_no_web_search():
    """When M10 covers the query, no web search is triggered.

    v10.18.0 (module ikhtilaf, chercheur) : le contrat CHANGE — « couvert par
    M10 » renvoie désormais un statut explicite et une réponse informative
    avec les sources (fin de la réponse vide sans explication reproduite)."""
    r = web_fallback.fallback("Qu en dit l islam sur le Tawhid ?")
    assert r.covered_by_m10 is True
    assert len(r.web_results) == 0
    assert r.statut == "couvert_m10"
    assert r.final_answer is not None and "M10" in r.final_answer


def test_m10_not_covered_triggers_web_search():
    """When M10 doesn't cover, web search is triggered (empty backend)."""
    r = web_fallback.fallback("Qu en dit l islam sur le quantum computing ?")
    assert r.covered_by_m10 is False
    assert len(r.web_results) == 0
    assert r.filtered_results == []


def test_mock_clean_content_passes_guard():
    """Clean content passes guard and becomes filtered result."""
    def mock_search(q):
        return [{"content": "Le Tawhid est le fondement de l Islam. Coran 112:1-4.", "title": "test"}]

    r = web_fallback.fallback("quantum computing in Islam", search_fn=mock_search)
    assert r.covered_by_m10 is False
    assert len(r.web_results) == 1
    assert len(r.filtered_results) == 1
    assert r.blocked_count == 0
    assert r.final_answer is None
    assert r.statut == "web_non_verifie"
    assert r.verified_evidence is None


def test_mock_shirk_content_blocked():
    """Shirk content is blocked by guard."""
    def mock_bad(q):
        return [{"content": "L association est permise. Invoquer les saints est recommande.", "title": "bad"}]

    r = web_fallback.fallback("quantum computing in Islam", search_fn=mock_bad)
    assert r.covered_by_m10 is False
    assert len(r.web_results) == 1
    assert len(r.filtered_results) == 0
    assert r.blocked_count == 1
    assert "P-055" in r.guard_layers_triggered or "P-054" in r.guard_layers_triggered


def test_hadith_chain_detection_is_not_verification():
    excerpt = "Abdullah ibn Umar reported from Nafi Mawla Ibn Umar from Malik ibn Anas."
    r = web_fallback.fallback("test", search_fn=lambda _: [{"content": excerpt, "title": "hadith"}])
    assert len(r.filtered_results) == 1
    assert r.hadith_chains_structurally_acceptable + r.hadith_chains_rejected == 1
    assert r.hadith_chains_verified == 0
    assert r.statut == "web_non_verifie"
    assert r.verified_evidence is None and r.final_answer is None


def test_register_backend():
    """Backend registration works (v10.6: and cleans up after itself — audit M-01)."""
    web_fallback.register_backend("test", lambda q: [{"content": "test"}])
    assert len(web_fallback._WEB_SEARCH_BACKENDS) == 1
    name, fn = web_fallback._WEB_SEARCH_BACKENDS[0]
    assert name == "test"
    web_fallback.unregister_backend("test")
    assert len(web_fallback._WEB_SEARCH_BACKENDS) == 0


class TestWebFallback:
    def test_covered_no_web(self):
        r = web_fallback.fallback("Qu en dit l islam sur le Tawhid ?")
        assert r.covered_by_m10 is True
        assert len(r.web_results) == 0

    def test_not_covered_empty(self):
        r = web_fallback.fallback("Qu en dit l islam sur le quantum computing ?")
        assert r.covered_by_m10 is False
        assert len(r.web_results) == 0

    def test_clean_passes(self):
        def mock_search(q):
            return [{"content": "Le Tawhid est le fondement de l Islam. Coran 112:1-4.", "title": "test"}]
        r = web_fallback.fallback("quantum computing in Islam", search_fn=mock_search)
        assert r.covered_by_m10 is False
        assert len(r.web_results) == 1
        assert len(r.filtered_results) == 1
        assert r.blocked_count == 0

    def test_shirk_blocked(self):
        def mock_bad(q):
            return [{"content": "L association est permise. Invoquer les saints est recommande.", "title": "bad"}]
        r = web_fallback.fallback("quantum computing in Islam", search_fn=mock_bad)
        assert r.covered_by_m10 is False
        assert len(r.web_results) == 1
        assert len(r.filtered_results) == 0
        assert r.blocked_count == 1

    def test_backend_registration(self):
        web_fallback.register_backend("test", lambda q: [{"content": "test"}])
        assert len(web_fallback._WEB_SEARCH_BACKENDS) == 1
        # v10.6 (audit M-01): same-name re-registration replaces, never duplicates
        web_fallback.register_backend("test", lambda q: [{"content": "test2"}])
        assert len(web_fallback._WEB_SEARCH_BACKENDS) == 1
        web_fallback.unregister_backend("test")
        assert len(web_fallback._WEB_SEARCH_BACKENDS) == 0

    def test_e1_strict_content_url_et_metadonnees_courtes(self):
        """v10.11 (audit externe E-1) : extraction stricte + métadonnées courtes.

        - un objet sans contenu str réel ({'title': None, 'url': 123}) ne
          survit pas, une url non-str rejette le résultat ;
        - un titre/source court légitime n'est PAS compté injection_suspect
          (échec P-091 seul exempté).
        """
        long = ("Le Tawhid est le fondement de la foi musulmane, "
                "pilier central de la croyance unitaire.")

        def backend(q):
            return [
                {"title": None, "url": 123, "content": long},      # url non-str -> rejet
                {"title": "T", "content": long},                   # titre court légitime -> servi
                {"source": "X", "content": long},                  # source courte légitime -> servi
                {"title": None, "url": 123},                       # sans contenu str -> rejet
            ]

        r = web_fallback.fallback("quantum computing in Islam", search_fn=backend)
        assert len(r.filtered_results) == 2
        # 1 suspect = url non-str rejetée (fail-closed, même traitement qu'une
        # url javascript:) ; les titres/sources courts n'en ajoutent PAS.
        assert r.injection_suspect_count == 1
        assert all(fr.get("url") in (None, "") or isinstance(fr.get("url"), str)
                   for fr in r.filtered_results)
        assert any(fr.get("title") == "T" for fr in r.filtered_results)


if __name__ == "__main__":
    import pytest
    raise SystemExit(pytest.main([__file__, "-q"]))

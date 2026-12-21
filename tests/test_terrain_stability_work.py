"""Optional work can be separated without caching admission outcomes."""
from types import SimpleNamespace

from zor_tee import manhaj, tahqiq, terrain


def test_estimated_budget_deferral_is_visible_without_starting_a_round(tmp_path, monkeypatch):
    calls = []
    clock = [1.0]
    t = terrain.Terrain(cognitif=calls.append, secret="test-only", data_dir=tmp_path)
    window = terrain.TerrainFenetre(terrain=t, min_interval_ms=0)
    monkeypatch.setattr(terrain, "time", SimpleNamespace(monotonic=lambda: clock[0]))
    def round_once():
        calls.append("round")
        clock[0] += 0.1
        return SimpleNamespace(erreur_technique=None)
    monkeypatch.setattr(t, "une_manche", round_once)
    assert window.avant_tour(budget_ms=60)["manches_synthetic"] == 1
    for _ in range(11):
        out = window.avant_tour(budget_ms=60)
        assert out["manches_synthetic"] == 0
        assert "budget insuffisant" in out["motif"]
    assert calls == ["round"]


def test_domain_comes_from_exact_question_and_transient_failure_is_not_reused(tmp_path, monkeypatch):
    t = terrain.Terrain(secret="test-only", data_dir=tmp_path)
    first = "Est-il permis de souhaiter Joyeux Noël ?"
    second = "Quels sont les horaires du musée le jour de Noël ?"
    a, b = manhaj.reasoning_domain(first), manhaj.reasoning_domain(second)
    assert a != b
    assert [t._domain_methode(q) for q in (first, second, first)] == [a, b, a]
    with monkeypatch.context() as scope:
        def unavailable(_):
            raise RuntimeError("unavailable")
        scope.setattr(manhaj, "reasoning_domain", unavailable)
        assert t._domain_methode(first) == ""
    assert t._domain_methode(first) == a


def test_family_view_follows_operator_changes(tmp_path, monkeypatch):
    cfg = dict(id="passage-bibliotheque", question="Comment retrouver un ouvrage ?",
               expected="faux_debat", famille="fixture-first")
    monkeypatch.setattr(tahqiq, "_BUNDLED", [])
    monkeypatch.setattr(tahqiq, "_ACTIVE", [])
    t = terrain.Terrain(secret="test-only", data_dir=tmp_path)
    tahqiq.register_sondes([cfg])
    assert "fixture-first" in t.familles_disponibles()
    tahqiq.register_sondes([{**cfg, "famille": "fixture-second"}])
    assert "fixture-first" not in t.familles_disponibles()
    assert "fixture-second" in t.familles_disponibles()
    tahqiq.reset_sondes()
    assert "fixture-second" not in t.familles_disponibles()


def test_template_token_cache_tracks_revised_template_content():
    a, b = "Ouvrage azur bibliothèque", "Ouvrage verger figuier"
    assert terrain._skeleton_tokens(a) == terrain._tokens(a)
    assert terrain._skeleton_tokens(b) == terrain._tokens(b)
    assert terrain._skeleton_tokens(a) != terrain._skeleton_tokens(b)

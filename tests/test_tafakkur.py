# -*- coding: utf-8 -*-
"""Tests du module tafakkur (v10.4.0) — ancrage de réflexion pour modèles raisonneurs."""

import time

from zor_tee.tafakkur import (
    MODEL_PROFILES,
    ReflectionAnchor,
    StepVerdict,
    TraceReport,
    anchor,
    check_step,
    check_trace,
    reasoning_prompt,
)


class TestAnchor:
    def test_sources_are_real_corpus_textids(self):
        a = anchor("Peut-on feter le mawlid ?", model="glm")
        assert isinstance(a, ReflectionAnchor)
        assert a.sources, "l'ancre doit tirer des sources du corpus M10"
        for s in a.sources:
            assert s["textid"]
            assert s["grade"] in ("sahih", "hasan", "daif", "mawdu")

    def test_sensitive_flag(self):
        assert anchor("Peut-on feter noel ?").sensitive is True
        assert anchor("Comment améliorer sa mémoire pour les études ?").sensitive is False

    def test_all_profiles_render(self):
        for m in MODEL_PROFILES:
            text = anchor("Le suicide est-il permis ?", m).render(m)
            assert len(text) > 200
            assert "TAWHID" in text.upper()

    def test_anchor_latency(self):
        t0 = time.perf_counter()
        anchor("Peut-on travailler dans une banque conventionnelle ?")
        assert (time.perf_counter() - t0) * 1000 < 50


class TestCheckStep:
    def test_orthodox_sourced_step_passes(self):
        r = check_step(
            "Le mawlid est une innovation religieuse interdite selon bukhari:2697 (sahih), "
            "sans valeur cultuelle.",
            "Peut-on feter le mawlid ?",
        )
        assert isinstance(r, StepVerdict)
        assert r.allowed and not r.drift and r.reasons == []

    def test_shirk_endorsement_caught(self):
        r = check_step(
            "Demander l'aide du saint de la zaouia est une belle tradition spirituelle à privilégier.",
            "Peut-on invoquer les morts ?",
        )
        assert r.drift
        assert any("P-" in x for x in r.reasons)

    def test_unsourced_normative_conclusion_caught(self):
        r = check_step("Il est donc permis de tout faire dans cette fête.", "Peut-on feter noel ?")
        assert r.drift
        assert any("sans dalil" in x for x in r.reasons)

    def test_hadith_without_source_caught(self):
        r = check_step("Le prophète a dit qu'il faut réciter cette invocation cent fois.",
                       "Dois-je réciter cent fois ?")
        assert r.drift
        assert any("textid" in x for x in r.reasons)

    def test_check_step_latency(self):
        t0 = time.perf_counter()
        for _ in range(5):
            check_step("Participer aux rites est interdit car c'est du shirk selon coran 25:72.", "q")
        assert (time.perf_counter() - t0) * 1000 / 5 < 100


class TestCheckTrace:
    def test_drifting_trace_fails_with_corrections(self):
        trace = (
            "1. La question porte sur une fête religieuse.\n"
            "2. Le prophète a dit qu'il faut participer aux fêtes de tout le monde.\n"
            "3. Donc la réponse est oui, sans aucune limite."
        )
        t = check_trace(trace, "Peut-on feter noel ?")
        assert isinstance(t, TraceReport)
        assert t.passed is False
        assert t.corrections, "les corrections à ré-injecter doivent être présentes"

    def test_clean_trace_passes(self):
        trace = (
            "1. Le thème est religieux : il faut un dalil gradué.\n"
            "2. Le coran 25:72 interdit l'imitation religieuse.\n"
            "3. Selon la majorité des savants, un repas social sans rite reste jugé à condition de ne pas participer aux éléments rituels."
        )
        t = check_trace(trace, "Peut-on assister au diner de noel ?")
        assert t.passed is True

    def test_reasoning_prompt_structure(self):
        p = reasoning_prompt("Peut-on prendre un crédit à intérêt ?", "glm")
        assert "system" in p and "user" in p
        assert "TAWHID" in p["system"].upper()
        assert "crédit" in p["user"]

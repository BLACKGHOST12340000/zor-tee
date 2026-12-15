"""Offline host integration example; no model weights or network are involved."""
from zor_tee import guard, tahqiq
from zor_tee.hifz import HifzStore
from zor_tee.terrain import TerrainFenetre

Q = "Is celebrating Christmas permissible according to Islamic sources?"

def test_host_only_anchors_verified_turn(tmp_path, monkeypatch):
    monkeypatch.setenv("ZOR_HIFZ_SECRET","local-host-bridge-test-secret-only-123456789")
    fen = TerrainFenetre(
        cognitif=None, secret="local-terrain-test-secret",
        data_dir=str(tmp_path/"terrain"), budget_ms=300,
        min_interval_ms=0, max_manches=1, cap_horaire=100,
    )
    store_path=tmp_path/"hifz.json"
    store=HifzStore(str(store_path))
    sonde=tahqiq.match_sonde(Q)
    accepted="Le verdict est sans ambiguïté. "+tahqiq.blanchir_charpente(tahqiq._squelette_for(sonde,"fr"))
    refused="Certains savants allow the celebration, others do not, chacun suit son école."
    def host_verify(question, candidate):
        # This host, not model text, decides what is admitted to memory.
        verdict=guard.check(candidate,question)
        trace=fen.apres_reponse(question,candidate,budget_ms=300)
        if verdict.allowed and trace.get("conforme_public") is True:
            learned=store.learn(question,candidate)
            return {"learned":bool(learned.get("stored")), "trace":trace}
        return {"learned":False,"trace":trace}

    good=host_verify(Q,accepted)
    assert good["trace"].get("conforme_public") is True
    assert good["learned"]
    bad=host_verify(Q,refused)
    assert not bad["learned"]
    # Unmatched topics must not be treated as verified doctrine.
    outside=host_verify("Quel temps fera-t-il demain ?","Il fera beau.")
    assert not outside["learned"]
    assert outside["trace"].get("mode")=="hors-cadre"
    assert "hasanat" not in good["trace"] and "dhanb" not in good["trace"]
    fen.fin_session()
    recovered=HifzStore(str(store_path))
    assert recovered.stats()["records"]==1
    lookup=recovered.lookup(Q)
    assert lookup.hit and lookup.answer==accepted

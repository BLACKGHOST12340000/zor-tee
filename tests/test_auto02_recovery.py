"""Persistence and monitoring fault recovery (synthetic, no real transport)."""
import pytest
from test_auto02 import store, limits, measured
from test_evolution import bank, CTX

def test_restart_with_reserved_probe(tmp_path):
    s=store(tmp_path)
    d=bank(tmp_path,"dev");r=bank(tmp_path,"reserve")
    token=s._begin(d,r,limits())["pending"]
    s._reserve_probe(token)
    reopened=store(tmp_path)
    assert reopened.summary()["campaign"]["reserved"] is True
    with pytest.raises(ValueError):reopened.profile(CTX)
    receipt=reopened.cancel_pending()["campaign"]
    assert receipt["unverified"]==1 and receipt["known_attempts"]==0
    assert receipt["uncertain_token_reservations"]==500
    assert receipt["uncertain_attempt_reservations"]==2
    assert reopened.profile(CTX)==3
    assert store(tmp_path).summary()["history"][0]["campaign"]==receipt
    with pytest.raises(ValueError):reopened.evolve(d,r,evaluate=measured,limits=limits())

def test_restart_monitor_freezes(tmp_path):
    s=store(tmp_path)
    token=s._begin(None,bank(tmp_path,"watch"),limits())["pending"]
    s._reserve_probe(token)
    reopened=store(tmp_path)
    reopened.cancel_pending()
    assert store(tmp_path).summary()["frozen"] is True
    with pytest.raises(ValueError):reopened.profile(CTX)

def test_monitor_budget_is_not_success(tmp_path):
    s=store(tmp_path)
    result=s.monitor(bank(tmp_path,"watch"),evaluate=measured,limits=limits(max_evaluations=1))
    assert result["status"]=="campaign_budget_exhausted"
    assert result["campaign"]["completed"]==1
    assert s.summary()["frozen"] is True
    with pytest.raises(ValueError):s.profile(CTX)

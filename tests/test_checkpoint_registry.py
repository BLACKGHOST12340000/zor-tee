"""External monotonicity, crash recovery, and non-downgrade regressions."""
import concurrent.futures
import json

import pytest

from zor_tee import evolution as e
from zor_tee.checkpoint_registry import (
    Checkpoint, CheckpointRegistry, RegistryError, SQLiteCheckpointRegistry,
)
from test_evolution import CTX, SECRET, bank, evaluator

ID = "d" * 64
BIND = "b" * 64
PIN = "a" * 64
TARGET = "c" * 64


def setup(tmp_path, *, tokens=False):
    reg = SQLiteCheckpointRegistry(tmp_path / "registry.db", create=True)
    st = e.EvolutionStore(tmp_path / "state", secret=SECRET, context_sha256=CTX,
                          measure_tokens=tokens, registry=reg, registry_id=ID)
    return reg, st


def test_explicit_provision_and_reopen(tmp_path):
    reg, st = setup(tmp_path)
    with pytest.raises(RegistryError):
        st.profile(CTX)
    point = st.provision_external()
    assert point.sequence == 0 and reg.read(ID) == point
    assert st.activation_checkpoint(CTX) == point.pin
    with pytest.raises(RegistryError):
        st.provision_external()
    reg2 = SQLiteCheckpointRegistry(reg.path)
    assert reg2.read(ID) == point
    with pytest.raises(RegistryError):
        SQLiteCheckpointRegistry(reg.path, create=True)


def test_missing_registry_never_auto_created(tmp_path):
    reg, st = setup(tmp_path)
    st.provision_external()
    reg.path.unlink()
    with pytest.raises(RegistryError):
        st.profile(CTX)
    with pytest.raises(RegistryError):
        SQLiteCheckpointRegistry(reg.path)
    assert not reg.path.exists()


@pytest.mark.parametrize("identity,metric", [("e"*64,False),(ID,True)])
def test_bound_identity_and_metric(tmp_path, identity, metric):
    reg, st = setup(tmp_path)
    st.provision_external()
    other = e.EvolutionStore(st._directory, secret=SECRET, context_sha256=CTX,
                             measure_tokens=metric,registry=reg,registry_id=identity)
    with pytest.raises(ValueError):
        other.profile(CTX)


def test_legacy_downgrade_and_existing_adoption_refused(tmp_path):
    reg, st = setup(tmp_path)
    st.provision_external()
    legacy = e.EvolutionStore(st._directory, secret=SECRET,context_sha256=CTX)
    with pytest.raises(ValueError,match="seal"):
        legacy.profile(CTX)
    other = e.EvolutionStore(tmp_path/"old",secret=SECRET,context_sha256=CTX)
    other._begin(bank(tmp_path,"dev"),bank(tmp_path,"res"))
    anchored = e.EvolutionStore(other._directory,secret=SECRET,context_sha256=CTX,
                                registry=reg,registry_id="e"*64)
    with pytest.raises(RegistryError,match="existing"):
        anchored.provision_external()


def test_inside_directory_and_partial_config_refused(tmp_path):
    folder=tmp_path/"nested";folder.mkdir()
    reg=SQLiteCheckpointRegistry(folder/"registry.db",create=True)
    for cfg in (dict(registry=reg,registry_id=ID),dict(registry=reg),dict(registry_id=ID)):
        with pytest.raises(RegistryError):
            e.EvolutionStore(folder,secret=SECRET,context_sha256=CTX,**cfg)


def test_cas_replay_and_duplicate_identity(tmp_path):
    reg,_=setup(tmp_path)
    old=reg.provision(ID,BIND,PIN)
    with pytest.raises(RegistryError):
        reg.provision(ID,BIND,PIN)
    pending=reg.prepare(old,TARGET)
    with pytest.raises(RegistryError):
        reg.prepare(old,"e"*64)
    with pytest.raises(RegistryError):
        reg.prepare(pending,"e"*64)
    committed=reg.finalize(pending)
    assert committed.sequence==1 and committed.pin==TARGET
    with pytest.raises(RegistryError):
        reg.finalize(pending)
    with pytest.raises(RegistryError):
        reg.prepare(old,"e"*64)
    assert reg.read(ID)==committed


def test_concurrent_preparation_single_winner(tmp_path):
    reg,_=setup(tmp_path)
    old=reg.provision(ID,BIND,PIN)
    def prepare(value):
        try:return SQLiteCheckpointRegistry(reg.path).prepare(old,value)
        except RegistryError:return None
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        outcomes=list(pool.map(prepare,[TARGET,"e"*64]))
    winners=[x for x in outcomes if x is not None]
    assert len(winners)==1 and reg.finalize(winners[0]).sequence==1


def test_authentic_file_rollback_and_no_dispatch(tmp_path):
    reg,st=setup(tmp_path)
    st.provision_external()
    p=st._directory/"evolution.json";genesis=p.read_bytes()
    dev,res=bank(tmp_path,"dev"),bank(tmp_path,"res")
    assert st.evolve(dev,res,evaluate=evaluator)["status"]=="promoted"
    latest=p.read_bytes()
    assert reg.read(ID).sequence==2 and st.profile(CTX)==1
    p.write_bytes(genesis)
    with pytest.raises(RegistryError,match="rollback"):
        st.profile(CTX)
    calls=[]
    with pytest.raises(RegistryError):
        st.evolve(bank(tmp_path,"newdev"),bank(tmp_path,"newres"),evaluate=lambda *a:calls.append(a))
    assert calls==[]
    with pytest.raises(RegistryError):
        st.recover_external()
    p.write_bytes(latest)
    assert st.profile(CTX)==1
    with pytest.raises(ValueError):
        st.evolve(dev,res,evaluate=evaluator)


def test_same_revision_rollback_budget_and_interruption(tmp_path):
    reg,st=setup(tmp_path,tokens=True)
    st.provision_external()
    limits=e.CampaignLimits(100,10,20,2,10,100)
    b=st._begin(bank(tmp_path,"dev"),bank(tmp_path,"res"),limits)
    p=st._directory/"evolution.json";before=p.read_bytes()
    st._reserve_probe(b["pending"]);reserved=p.read_bytes()
    assert reg.read(ID).sequence==2
    assert json.loads(before)["body"]["revision"]==json.loads(reserved)["body"]["revision"]
    p.write_bytes(before)
    with pytest.raises(RegistryError):
        st._reserve_probe(b["pending"])
    p.write_bytes(reserved)
    assert st.cancel_pending()["campaign"]["uncertain_token_reservations"]==10
    assert reg.read(ID).sequence==3
    p.write_bytes(reserved)
    with pytest.raises(RegistryError):
        st.cancel_pending()


class Fault(CheckpointRegistry):
    def __init__(self,registry,when):
        self.reg=registry;self.when=when
    def read(self,store_id):return self.reg.read(store_id)
    def provision(self,*args):return self.reg.provision(*args)
    def prepare(self,*args):
        if self.when=="before_prepare":raise OSError("simulated lost service")
        point=self.reg.prepare(*args)
        if self.when=="after_prepare":raise OSError("simulated lost acknowledgement")
        return point
    def finalize(self,*args):
        if self.when=="before_finalize":raise OSError("simulated lost service")
        point=self.reg.finalize(*args)
        if self.when=="after_finalize":raise OSError("simulated lost acknowledgement")
        return point


@pytest.mark.parametrize("when,sequence,pending", [
    ("before_prepare",0,False),("after_prepare",0,True),
    ("before_finalize",0,True),("after_finalize",1,False)])
def test_recovery_four_crash_boundaries(tmp_path,when,sequence,pending):
    reg,st=setup(tmp_path)
    st.provision_external()
    broken=e.EvolutionStore(st._directory,secret=SECRET,context_sha256=CTX,
                             registry=Fault(reg,when),registry_id=ID)
    dev,res=bank(tmp_path,"dev"),bank(tmp_path,"res")
    with pytest.raises(OSError):
        broken._begin(dev,res)
    point=reg.read(ID)
    assert point.sequence==sequence and bool(point.pending_pin)==pending
    if pending:
        with pytest.raises(RegistryError):st.profile(CTX)
    recovered=st.recover_external()
    assert recovered.sequence==(0 if when=="before_prepare" else 1)
    assert not (st._directory/".evolution-pending.json").exists()
    if when=="before_prepare":
        assert st.profile(CTX)==3
        st._begin(dev,res)
    else:
        with pytest.raises(ValueError):st.profile(CTX)
    st.cancel_pending()
    with pytest.raises(ValueError):st._begin(dev,res)


@pytest.mark.parametrize("what",["missing","corrupt","authentic_old"])
def test_corrupt_recovery_stage_never_releases_pending(tmp_path,what):
    reg,st=setup(tmp_path)
    st.provision_external()
    broken=e.EvolutionStore(st._directory,secret=SECRET,context_sha256=CTX,
                             registry=Fault(reg,"after_prepare"),registry_id=ID)
    with pytest.raises(OSError):broken._begin(bank(tmp_path,"dev"),bank(tmp_path,"res"))
    stage=st._directory/".evolution-pending.json";point=reg.read(ID)
    if what=="missing":stage.unlink()
    elif what=="corrupt":stage.write_bytes(b"{}")
    else:stage.write_bytes((st._directory/"evolution.json").read_bytes())
    with pytest.raises((ValueError,OSError)):st.recover_external()
    assert reg.read(ID)==point
    with pytest.raises(RegistryError):st.profile(CTX)


def test_deleted_genesis_requires_explicit_recovery(tmp_path):
    reg,st=setup(tmp_path)
    point=st.provision_external()
    (st._directory/"evolution.json").unlink()
    with pytest.raises(RegistryError):st.profile(CTX)
    assert st.recover_external()==point
    assert st.profile(CTX)==3
    st._begin(bank(tmp_path,"dev"),bank(tmp_path,"res"))
    (st._directory/"evolution.json").unlink()
    with pytest.raises(RegistryError):st.recover_external()
    assert reg.read(ID).sequence==1


def test_checkpoint_validation():
    with pytest.raises(RegistryError):Checkpoint(ID,BIND,True,PIN)
    with pytest.raises(RegistryError):Checkpoint(ID,BIND,0,PIN,TARGET)
    with pytest.raises(RegistryError):Checkpoint(ID,BIND,0,PIN,PIN,"e"*64)

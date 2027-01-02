"""Offline declared-capability results only, not real model qualification."""
from dataclasses import replace
import pytest
from zor_tee import mizan as m, universal_profile as u, policy_anchor


def engine(runtime, **overrides):
    args = dict(model="fixture-model", weights_sha256="a"*64, quantization="fixture",
                runtime=runtime, version="fixture-1", template_sha256="b"*64,
                context=4096, max_output=1024, supported=("output", "temperature"),
                reserve=64)
    args.update(overrides)
    return m.Engine(**args)


@pytest.mark.parametrize("runtime,output_key", [
    ("ollama", "num_predict"), ("openai-chat", "max_completion_tokens"),
    ("llama.cpp", "max_tokens"), ("vllm", "max_tokens"),
    ("openai-compatible", "max_tokens"), ("lm-studio", "max_tokens"),
    ("transformers", "max_new_tokens"),
])
def test_supported_runtime_projection(runtime, output_key):
    p = u.UniversalProfile()
    e = engine(runtime)
    c = u.resolve(p, e)
    options = dict(c.native_options)
    assert c.status == "requires_checked_calibration" and options[output_key] == 512
    assert c.settings == m.Settings(output=512, temperature=.2)
    assert options == e.options(c.settings) and c.intent_sha256 == p.sha256
    assert c.engine_binding == m.binding(e) and len(c.sha256) == 64
    assert u.verify_candidate(p, e, c) and c.adjustments == ()


def test_bounded_cap_and_temperature_are_explicit():
    e = engine("llama.cpp", max_output=256, max_temperature=.1)
    c = u.resolve(u.UniversalProfile(), e)
    assert c.settings.output == 256 and c.settings.temperature == .1
    assert c.adjustments == ("output_cap_reduced", "temperature_clamped")
    with pytest.raises(m.Refusal, match="universal_output_floor"):
        u.resolve(u.UniversalProfile(), replace(e, max_output=127))


def test_reasoning_capabilities_are_not_faked():
    e = engine("openai-chat", supported=("output", "effort", "temperature"), efforts=("high", "low"))
    c = u.resolve(u.UniversalProfile(), e)
    assert c.settings.effort == "low" and c.settings.temperature is None
    assert dict(c.native_options) == {"max_completion_tokens":512,"reasoning_effort":"low"}
    assert c.adjustments == ("effort_selected:low", "temperature_omitted_reasoning")
    with pytest.raises(m.Refusal, match="universal_effort_unavailable"):
        u.resolve(u.UniversalProfile(effort_preference=("none",)), e)


def test_no_temperature_declared():
    e = engine("openai-chat", supported=("output",))
    c = u.resolve(u.UniversalProfile(), e)
    assert c.settings.temperature is None and c.adjustments == ("temperature_unavailable",)
    assert dict(c.native_options) == {"max_completion_tokens":512}


def test_transformer_greedy_uses_native_sampling_switch():
    c = u.resolve(u.UniversalProfile(temperature=0), engine("transformers"))
    assert dict(c.native_options) == {"max_new_tokens":512,"do_sample":False}


@pytest.mark.parametrize("kwargs", [
    {"output_target":True}, {"output_floor":0}, {"output_target":64},
    {"temperature":float("nan")}, {"temperature":True}, {"temperature":3},
    {"effort_preference":()}, {"effort_preference":("low","low")},
    {"effort_preference":("unknown",)}, {"effort_preference":["low"]},
])
def test_invalid_intent_fails_closed(kwargs):
    with pytest.raises(m.Refusal): u.UniversalProfile(**kwargs)


def test_no_cross_engine_or_forged_candidate():
    p=u.UniversalProfile(); e=engine("ollama"); c=u.resolve(p,e)
    assert not u.verify_candidate(p, replace(e, version="fixture-2"), c)
    assert not u.verify_candidate(p, replace(e, weights_sha256="c"*64), c)
    assert not u.verify_candidate(p, replace(e, template_sha256="c"*64), c)
    assert not u.verify_candidate(replace(p, output_target=513),e,c)
    assert not u.verify_candidate(p,e,replace(c, native_options=(("num_predict",1),)))
    assert not u.verify_candidate(p,e,object())


def test_binding_drift_fails_before_candidate(monkeypatch):
    points=iter(("a"*64,"b"*64))
    monkeypatch.setattr(m,"binding",lambda _:next(points))
    with pytest.raises(m.Refusal, match="universal_binding_drift"):
        u.resolve(u.UniversalProfile(),engine("ollama"))


def test_candidate_cannot_pose_as_checked_trial(tmp_path):
    e=engine("ollama"); c=u.resolve(u.UniversalProfile(),e)
    with pytest.raises(m.Refusal):
        m.save_checked(tmp_path,e,c,key=b'x'*32)
    assert not list(tmp_path.iterdir())


def test_critical_module_bound():
    assert "universal_profile.py" in policy_anchor._CRITICAL_MODULES
    assert "universal_profile" in m._START_FILES

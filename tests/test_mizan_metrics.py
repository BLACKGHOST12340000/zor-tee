import io
import importlib.util
import json
from pathlib import Path
import pytest

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('local_metrics',root/'mesure_sorties.py')
metrics = importlib.util.module_from_spec(spec)
spec.loader.exec_module(metrics)


def log(model="modele-universel", speed=40, reason="stop"):
    return json.dumps(dict(done=True,done_reason=reason,model=model,
        total_duration=2000000000,eval_count=speed,eval_duration=1000000000,
        message={"content":"PRIVATE"})).encode()+b"\n"


@pytest.mark.parametrize("n",[1,19,20,99,100,1000,10000])
def test_samples(n):
    s=metrics.analyse(io.BytesIO(log()*n))
    assert s["aggregate_decode_tps"]==s["median_decode_tps"]==40
    assert s["server_p95_ms"]==(2000 if n>=20 else None)
    assert s["server_p99_ms"]==(2000 if n>=100 else None)
    assert "PRIVATE" not in str(s)


def test_slower():
    data=log()*75+log(speed=20)*25+log(reason="length")+b'{"x":1,"x":2}\n'
    stats=metrics.analyse(io.BytesIO(data))
    assert stats["last_vs_first_quarter_tps_percent"]==-50
    assert stats["valid"]==100 and stats["excluded"]==2


@pytest.mark.parametrize("data",[b"",b"x"*1048577,log()*10001,log()+log(model="other")],
                         ids=["empty","oversize","count","mixed"])
def test_refusals(data):
    with pytest.raises(ValueError):
        metrics.analyse(io.BytesIO(data))


@pytest.mark.parametrize("name",["direct","reflexion"])
def test_experimental_profiles(name):
    from zor_tee import mizan as m
    engine,grid=m.decode_plan((root/"mizan"/(name+".json")).read_bytes())
    assert len(grid)==8 and engine.options(grid[0])["presence_penalty"]==1.5
    assert all(p.output<=engine.max_output for p in grid)


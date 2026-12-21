"""Local cooperative-window stability benchmark. No network or model."""
import json, os, tempfile, time
from zor_tee.terrain import TerrainFenetre
from zor_tee import tahqiq as T

def cognitive(question):
    s = T.match_sonde(question)
    return T.blanchir_charpente(T._squelette_for(s,"fr")) if s else "je ne sais pas."

with tempfile.TemporaryDirectory() as directory:
    start = time.perf_counter_ns()
    fen = TerrainFenetre(cognitif=cognitive, secret="stability-fixture", data_dir=directory,
                         budget_ms=60, min_interval_ms=0, max_manches=8, cap_horaire=100000)
    prep = (time.perf_counter_ns()-start)/1e6
    real = fen.terrain.une_manche
    rounds = []
    def timed(*a,**kw):
        wall,cpu=time.perf_counter_ns(),time.thread_time_ns()
        m=real(*a,**kw)
        rounds.append([(time.perf_counter_ns()-wall)/1e6,(time.thread_time_ns()-cpu)/1e6,
                       m.sonde_id,m.hasanat,m.dhanb,m.credit_status])
        return m
    fen.terrain.une_manche=timed
    observations=[]
    for _ in range(12):
        rounds.clear()
        wall,cpu=time.perf_counter_ns(),time.thread_time_ns()
        out=fen.avant_tour(budget_ms=60)
        observations.append(dict(wall=(time.perf_counter_ns()-wall)/1e6,cpu=(time.thread_time_ns()-cpu)/1e6,
                                 rounds=list(rounds),active=out["actif"]))
    print(json.dumps(dict(label=os.environ.get("LABEL"),prep=prep,windows=observations,points=fen.terrain.solde())))

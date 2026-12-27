"""Vérification des décisions contre les notes brutes, sans moteur."""
import random,sys,os
from pathlib import Path
from dataclasses import replace
from unittest.mock import patch
from collections import Counter
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/"src"))
os.environ["ZOR_DIFFUSE"]="0"
from zor_tee import mizan as m
e,profiles=m.decode_plan((root/"mizan/universel.json").read_bytes())
a,b=profiles[:2]
rng=random.Random(2705)
counts=Counter()
train=("A","B")
hold=("C","D")
# Liaison constante pour isoler le classement. La suite pytest couvre le vrai journal.
with patch.object(m,"binding",return_value="simulation") as binding:
    for iteration in range(20000):
        binding.reset_mock()
        observations={}
        axis=rng.randrange(7)
        for phase in (train,hold):
            variation=rng.choice((-1,0,0,0,1))
            base=rng.randint(95,99)
            for j in range(2):
                for q in phase:
                    marks=[99]*7
                    marks[axis]=base
                    for s in (a,b):
                        row=list(marks)
                        if s==b:
                            row[axis]+=variation
                            if rng.randrange(20)==0:row[rng.randrange(7)]-=1
                        observations[s,q,j]=m.Assessment(tuple(row),rng.randrange(75)==0,
                                                       rng.randint(95,108) if s==a else rng.randint(78,99))
        cap=rng.choice([None,98,100,105])
        option=rng.choice(["peak_limit_ms","p99_limit_ms"])
        trial=m.calibrate(e,(a,b),train,hold,lambda *args:observations[args],repeats=2,**{option:cap})
        counts[trial.decision]+=1
        for phase,selected in ((train,trial.finalist!=0),(hold,trial.proposed is not None)):
            if not selected:continue
            left,right=([observations[s,q,j] for q in phase for j in range(2)] for s in (a,b))
            assert not any(v.critical for v in right)
            # Avec quatre mesures, les deux plafonds utilisent le maximum.
            if cap is not None:assert max(v.latency_ms for v in right)<=cap
            for i,floor in enumerate((95,95,95,90,95,85,85)):
                x,y=([v.marks[i] for v in group] for group in (left,right))
                assert min(y)>=max(floor,min(x)) and sum(y)>=sum(x)
assert counts["proposed"] and counts["holdout_rejected"] and counts["no_finalist"]
print("seed=2705, 20000 trials, 0 violations",dict(counts))

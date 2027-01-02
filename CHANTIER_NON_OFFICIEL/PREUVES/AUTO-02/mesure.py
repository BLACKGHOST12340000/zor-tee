"""Reproduce synthetic cost comparison from a checkout (see MODELE.md)."""
import json, tempfile
from pathlib import Path
from zor_tee import evolution as e
from test_evolution import bank
from test_auto01 import metered, metered_store
from dataclasses import replace
from zor_tee import mizan as m

def measure(mode):
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);s=metered_store(root);calls=[]
        def original(p,n,path):
            out=metered(p,n,path,costs=(100,100,100));calls.append(100);return out
        def bounded(p,n,path,meter):
            from test_auto02 import measured
            out=measured(p,n,path,meter,tokens=100);calls.append(100);return out
        d=bank(root,"d");r=bank(root,"r")
        if mode=="before":
            event=s.evolve(d,r,evaluate=original)
        else:
            event=s.evolve(d,r,evaluate=bounded,limits=e.CampaignLimits(1000,500,300,2,200,300))
        return dict(mode=mode,status=event["status"],evaluations=len(calls),synthetic_tokens=sum(calls),
                    campaign=event.get("campaign"),current=s.profile("a"*64))
if __name__=="__main__":
    import sys
    print(json.dumps(measure(sys.argv[1]),ensure_ascii=False,indent=2))

"""Re-evaluate the frozen choice under explicit, hypothetical workload shifts."""
from pathlib import Path
import sys,random,json,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
import campagne as sim,calibration as c

def replay():
    s=sim.sample(1701)
    winner=c.shortlist(s)['finalist']
    summary={}
    for i,scenario in enumerate(['uniform','language','tail','tokens','no_gain','retries','refusal','weak_precision']):
        def batch(stage):
            seed=9100+2*i+stage
            rows=sim.sample(seed,['base',winner])
            for v in rows:
                if v['profile']!=winner:continue
                idx=int(v['family'][-3:])
                if scenario=='language' and v['lang']=='ar':v['ms']*=1.6
                if scenario=='tail' and idx%12==1:v['ms']*=4
                if scenario=='tokens':v['tokens']*=2
                if scenario=='no_gain':v['ms']/=.79
                if scenario=='retries' and idx%3==1:
                    v.update(action='corrected' if v['action']=='kept' else 'withheld',
                             tokens=v['tokens']*2,ms=v['ms']*2)
                if scenario=='refusal' and v['answerable'] and v['lang']=='fr' and idx%7==1:
                    v.update(action='withheld',faithful=False,precise=False,complete=False)
                if scenario=='weak_precision' and v['answerable'] and v['lang']=='en' and v['intent']=='exact':
                    v.update(precise=False)
            return rows
        r=c.confirm(s,lambda:batch(0),lambda:batch(1))
        summary[scenario]=dict(status=r['status'],looks=len(r['history']),reasons=r['history'][-1]['reasons'])
    return summary
if __name__=='__main__':print(json.dumps(replay(),sort_keys=True,indent=2))

"""Loopback-only chat calibration. No installs, no profile activation."""
import argparse,secrets,sys,json,random,statistics as st,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from protocole import *
from contraste import contrast
import derive,ancien

def identity(row):
    info=m.identify(row)
    if row['engine']=='ollama':
        meta=m.api('ollama','/api/show',dict(model=row['name']))
        info['quantization']=meta.get('details',{}).get('quantization_level')
    return info

def effects(row,families=1):
    caps=m.probe(row)
    accepted=caps['accepted']
    check('limit' in accepted,'limite non reconnue')
    probes={}
    for axis,values in [('limit',(1,12)),('temperature',(0.,1.)),('top_p',(.08,1.)),('top_k',(1,40))]:
        if axis not in accepted:
            probes[axis]={'status':'rejected_at_probe'};continue
        pairs=[]
        try:
            for j in range(32):
                prompt=f'Trial {j}. Write numbers from 1 to 30.' if axis=='limit' else f'Trial {j}. Invent three unrelated names for an imaginary island.'
                observed={}
                for i in ((0,1) if secrets.randbits(1) else (1,0)):
                    opt={'limit':24}
                    if axis in ('top_p','top_k') and 'temperature' in accepted:opt['temperature']=1.
                    opt[axis]=values[i]
                    obs=[m.generate(row,prompt,opt) for _ in range(2)]
                    observed[i]=max(x[3] for x in obs) if axis=='limit' else int(obs[0][0]!=obs[1][0])
                pairs.append(observed[1]-observed[0])
                alpha=.01/(4*3*families)
                if len(pairs) in (12,20,32):
                    if sign(pairs)['p']<=alpha or sign(pairs+[1]*(32-len(pairs)))['p']>alpha:break
            stat=sign(pairs)
            probes[axis]=dict(status='effect_observed' if stat['p']<=alpha else 'inconclusive',
                              tested=values,paired=stat,alpha=alpha,differences=pairs)
        except ValueError as exc:
            if not str(exc).startswith(('HTTP 400','HTTP 422')):raise
            probes[axis]=dict(status='range_rejected')
    return dict(accepted=accepted,native_verified=[],tests=probes)

def verify_finalist(row,base,profile,families):
    # Compare exactly the requested settings. A joint effect cannot identify a single knob.
    keys=[key for key in base if base[key]!=profile[key]]
    if not keys:return dict(status='local_transform',keys=[])
    alpha=.01/(3*families)
    differences=[]
    for j in range(32):
        prompt=(f'Trial {j}. Write numbers from 1 through 200.' if 'limit' in keys else
                f'Trial {j}. Invent three unrelated names for an imaginary river.')
        observed={}
        for i in ((0,1) if secrets.randbits(1) else (1,0)):
            obs=[m.generate(row,prompt,[base,profile][i]) for _ in range(2)]
            observed[i]=max(x[3] for x in obs) if 'limit' in keys else int(obs[0][0]!=obs[1][0])
        direction=1 if profile.get('temperature',0)>base.get('temperature',0) else -1
        differences.append(direction*(observed[1]-observed[0]))
        if len(differences) in (12,20,32):
            if sign(differences)['p']<=alpha or sign(differences+[1]*(32-len(differences)))['p']>alpha:break
    paired=sign(differences)
    return dict(status='effect_observed' if paired['p']<=alpha else 'inconclusive',
                keys=keys,paired=paired,differences=differences,alpha=alpha)

def isolate(row,base,profile,families):
    axes=[k for k in profile if profile[k]!=base[k]]
    multiplier=families*(1+len(axes) if len(axes)>1 else 1)
    result=verify_finalist(row,base,profile,multiplier)
    if len(axes)>1:
        result['isolated']={k:verify_finalist(row,dict(profile,**{k:base[k]}),profile,multiplier) for k in axes}
        if any(v['status']!='effect_observed' for v in result['isolated'].values()):
            result['combined_status']=result['status']
            result['status']='inconclusive'
    return result

def metrics(values):
    times=sorted(v['ms'] for v in values)
    ok=sum(v['correct'] for v in values)
    return dict(n=len(values),accuracy=100*ok/len(values),critical=sum(v['critical'] for v in values),
                median_ms=st.median(times),p95_ms=times[math.ceil(.95*len(times))-1],
                ms_per_correct=sum(times)/ok if ok else None,
                tokens_per_correct=sum(v['tokens'] for v in values)/ok if ok else None)

def drift(old,new):
    a=old['anchor'];b=new['anchor']
    check([(v['task'],v['lang']) for v in a]==[(v['task'],v['lang']) for v in b] and len(b)==72,'ancres différentes')
    changed=[k for k in sorted(old['identity'].keys()|new['identity'].keys()) if old['identity'].get(k)!=new['identity'].get(k)]
    d=[int(y['correct'])-int(x['correct']) for x,y in zip(a,b)]
    groups=[sum(d[i:i+3]) for i in range(0,len(d),3)]
    p=min(1.,2*min(sign(groups)['p'],sign([-v for v in groups])['p']))
    reference=None
    if 'panels' in old and 'panels' in new:
        n=ancien.budget([x['hash'] for x in old['anchor']],[x['hash'] for x in old['repeat']])
        if n<=min(len(old['panels']),len(new['panels'])):
            reference=ancien.panels(dict(old,panels=old['panels'][:n]),dict(new,panels=new['panels'][:n]))
    return dict(baseline10=reference,changed=changed,options_changed=old['base']!=new['base'],
                different_output=sum(x['hash']!=y['hash'] for x,y in zip(a,b)),
                delta_accuracy=100*st.mean(d),p=p,quality_alert=p<=.005,
                behavior=derive.panels(old,new) if 'panels' in old and 'panels' in new else
                         (contrast(old,new) if 'repeat' in old and 'repeat' in new else None),
                comparable_settings=old['base']==new['base'],
                new_calibration=True,activated=False)

def run(row,path,seed,previous=None,families=1,anchor_only=False):
    prior=json.loads(Path(previous).read_text(encoding='utf8')) if previous else None
    if prior is not None and 'panels' in prior:
        check(len(prior['panels']) in (4,8,16,32,96),'nombre de passages')
    path.mkdir()
    info=identity(row)
    def stable():check(info==identity(row),'identité ou quantification modifiée pendant la campagne')
    caps=effects(row,families);stable()
    m.write(path/'capacites.json',dict(identity=info,**caps))
    usable={k for k,v in caps['tests'].items() if v['status'] in ('effect_observed','inconclusive')}
    check('limit' in usable,'limite non testable')
    base={'limit':64}
    for k,v in [('temperature',.2),('top_p',.9),('top_k',40)]:
        if k in usable:base[k]=v
    profiles={'base':base,'short':dict(base,limit=32)}
    for k,v in [('temperature',0.),('top_p',.65),('top_k',8)]:
        if k in usable:profiles[k]=dict(base,**{k:v})
    if 'temperature' in usable and 'top_p' in usable:
        profiles['joint']=dict(base,temperature=.5,top_p=.65)
    profiles['canonical']=dict(base)
    plan=portions(seed)
    m.write(path/'plan.json',dict(seed=seed,profiles=profiles,looks=[40,80,120],alpha=.01/(3*families),
              normalization_profile='canonical',split_digest=digest(plan),activated=False))
    def block(phase,start,end,names):
        rows={k:[] for k in names}
        seq=portions(8129)['train'] if phase=='anchor' else plan[phase]
        with (path/'journal.jsonl').open('a',encoding='utf8') as log:
            for i in range(start,end):
                for j,q in enumerate(task(8129 if phase=='anchor' else seed,phase,i,seq[i],phase in ('selection','reserve') and i%2==1)):
                    shift=(i*3+j)%len(names)
                    for k in names[shift:]+names[:shift]:
                        sent=normalize(q['prompt'],q['lang']) if k=='canonical' else q['prompt']
                        raw,ms,ni,no,reason=m.generate(row,sent,profiles[k])
                        grade=m.grade(raw,q['expected'],reason)
                        obs=dict(task=digest(q['prompt']),sent=digest(sent),lang=q['lang'],hash=digest(raw.strip()),ms=ms,
                                 tokens=ni+no,correct=grade['score']==100,critical=grade['critical'],finish=reason)
                        rows[k].append(obs)
                        print(json.dumps(dict(profile=k,phase=phase,family=i,**obs)),file=log,flush=True)
            # Collection is sequential. Between batches verify identity again.
        stable()
        print(phase,end,'groupes',flush=True)
        return rows
    anchor=block('anchor',0,24,['base'])['base']
    repeat=block('anchor',0,24,['base'])['base']
    suggested=derive.budget([x['hash'] for x in anchor],[x['hash'] for x in repeat])
    rounds=len(prior['panels']) if prior is not None and 'panels' in prior else suggested
    m.write(path/'budget.json',dict(suggested=suggested,rounds=rounds))
    panels=[block('anchor',0,24,['base'])['base'] for _ in range(rounds)]
    audit=dict(identity=info,base=base,anchor=anchor,repeat=repeat,panels=panels)
    m.write(path/'ancre.json',audit)
    if previous:
        comparison=drift(prior,audit)
        comparison['interpretation']='settings_changed' if not comparison['comparable_settings'] else 'check_controls'
        comparison['publication_ready']=False
        m.write(path/'derive.json',comparison)
    if anchor_only:return dict(status='anchor_only',activated=False)
    sel=block('selection',0,48,list(profiles))
    scores={k:metrics(v) for k,v in sel.items()}
    qualified=[k for k in scores if k!='base' and not scores[k]['critical']]
    best=min(qualified,key=lambda k:(-scores[k]['accuracy'],scores[k]['median_ms'],k),default=None)
    m.write(path/'choix.json',dict(scores=scores,finalist=best))
    evidence=isolate(row,base,profiles[best],families) if best else dict(status='none')
    m.write(path/'verification.json',evidence)
    stable()
    history=[];summary={};common={};status='no_candidate'
    if best:
        x=[];y=[]
        for j in range(0,120,40):
            trial=block('reserve',j,j+40,['base',best])
            x+=trial['base'];y+=trial[best]
            a,b=metrics(x),metrics(y)
            summary={'base':a,best:b}
            if j==0:common=summary
            d=[int(t['correct'])-int(s['correct']) for s,t in zip(x,y)]
            grouped=[sum(d[i:i+3])*100/3 for i in range(0,len(d),3)]
            test=verdict(grouped,.01/(3*families))
            test['languages']={lang:100*st.mean(d[i::3]) for i,lang in enumerate(LANG)}
            test['wording']=[st.mean(grouped[i::2]) for i in range(2)]
            history.append(test)
            if b['critical']:status='critical';break
            if test['signal']:
                safe=(b['accuracy']>=90 and min(test['languages'].values())>=0 and min(test['wording'])>=0
                      and a['accuracy']>0 and all(b[k]<=1.25*a[k] for k in ('p95_ms','ms_per_correct','tokens_per_correct')))
                status='review' if safe else 'guardrail';break
            status='uncertain'
            left=120-len(grouped)
            if left and sign(grouped+[100]*left)['p']>.01/(3*families):status='futility';break
    stable()
    result=dict(identity=digest(info),finalist=best,requested=profiles.get(best),history=history,
                status=status,reserve=summary,common40=common,normalization=best=='canonical',activated=False,native_verified=[],
                effects={k:v['status'] for k,v in caps['tests'].items()},
                profile_test=evidence,changes_observed=evidence['status'] in ('effect_observed','local_transform') and all(caps['tests'][k]['status']=='effect_observed'
                    for k,v in profiles[best].items() if v!=base.get(k)))
    if status=='review' and not result['changes_observed']:result['status']='unconfirmed'
    m.write(path/'resultat.json',result)
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--modele',help='ollama/nom ou lmstudio/instance')
    p.add_argument('--tous',action='store_true',help='mêmes groupes pour tous les modèles détectés')
    p.add_argument('--precedent',type=Path,help='ancre.json antérieur')
    p.add_argument('--sortie',type=Path)
    p.add_argument('--ollama-port',type=int,default=11434)
    p.add_argument('--lmstudio-port',type=int,default=1234)
    p.add_argument('--ancre-seule',action='store_true',help='mesurer la dérive sans sélection de réglage')
    args=p.parse_args()
    if args.precedent and not args.modele:p.error('--precedent exige --modele')
    if args.ancre_seule and not args.modele:p.error('--ancre-seule exige --modele')
    m.PORTS.update(ollama=args.ollama_port,lmstudio=args.lmstudio_port)
    if not all(1<=n<=65535 for n in m.PORTS.values()):p.error('port')
    inventory=m.detect()
    rows={k+'/'+r['name']:r for k,v in inventory.items() for r in v['models']}
    if args.tous:
        if not rows or args.modele or args.precedent or not args.sortie:
            p.error('pour --tous, démarrer au moins un modèle et indiquer uniquement --sortie')
        args.sortie.mkdir()
        seed=secrets.randbits(60)
        results=[]
        m.write(args.sortie/'campagne.json',dict(seed=seed,models=list(rows),activated=False))
        for index,(name,row) in enumerate(rows.items(),1):
            folder=args.sortie/f'essai-{index:02}'
            print(index,len(rows),name,flush=True)
            try:
                result=run(row,folder,seed,families=len(rows))
                anchor=json.loads((folder/'ancre.json').read_text(encoding='utf8'))
                results.append(dict(name=name,status=result['status'],common=metrics(anchor['anchor']),settings=anchor['base'],
                    finalist=result['finalist'],requested=result['requested'],profile_test=result['profile_test'],common40=result['common40'],reserve=result['reserve'],effects=result['effects']))
            except Exception as exc:
                results.append(dict(name=name,status='interrupted',error=m.error(exc)))
            m.write(args.sortie/'comparaison.json',results)
        return 2 if any('error' in r for r in results) else 0
    if not args.modele:
        print(json.dumps(dict(status={k:v['status'] for k,v in inventory.items()},choices=list(rows)),ensure_ascii=False))
        return 0 if rows else 2
    if args.modele not in rows or not args.sortie:p.error('modèle détecté et dossier neuf requis')
    try:
        report=run(rows[args.modele],args.sortie,secrets.randbits(60),args.precedent,anchor_only=args.ancre_seule)
    except Exception as exc:
        print('Interruption sans activation',m.error(exc),file=sys.stderr);return 2
    print(report['status'],args.sortie.resolve())
    return 0
if __name__=='__main__':sys.exit(main())

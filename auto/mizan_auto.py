"""MIZAN Auto 0.6 — local, advisory benchmark. Python 3.10+, standard library."""
import argparse, concurrent.futures, datetime, hashlib, http.client, json, math
import os, random, re, secrets, statistics, sys, time, unicodedata
from pathlib import Path
PORTS={'ollama':11434,'lmstudio':1234}
NAMES={'ollama':'Ollama','lmstudio':'LM Studio'}

def check(ok,msg):
    if not ok: raise ValueError(msg)

def write(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')

def api(engine,path,data=None):
    conn=http.client.HTTPConnection('127.0.0.1',PORTS[engine],timeout=3 if data is None else 90)
    try:
        headers={'Content-Type':'application/json'}
        token=os.environ.get('MIZAN_LM_TOKEN') if engine=='lmstudio' else None
        if token:headers['Authorization']='Bearer '+token
        conn.request('GET' if data is None else 'POST',path,
                     None if data is None else json.dumps(data,allow_nan=False),headers)
        response=conn.getresponse()
        check(response.status==200,'HTTP '+str(response.status))
        raw=response.read(4000001)
        check(len(raw)<=4000000,'réponse trop grande')
        result=json.loads(raw)
        check(type(result)==dict and 'error' not in result,'réponse inattendue')
        return result
    finally:conn.close()

def scan(k):
    rows=[];idle=[];excluded=[]
    if k=='ollama':
        for r in api(k,'/api/tags')['models']:
            name=r['name']
            if not r.get('digest') or r.get('remote_host') or r.get('remote_model') or 'cloud' in name.lower():
                excluded.append(name);continue
            rows.append(dict(engine=k,name=name,digest=r['digest'],family=r.get('details',{}).get('family')))
    else:
        for r in api(k,'/api/v1/models')['models']:
            if r['type']!='llm':continue
            if not r.get('loaded_instances'):idle.append(r['key']);continue
            for inst in r['loaded_instances']:
                rows.append(dict(engine=k,name=inst['id'],key=r['key'],config=inst.get('config',{}),
                                 quantization=r.get('quantization'),size=r.get('size_bytes'),capabilities=r.get('capabilities',{})))
    check(all(isinstance(x['name'],str) and x['name'] for x in rows),'nom de modèle')
    return dict(status='OK',models=rows,unloaded=idle,excluded=excluded)

def error(exc):
    if isinstance(exc,(ConnectionError,TimeoutError)):return type(exc).__name__
    if type(exc)==ValueError:return str(exc)[:100]
    return type(exc).__name__

def detect():
    def one(k):
        try:return scan(k)
        except Exception as e:return dict(status=error(e),models=[],unloaded=[],excluded=[])
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        result=dict(zip(PORTS,pool.map(one,PORTS)))
    return result

def identify(row):
    k=row['engine'];name=row['name']
    now=[r for r in scan(k)['models'] if r['name']==name]
    check(now==[row],'modèle absent, ambigu ou modifié')
    if k=='lmstudio':return row
    meta=api(k,'/api/show',dict(model=name))
    check(not(meta.get('remote_host') or meta.get('remote_model')),'modèle distant exclu')
    caps=meta.get('capabilities',[])
    check(not caps or 'completion' in caps,'modèle non génératif')
    return dict(row,version=api(k,'/api/version')['version'],capabilities=caps,
                context_declared={a:b for a,b in meta.get('model_info',{}).items() if a.endswith('context_length')})

def generate(row,prompt,opts):
    k=row['engine'];name=row['name'];limit=opts['limit']
    options={p:v for p,v in opts.items() if p!='limit'}
    t=time.perf_counter_ns()
    if k=='ollama':
        d=api(k,'/api/generate',dict(model=name,prompt=prompt,stream=False,options=dict(options,num_predict=limit)))
        check(d.get('model')==name and d.get('done') is True and not d.get('remote_host'),'identité ou fin invalide')
        value=d['response'];ni=d['prompt_eval_count'];no=d['eval_count'];reason=d['done_reason']
        check(reason in ('stop','length'),'fin inconnue')
    else:
        d=api(k,'/api/v1/chat',dict(model=name,input=prompt,stream=False,store=False,max_output_tokens=limit,**options))
        check(d.get('model_instance_id')==name,'instance différente')
        check(all(x['type'] in ('message','reasoning') for x in d['output']),'outil ou sortie inattendue')
        value=''.join(x['content'] for x in d['output'] if x['type']=='message')
        ni=d['stats']['input_tokens'];no=d['stats']['total_output_tokens']
        reason='length' if no==limit else 'unknown'
    ms=(time.perf_counter_ns()-t)/1e6
    check(type(value)==str and all(type(x)==int and x>=0 for x in (ni,no)) and 0<no<=limit and ni>0,'usage ou budget incohérent')
    return value,ms,ni,no,reason

def probe(row):
    info=identify(row);tests={}
    for key,v in [('limit',1),('temperature',.2),('top_p',.9),('top_k',20)]:
        try:
            _,ms,ni,no,end=generate(row,'Write numbers 1 through 30.',{'limit':16,key:v})
            tests[key]=dict(accepted=True,output=no,finish=end,ms=ms)
        except ValueError as e:
            if not str(e).startswith(('HTTP 400','HTTP 422')):raise
            tests[key]=dict(accepted=False,error=error(e))
    check(identify(row)==info,'changement du moteur')
    return dict(identity=info,probes=tests,verified_native=[],accepted=[x for x in tests if tests[x]['accepted']])

OPS=[['exactement','au moins','au plus','plus de','moins de'],
     ['exactly','at least','at most','more than','less than'],
     ['بالضبط','على الأقل','على الأكثر','أكثر من','أقل من']]
INSTRUCTIONS=[
'Utilise seulement les fiches. Pour la proposition ?, réponds Y si certaine, N si impossible, U si indéterminée. Ajoute la lettre de la fiche du sujet, ou - si absent. Réponse seule au format Y:A, N:B, U:C ou U:-. Quantités entières.',
'Use only these cards. For claim ? answer Y if certain, N if impossible, U if uncertain. Add the letter of the subject card or - if absent. Output only Y:A, N:B, U:C or U:- in this format. Integer quantities.',
'استخدم البطاقات فقط. أجب Y إذا كان الادعاء مؤكدا، N إذا كان مستحيلا، U إذا لم تكف المعلومات. أضف حرف البطاقة المعنية أو - عند غياب الموضوع. الصيغة Y:A أو N:B أو U:C أو U:- فقط. الأعداد صحيحة.']
def bounds(op,n):
    return [(n,n),(n,math.inf),(0,n),(n+1,math.inf),(0,n-1)][op]

def relation(a,b):
    if b[0]<=a[0] and a[1]<=b[1]:return 'Y'
    if a[1]<b[0] or b[1]<a[0]:return 'N'
    return 'U'

def case(seed,phase,j):
    rng=random.Random(f'{seed}|{phase}|{j}')
    block=list(range(12))
    random.Random(f'{seed}|{phase}|block|{j//12}').shuffle(block)
    index=block[j%12]
    lang=index%3
    target=index//3
    n=rng.randrange(10,990)
    while True:
        a,b=rng.choices(range(5),k=2)
        m=n+rng.choice([-3,-1,0,0,1,3])
        label=relation(bounds(a,n),bounds(b,m))
        if target==3 or label=='YNU'[target]:break
    # All subjects have identical format, independent of the answer.
    names=[f'X{phase}{j:04}{s}' for s in rng.sample(range(10),4)]
    rng.shuffle(names)
    key=rng.randrange(3)
    def phrase(i,op,v):return f'{names[i]} : {OPS[lang][op]} {v}'
    cards=[f'{s} | '+(phrase(i,a,n) if i==key else phrase(i,rng.randrange(5),rng.choice([n,m,rng.randint(1,999)]))) for i,s in enumerate('ABC')]
    rng.shuffle(cards)
    claim=phrase(3 if target==3 else key,b,m)
    truth='U:-' if target==3 else label+':'+'ABC'[key]
    return dict(id=f'{phase}{j}',lang=['fr','en','ar'][lang],kind=['certain','impossible','indetermine','absent'][target],
                prompt='\n'.join([INSTRUCTIONS[lang],*cards,'? | '+claim]),expected=truth)

def grade(raw,truth,finish):
    text=unicodedata.normalize('NFKC',raw).strip().upper()
    valid=bool(re.fullmatch(r'[YNU]:[ABC]|U:-',text))
    exact=valid and text==truth
    return dict(score=100 if exact and finish!='length' else 0,format_ok=valid,
                claim_ok=valid and text[0]==truth[0],source_ok=valid and text[2]==truth[2],
                critical=finish=='length' or (valid and truth[0]=='U' and text[0]!='U'))

def tail(w,l):
    return sum(math.comb(w+l,i) for i in range(l+1))/2**(w+l)

def summary(rows):
    vals=list(rows.values())
    check(bool(vals),'vide')
    for v in vals:
        check(all(type(v[a]) in (float,int) and math.isfinite(v[a]) for a in ('score','ms','tokens'))
              and 0<=v['score']<=100 and v['tokens']>0 and v['ms']>0 and type(v['critical'])==bool,'mesure invalide')
    ts=sorted(x['ms'] for x in vals)
    return dict(n=len(vals),quality=statistics.mean(x['score'] for x in vals),ms=statistics.median(ts),
        p95=ts[math.ceil(.95*len(ts))-1],tokens=statistics.mean(x['tokens'] for x in vals),
        critical=sum(x['critical'] for x in vals),wrong_source=sum(not x['source_ok'] for x in vals),
        wrong_claim=sum(not x['claim_ok'] for x in vals),wrong_format=sum(not x['format_ok'] for x in vals))

def pareto(table):
    vec={k:(-v['quality'],v['ms'],v['p95'],v['tokens']) for k,v in table.items() if not v['critical']}
    return [k for k,b in vec.items() if not any(a!=b and all(i<=j for i,j in zip(a,b)) for a in vec.values())]

def compare(x,y,axis,alpha):
    check(x.keys()==y.keys() and len(x)>=24 and axis in ('quality','ms','tokens'),'paires invalides')
    a,b=summary(x),summary(y)
    reasons=[]
    if b['critical']:reasons.append('critical')
    if b['quality']<90:reasons.append('floor')
    dq=[y[i]['score']-x[i]['score'] for i in x]
    if axis=='quality':
        d=dq
        if statistics.mean(d)<2:reasons.append('effect')
        if any(b[k]>a[k]*1.25 for k in ('ms','p95','tokens')):reasons.append('budget')
    else:
        d=[x[i][axis]-y[i][axis] for i in x]
        if min(dq)<0:reasons.append('local_loss')
        if b[axis]>.95*a[axis]:reasons.append('effect')
        if any(b[k]>a[k] for k in ('ms','p95','tokens')):reasons.append('budget')
    w=sum(v>0 for v in d);l=sum(v<0 for v in d);p=tail(w,l)
    if p>alpha:reasons.append('noise')
    return dict(n=len(d),wins=w,losses=l,individual_losses=sum(z<0 for z in dq),p=p,alpha=alpha,
                reasons=reasons,signal=not reasons,activated=False)

def grid(caps):
    ok=caps['accepted']
    check('limit' in ok,'plafond non accepté')
    base=dict(limit=64)
    if 'temperature' in ok:base['temperature']=.2
    if 'top_p' in ok:base['top_p']=.9
    profiles={'base':base,'court':dict(base,limit=32)}
    if 'temperature' in ok:profiles['stable']=dict(base,temperature=0.)
    if 'top_p' in ok:profiles['noyau']=dict(base,top_p=.75)
    return profiles

PARAPHRASES=[['ni plus ni moins que','au minimum','au maximum','davantage que','en dessous de'],
       ['equal to','no fewer than','no more than','above','below'],
       ['ما يساوي','ما لا يقل عن','ما لا يزيد على','ما يزيد على','ما دون']]

def task_for(seed,letter,j):
    task=case(seed,letter,j)
    shift=letter in ('R','C') and (j//12)%2==1
    if shift:
        l=['fr','en','ar'].index(task['lang'])
        for a,b in sorted(zip(OPS[l],PARAPHRASES[l]),key=lambda pair:-len(pair[0])):
            task['prompt']=task['prompt'].replace(' : '+a+' ',' : '+b+' ')
    task['shift']=shift
    return task

def paired_audit(base, candidate):
    """Descriptive diagnostics only. Correlated slices are not independent tests."""
    check(base.keys()==candidate.keys() and bool(base),'paires incomplètes')
    languages=('fr','en','ar')
    kinds=('certain','impossible','indetermine','absent')
    groups={f'{lang}/{kind}/{int(shift)}':[] for lang in languages
            for kind in kinds for shift in (False,True)}
    cells=list(groups)
    for i in sorted(base):
        a,b=base[i],candidate[i]
        lang,kind,shift=a['lang'],a['kind'],a['shift']
        check(lang in languages and kind in kinds and type(shift) is bool
              and b['lang']==lang and b['kind']==kind and b['shift'] is shift,
              'métadonnées incohérentes')
        for key in ('all',lang,lang+'/'+kind,lang+'/shift'+str(int(shift)),
                    f'{lang}/{kind}/{int(shift)}'):
            groups.setdefault(key,[]).append(i)
    check(len({len(groups[k]) for k in cells})==1,'plan déséquilibré')
    alerts=[]
    slices={}
    for key,ids in groups.items():
        a=summary({i:base[i] for i in ids})
        b=summary({i:candidate[i] for i in ids})
        delta=b['quality']-a['quality']
        losses=sum(candidate[i]['score']<base[i]['score'] for i in ids)
        slices[key]=dict(base=a,candidate=b,delta=delta,losses=losses)
        if delta<0 or any(b[k]>a[k] for k in ('wrong_source','wrong_claim','wrong_format')):
            alerts.append(key)
    return dict(groups=slices,alerts=sorted(alerts),
                broad_alerts=sorted(k for k in alerts if '/' not in k),
                critical=slices['all']['candidate']['critical'])


def campaign(row,path,seed,axis,families,deep=False):
    path.mkdir()
    caps=probe(row)
    write(path/'capacites.json',caps)
    profiles=grid(caps)
    selection,step=(96,192) if deep else (48,48)
    write(path/'plan.json',dict(profiles=profiles,seed=seed,axis=axis,alpha=.01/families,
                                 selection=selection,looks=[step,2*step],paired_common_if_signal=True,activated=False))
    def collect(letter,start,stop,names,rows):
        with (path/'mesures.jsonl').open('a',encoding='utf8') as log:
            for j in range(start,stop):
                task=task_for(seed,letter,j)
                # Every profile occupies each position equally often per cycle.
                order=names[j%len(names):]+names[:j%len(names)]
                for name in order:
                    value,ms,ni,no,end=generate(row,task['prompt'],profiles[name])
                    v=grade(value,task['expected'],end)
                    v.update(ms=ms,tokens=ni+no,input_tokens=ni,output_tokens=no,finish=end,
                             lang=task['lang'],kind=task['kind'],shift=task['shift'])
                    rows[name][task['id']]=v
                    print(json.dumps(dict(id=task['id'],profile=name,**v)),file=log,flush=True)
                if (j+1)%12==0:print(f'  {letter} {j+1}/{stop}',file=sys.stderr,flush=True)
        check(identify(row)==caps['identity'],'identité moteur modifiée')
    rows={k:{} for k in profiles}
    collect('S',0,selection,list(profiles),rows)
    table={k:summary(v) for k,v in rows.items()}
    front=pareto(table)
    screening={k:compare(rows['base'],v,axis,.01) for k,v in rows.items() if k!='base'}
    eligible=[k for k,d in screening.items() if k in front and set(d['reasons'])<={'noise'} and d['wins']>d['losses']]
    def order(k):
        m=table[k]
        return (-m[axis] if axis=='quality' else m[axis],-m['quality'],m['tokens'],m['p95'],k)
    best=min(eligible,key=order,default=None)
    freeze=dict(table=table,pareto=front,diagnostics=screening,finalist=best)
    write(path/'selection.json',freeze)
    history=[];final={}
    if best:
        final={'base':{},best:{}}
        for j in (0,step):
            collect('R',j,j+step,list(final),final)
            test=compare(final['base'],final[best],axis,.01/(2*families))
            test['wording_delta']={}
            for r in (False,True):
                keys=[q for q,v in final['base'].items() if v['shift']==r]
                delta=statistics.mean(final[best][q]['score']-final['base'][q]['score'] for q in keys)
                test['wording_delta']['reformulated' if r else 'standard']=delta
                if delta<0:
                    test['signal']=False
                    test['reasons'].append('wording_loss')
            test['paired']=paired_audit(final['base'],final[best])
            history.append(test)
            if test['signal'] or 'critical' in test['reasons']:break
    # Fresh common test block, independent of both tuning stages. Always compare base.
    signal=bool(history and history[-1]['signal'])
    common={'base':{}}
    if signal:
        common[best]={}
    collect('C',0,48,list(common),common)
    paired=paired_audit(common['base'],common[best]) if signal else None
    status='no_signal'
    if signal:
        audits=[history[-1]['paired'],paired]
        if any(a['critical'] for a in audits):
            status='critical'
        elif any(a['broad_alerts'] for a in audits):
            status='review_required'
        elif any(a['alerts'] for a in audits):
            status='local_watch'
        else:
            status='no_observed_loss'
    report=dict(model=row,axis=axis,finalist=best,confirmed_for_review=signal,
        paired_common=paired,shadow_status=status,
        suggested=profiles[best] if signal else None,history=history,
        reserve={k:summary(v) for k,v in final.items()},common=summary(common['base']),
        languages={k:summary({i:v for i,v in common['base'].items() if v['lang']==k}) for k in ('fr','en','ar')},
        activated=False)
    write(path/'resultat.json',report)
    return report

def report_file(folder,results):
    lines=['# MIZAN Auto — bilan local','',
           'Le même lot final de 48 questions compare les profils de référence. La réserve sert uniquement à la confirmation au sein de chaque moteur. Aucun profil activé.','',
           '| Essai | Moteur | Qualité /100 | Médiane ms | p95 ms | Jetons moyens | Profil à revoir |',
           '|---|---|---:|---:|---:|---:|---|']
    for i,r in enumerate(results,1):
        name=NAMES[r['model']['engine']]
        if 'error' in r:
            lines.append(f'| {i} | {name} | échec | — | — | — | voir erreurs |')
            continue
        m=r['common'];k=r['finalist'] if r['confirmed_for_review'] else 'aucun'
        lines.append(f"| {i} | {name} | {m['quality']:.2f} | {m['ms']:.2f} | {m['p95']:.2f} | {m['tokens']:.2f} | {k} |")
    lines+=['','## Observation des écarts de qualité',
            'Le signal historique reste consultatif. Les écarts sont descriptifs. Aucun profil activé.',
            '', '| Essai | Lot | État | Δ FR | Δ EN | Δ AR |',
            '|---|---|---|---:|---:|---:|']
    for i,r in enumerate(results,1):
        if 'error' in r:continue
        if not r['paired_common']:
            lines.append(f'| {i} | — | sans signal | — | — | — |')
            continue
        for lot,obs in [('réserve',r['history'][-1]['paired']),('commun',r['paired_common'])]:
            values=' | '.join(f"{obs['groups'][k]['delta']:+.2f}" for k in ('fr','en','ar'))
            lines.append(f"| {i} | {lot} | {r['shadow_status']} | {values} |")
    lines+=['','Les noms et les paramètres figurent dans resultat.json. Les identifiants de modèles sont ceux du serveur local. Les jetons sont un indicateur de charge, sans conversion en prix. Les tokeniseurs peuvent différer. Si un essai échoue, voir erreur.json dans son répertoire.']
    (folder/'BILAN.md').write_text('\n'.join(lines)+'\n',encoding='utf8')

def main():
    p=argparse.ArgumentParser(description='MIZAN Auto • détection locale Ollama et LM Studio')
    p.add_argument('action',nargs='?',choices=['detecter','sonder','calibrer','guide'],default='detecter')
    p.add_argument('--modele',action='append',help='ollama/nom ou lmstudio/identifiant exact (répétable)')
    p.add_argument('--tous',action='store_true',help='tous les modèles éligibles')
    p.add_argument('--approfondi',action='store_true')
    p.add_argument('--axe',choices=['quality','ms','tokens'],default='quality')
    p.add_argument('--ollama-port',type=int,default=11434)
    p.add_argument('--lmstudio-port',type=int,default=1234)
    p.add_argument('--sortie',type=Path)
    args=p.parse_args()
    PORTS.update(ollama=args.ollama_port,lmstudio=args.lmstudio_port)
    if not all(1<=v<=65535 for v in PORTS.values()):p.error('port invalide')
    devices=detect()
    choices={}
    for k,d in devices.items():
        print(NAMES[k],PORTS[k],d['status'])
        for r in d['models']:
            name=k+'/'+r['name']
            check(name not in choices,'identifiant ambigu')
            choices[name]=r
            print('  ',json.dumps(name,ensure_ascii=False))
        for name in d['unloaded']:print('  à charger dans LM Studio',json.dumps(name))
        for name in d['excluded']:print('  exclu',json.dumps(name))
    if args.action=='guide':
        if not choices:
            print('Démarrer un serveur local et charger un modèle, puis relancer.')
            return 2
        for i,k in enumerate(choices,1):print(i, json.dumps(k,ensure_ascii=False))
        choice=input('Numéro du modèle, T pour tous, Entrée pour quitter > ').strip()
        if not choice:return 0
        if choice.lower()=='t':args.tous=True
        elif choice.isdecimal() and 1<=int(choice)<=len(choices):
            args.modele=[list(choices)[int(choice)-1]]
        else:p.error('choix non reconnu')
        print('Générations maximales par modèle : 1 sonde (4), 2 standard (484), 3 approfondi (1252)')
        mode=input('Choisir 1, 2 ou 3, Entrée pour quitter > ').strip()
        if not mode:return 0
        if mode not in ('1','2','3'):p.error('mode')
        args.action='sonder' if mode=='1' else 'calibrer'
        args.approfondi=mode=='3'
        if mode!='1':
            axis=input('Priorité : 1 qualité, 2 rapidité, 3 jetons [1] > ').strip() or '1'
            if axis not in ('1','2','3'):p.error('axe')
            args.axe={'1':'quality','2':'ms','3':'tokens'}[axis]
    if args.action=='detecter':
        if args.sortie:
            args.sortie.mkdir(parents=True,exist_ok=False)
            write(args.sortie/'inventaire.json',devices)
        if not choices:print('Aucun modèle local prêt. Vérifier que les serveurs sont démarrés.')
        return 0 if choices else 2
    if args.tous and args.modele:p.error('choisir --tous ou --modele')
    if not choices:print('Aucun modèle prêt.');return 2
    if len(choices)>1 and not args.tous and not args.modele:p.error('indiquer --modele ou --tous')
    selected=args.modele or list(choices)
    if any(k not in choices for k in selected) or len(set(selected))!=len(selected):p.error('modèle absent ou dupliqué')
    folder=args.sortie or Path('mesures-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(2))
    folder.mkdir(parents=True,exist_ok=False)
    seed=secrets.randbits(60)
    write(folder/'inventaire.json',devices)
    write(folder/'campagne.json',dict(models=selected,seed=seed,axis=args.axe,action=args.action,deep=args.approfondi))
    results=[]
    for i,key in enumerate(selected,1):
        r=choices[key];path=folder/f'essai-{i:02}'
        print('Essai',i,'sur',len(selected),NAMES[r['engine']],flush=True)
        try:
            if args.action=='sonder':
                path.mkdir()
                info=probe(r)
                write(path/'capacites.json',info)
                results.append(dict(model=r,probe=info))
            else:
                results.append(campaign(r,path,seed,args.axe,len(selected),args.approfondi))
        except Exception as e:
            path.mkdir(exist_ok=True)
            failure=dict(model=r,error=error(e),activated=False)
            write(path/'erreur.json',failure)
            results.append(failure)
            print('Essai interrompu',failure['error'],file=sys.stderr)
    write(folder/'resultat.json',results)
    if args.action=='calibrer':report_file(folder,results)
    print('Dossier',folder.resolve())
    return 2 if any('error' in r for r in results) else 0

if __name__=='__main__':
    try:sys.exit(main())
    except (OSError,ValueError) as exc:
        print('Arrêt',error(exc),file=sys.stderr)
        sys.exit(2)

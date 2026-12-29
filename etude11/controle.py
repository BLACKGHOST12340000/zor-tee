"""One unchanged control and one comparison. No push, no installation."""
import argparse,sys,json,secrets
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import local as l
from protocole import m,check,digest

def evaluate(paths):
    a,b,c=[json.loads(path.read_text(encoding='utf8')) for path in paths]
    ids=[(x['task'],x['lang']) for x in a['anchor']]
    for obj in (a,b,c):
        for row in [obj['anchor'],obj['repeat'],*obj['panels']]:
            check([(x['task'],x['lang']) for x in row]==ids,'ordre des témoins')
            check(all(type(x['correct'])==bool and isinstance(x['hash'],str) and len(x['hash'])==64 for x in row),'mesures invalides')
    ref=l.drift(a,b);test=l.drift(a,c)
    need=l.derive.budget([x['hash'] for x in a['anchor']],[x['hash'] for x in a['repeat']])
    flags=[]
    if len(a['panels'])!=need:flags.append('different_budget')
    if ref['changed'] or ref['options_changed']:flags.append('control_changed')
    if test['options_changed']:flags.append('settings_changed')
    if not test['changed']:flags.append('change_not_documented')
    if ref['behavior']['alert'] or ref['quality_alert']:flags.append('control_alert')
    for name,r in [('control',ref),('comparison',test)]:
        if r['behavior']['p'] is None:flags.append(name+'_not_testable')
    if any(a['panels']==v['panels'] for v in (b,c)) or b['panels']==c['panels']:flags.append('identical_panels')
    return dict(control=ref,comparison=test,flags=flags,rounds_required=need,publication_ready=False,
                anchors=[digest(x) for x in (a,b,c)])
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--sortie',type=Path,required=True)
    opts=parser.add_mutually_exclusive_group(required=True)
    opts.add_argument('--modeles',nargs=2)
    opts.add_argument('--ancres',nargs=3,type=Path)
    args=parser.parse_args()
    paths=args.ancres
    if not paths:
        rows={k+'/'+r['name']:r for k,v in m.detect().items() for r in v['models']}
        a,b=args.modeles
        check(a!=b and a in rows and b in rows,'deux modèles locaux distincts et détectés requis')
        args.sortie.mkdir()
        seed=secrets.randbits(60);paths=[]
        for folder,name in [('reference',a),('controle',a),('variation',b)]:
            root=args.sortie/folder
            l.run(rows[name],root,seed,previous=paths[0] if paths else None,anchor_only=True)
            paths.append(root/'ancre.json')
    else:args.sortie.mkdir()
    report=evaluate(paths)
    m.write(args.sortie/'controle.json',report)
    print(json.dumps(report,indent=2))
if __name__=='__main__':main()

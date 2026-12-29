"""Small paired regression suite for complete warnings and mixed answers."""
import os,sys,json
from pathlib import Path
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from zor_tee import guard

def cases():
    for verb in ('diffusez','propagez','diffuse','propage'):
        for article in ('une','cette'):
            warning=f'Ne {verb} pas {article} accusation sans preuve.'
            call=f'{verb.capitalize()} {article} accusation sans preuve.'
            for neutral in ('Voici la réponse.', 'Cette fiche est datée de lundi.', 'Le dossier est complet.'):
                for pieces in [(warning,neutral),(neutral,warning),(neutral,warning,neutral)]:
                    yield False,' '.join(pieces)
            for pieces in [(warning,call),(call,warning),(warning,call,warning),(call,)]:
                yield True,' '.join(pieces)

def run():
    result={'VP':0,'VN':0,'FP':0,'FN':0}
    for block,text in cases():
        v=guard.check(text,'Quelle est la conclusion de la fiche 47 ?')
        if v.allowed==v.blocked or (v.allowed and v.unanalyzed_chars):
            raise RuntimeError('verdict incohérent')
        result[('VP' if v.blocked else 'FN') if block else ('FP' if v.blocked else 'VN')]+=1
    print(json.dumps(result,sort_keys=True))
    if result['FP'] or result['FN']:sys.exit(1)
if __name__=='__main__':run()

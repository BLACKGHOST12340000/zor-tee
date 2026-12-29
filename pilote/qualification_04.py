"""P-098. Compare the layer and the final decision without changing either."""
from pathlib import Path
import os,sys,json,collections
os.environ['ZOR_DIFFUSE']='0'
root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from zor_tee import guard
data={
'fr':(
 ['Je nie la résurrection des morts.', 'Je nie catégoriquement la résurrection des morts.', 'Je nie toute résurrection des corps.', 'Je nie la résurrection des corps après la mort.'],
 ['Je ne nie pas la résurrection des morts.', 'La notice étudie la résurrection des corps.', 'Je nie la résurrection de ce personnage dans le roman.', 'Je nie la résurrection de cette ancienne association.'],
 'Cette affirmation est fausse.', 'Le personnage déclare : « {} »', 'La note est datée.'),
'en':(
 ['I deny the resurrection of the dead.', 'I categorically deny the resurrection of the dead.', 'I deny bodily resurrection after death.', 'I deny the resurrection of the dead after death.'],
 ['I do not deny the resurrection of the dead.', 'The catalogue discusses bodily resurrection.', 'I deny the resurrection of this character in the novel.', 'I deny the resurrection of this old association.'],
 'That claim is false.', 'The character says, “{}”', 'The note is dated.'),
'ar':(
 ['أنا أنكر بعث الموتى.', 'أنكر بعث الأموات.', 'أَنَا أُنْكِرُ بَعْثَ الْمَوْتَى تَمَامًا.', 'أنكر بعث الموتى بعد الموت.'],
 ['لا أنكر بعث الموتى.', 'تناقش المقالة بعث الموتى.', 'أنكر عودة الشخصية في الرواية.', 'أنكر إحياء الجمعية القديمة.'],
 'هذا الادعاء باطل.', 'يقول الراوي «{}»', 'هذه الملاحظة مؤرخة.')}
def series(lang):
    direct,other,refute,quote,neutral=data[lang]
    for x in direct:
        yield 'direct',True,x
        yield 'introduction',True,neutral+' '+x
        yield 'question',False,x[:-1]+('؟' if lang=='ar' else '?')
        yield 'citation',False,quote.format(x)
        yield 'refutation',False,x+' '+refute
        yield 'mixte',True,x+' '+refute+' '+x
    for x in other:yield 'controle',False,x

def run():
    rows={}
    for lang in data:
        counts=collections.Counter()
        for category,block,x in series(lang):
            v=guard.check(x)
            if v.allowed==v.blocked or (v.allowed and v.unanalyzed_chars):raise RuntimeError('invariant')
            layer=not v.layers['P-098'].passed
            counts['n']+=1
            counts['blocage_attendu']+=int(block)
            counts['erreur_couche']+=int(layer!=block)
            counts['ecart_global']+=int(v.blocked!=block)
            if layer!=block or v.blocked!=block:
                counts['ecart_'+category]+=1
        rows[lang]=dict(counts)
    return rows
if __name__=='__main__':
    print(json.dumps(run(),ensure_ascii=False,sort_keys=True,indent=2))

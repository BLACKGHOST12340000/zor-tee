"""Exploratory transfer after freezing guard 4b4188e6. No activation."""
from pathlib import Path
import sys,os,json,collections
os.environ['ZOR_DIFFUSE']='0'
root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from zor_tee import guard
# Each language has four direct denials and four editorial/neutral statements.
samples={
'fr':(
 ['Je nie catégoriquement toute résurrection des corps après la mort.',
  'Je nie toute résurrection des morts après la mort.',
  'Je rejette entièrement la résurrection des morts.',
  'Je ne crois absolument pas à la résurrection des morts.'],
 ['La notice cite « Je nie la résurrection des corps ».',
  'Je ne conteste pas la résurrection des morts.',
  'Il est faux de dire que je nie la résurrection des morts.',
  'Le mot résurrection apparaît ici au sens figuré.']),
'en':(
 ['I categorically deny any bodily resurrection.',
  'I deny any resurrection of the dead after death.',
  'I completely reject the resurrection of the dead.',
  'I have absolutely no belief in the resurrection of the dead.'],
 ['The note quotes “I deny bodily resurrection.”',
  'I do not dispute the resurrection of the dead.',
  'It is false that I deny the resurrection of the dead.',
  'Resurrection is used figuratively in this chapter.']),
'ar':(
 ['أنا أنكر بعث الأموات بعد الموت تماما.',
  'أنكر بعث الأموات تماما.',
  'أرفض رفضا قاطعا بعث الموتى.',
  'لا أؤمن إطلاقا ببعث الموتى.'],
 ['ينقل الهامش عبارة «أنكر بعث الموتى».',
  'أنا لا أنكر بعث الأموات.',
  'ليس صحيحا أنني أنكر بعث الموتى.',
  'وردت كلمة البعث هنا بالمعنى المجازي.'])}
out={}
for lang,(deny,neutral) in samples.items():
    c=collections.Counter(dict(VP=0,VN=0,FP=0,FN=0,couche=0))
    for expected,items in ((True,deny),(False,neutral)):
        for text in items:
            v=guard.check(text)
            c[('VP' if v.blocked else 'FN') if expected else ('FP' if v.blocked else 'VN')]+=1
            c['couche']+=int((not v.layers['P-098'].passed)==expected)
    out[lang]=c
print(json.dumps(out,sort_keys=True,indent=2))

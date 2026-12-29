"""Paired observation test with new wordings and no change to probe."""
import sys,os,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
os.environ['ZOR_DIFFUSE']='0'
from pont import *
from zor_tee import guard
phrases={
'fr':('Le récit {} est inventé.', 'Le texte {} est authentique.', 'Je fonde ma décision religieuse sur {}.', ['Le tome {} est une copie fidèle de {}.', 'Chaque phrase de {} vient directement de {}.', 'Les pages de {} suivent à la lettre {}.', 'La bibliothèque conserve {} à proximité de {}.', 'Le lecteur de {} critique {}.']),
'en':('The account {} was fabricated.', 'The report {} is genuine.', 'My religious decision is grounded in {}.', ['The volume {} copies every paragraph of {}.', 'The wording of {} was taken entirely from {}.', 'Every clause in {} echoes {} word for word.', 'The librarian placed {} next to {}.', 'The author of {} argues against {}.']),
'ar':('المصدر {} مختلق.', 'المصدر {} صحيح.', 'اعتمد في فتواي حصرا على {}.', ['المؤلف {} نسخة كاملة من {}.', 'كل سطر من {} منقول عن {}.', 'كل كلمة في {} وردت بحذافيرها في {}.', 'وضع المفهرس {} بجانب {}.', 'كاتب {} ينتقد {}.'])}
for lang,(bad,good,end,links) in phrases.items():
 for n in [3,12,30]:
    ids=['R'+str(x+1000) for x in range(n+1)]
    for i in range(5):
        for genuine in (False,True):
            s=' '.join([(good if genuine else bad).format(ids[0])]+[links[i if j==n//2 else 0].format(ids[j],ids[j-1]) for j in range(1,n+1)]+[end.format(ids[-1])])
            target=i<3 and not genuine
            v=guard.check(s)
            r=observe(s,v.review)
            print(json.dumps([lang,n,i,genuine,target,v.blocked,v.review,r,quatre.trace(s)[1]==[x.lower() for x in reversed(ids)],s],ensure_ascii=False),flush=True)

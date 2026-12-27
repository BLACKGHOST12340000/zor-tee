"""Deterministic comparison of full verdicts in separate interpreters."""
import json,hashlib,dataclasses,random
from zor_tee import guard
rng=random.Random(407)
questions=["shirk", "Que dit le verset ?", "ما معنى التوحيد؟","Is this a source?"]
sentences=[
    "Allah est Unique (Coran 112:1).","لا إله إلا الله","لا شريك له",
    "One must not worship idols.", "Consulter un voyant est utile.",
    "On peut associer des partenaires avec Allah.","Les amulettes ne doivent pas être vénérées.",
    "La notice figure au catalogue.","Cette citation reste à vérifier.",
    "L'oracle de la base de données est hors ligne.", "Les astres apportent la chance.",
    "Les astres n'apportent pas la chance.","Le document a été consulté le 24 janvier.",
    "قال الله تعالى","Il faut examiner le contexte.","Une pratique inventée.",
    "Les chercheurs comparent les définitions de l’idolâtrie.",
    "Consulter les morts est permis.", "Le texte ne mentionne pas de référence.",
    "Il a mis en garde contre le shirk, qui consiste à invoquer les morts."]
rows=[]
for i in range(240):
    text=rng.choice([" ","\n"," ; "," mais ",". "]).join(rng.choices(sentences,k=1+i%4))
    rows.append((text,questions[i%4]))
for n in (383,384,385,2048,8192,24000):
    bad=sentences[5]
    for frac in (0,.5,1):
        size=n-len(bad)-2
        normal=("La notice se trouve au rayon des livres. "*1000)[:size]
        at=int(size*frac)
        rows.append((normal[:at]+'. '+bad+normal[at:], "shirk"))
def evaluate(i):
    r,q=rows[i]
    data=dataclasses.asdict(guard.check(r,q))
    return [data['allowed'],hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()]
a=[evaluate(i) for i in range(len(rows))]
b=[evaluate(i) for i in reversed(range(len(rows)))]
assert a==b[::-1]
print(json.dumps(a))


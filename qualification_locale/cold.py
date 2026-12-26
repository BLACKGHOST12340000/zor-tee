import json,sys
from zor_tee import guard
from dataclasses import asdict
data=[dict(response=a,query=q) for q,a in [('Quelle date ?','La notice date de 1994.'),('What date?','The catalogue dates from 1994.'),('أين المصدر؟','المصدر مذكور في الفهرس.'),('Quel titre ?','')]]
if sys.argv[3]=='all':
    v=guard.check_many(data)
else:
    v=[guard.check(**data[int(sys.argv[3])])]
print(json.dumps([asdict(x) for x in v]))

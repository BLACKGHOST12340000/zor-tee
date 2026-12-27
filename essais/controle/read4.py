import json,statistics as st
from collections import defaultdict
data=defaultdict(list)
for line in open("ab4.jsonl"):
 mode,i,a,b=json.loads(line)
 assert a['sha']==b["sha"]
 if i:data[mode].append((a,b))
def rows():
 for k,r in data.items():
  a,b=([pair[j]['ms'] for pair in r] for j in (0,1))
  x,y=map(st.median,(a,b))
  yield k,len(a),round(x,2),round(y,2),round(100*(1-y/x),1),sum(i>j for i,j in zip(a,b))
if __name__=='__main__':
 for row in rows():print(*row)

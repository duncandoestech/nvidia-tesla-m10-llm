import random,re
from modes import *
from fast_post import post
def ask(q,n=400): return post({"model":"qwen4","reasoning_effort":"none","temperature":0,"max_tokens":n,"messages":[{"role":"user","content":q}]})["choices"][0]["message"]["content"]
random.seed(8); ok=0; N=24; bias={"yes":0,"no":0}; right={"yes":0,"no":0}
import collections
names={"O":"O square, 2 wide, flat bottom","I":"I flat, 4 wide, flat bottom","T":"T point up, 3 wide, flat bottom","J":"J flat, 3 wide, flat bottom"}
for i in range(N):
    t=random.choice("OITJ"); w={"O":2,"I":4}.get(t,3); want="yes" if i%2 else "no"
    while True:
        h=[random.randint(1,7) for _ in range(10)]; c=random.randint(0,10-w)
        if want=="no": h[c:c+w]=[random.randint(1,7) for _ in range(w)]
        else: h[c:c+w]=[random.randint(1,7)]*w
        if (len(set(h[c:c+w]))>1)==(want=="yes") : continue
        break
    # want "no" => heights differ => cells get covered
    truth="no" if len(set(h[c:c+w]))==1 else "yes"
    a=ask(f"Tetris. Column heights 1-10: {' '.join(map(str,h))}. The piece {names[t]} drops onto columns {c+1}-{c+w}. Does it leave empty cells covered underneath? Answer only yes or no.",40).strip("* \n").lower()[:3].strip(".")
    print(h[c:c+w],'truth',truth,'said',repr(a)); bias[truth]+=1; right[truth]+=a.startswith(truth[:2])
print("covers cells? right when it does:",right["yes"],"/",bias["yes"]," right when it does not:",right["no"],"/",bias["no"])

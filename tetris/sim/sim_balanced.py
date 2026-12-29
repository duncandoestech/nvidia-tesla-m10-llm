import sys,re,time,random,concurrent.futures as cf
import modes as M
from modes import *
from fast_post import post
style=sys.argv[1]; N=45
 
SYS="""You play Tetris live and want to clear as many lines as possible and survive. Each turn you see the board, and a list of every place where the current piece can land, from left to right, with plain facts: columns, empty cells it newly covers, rows it completes, the height of its top, and the keys. The list is not ranked. You choose.
How to choose
- Height and covered cells are about equally bad. A quick measure of a place: top + covers, minus 2 for every row it completes. Small is good.
- Never build a tower to avoid covering one cell: use the low columns, on both sides, first.
- Look at the whole list for the small ones, then pick between the best two or three with your own judgement: a flat surface, and a fitting floor for the three NEXT pieces.
Answer with exactly two short lines:
Why: the best two places compared, with their top and covers, at most 40 words
KEYS: the keys of the chosen place, ending with space"""
def spots(b,t):
    o={}
    for r in range(1 if t=="O" else 4):
        for sh in range(-5,6):
            d=drop(b,t,r,sh)
            if not d: continue
            k=str(d[0])
            if k in o: continue
            xs=[x+(4 if t=="O" else 3)+sh for x,_ in cells(t,r if t!="O" else 0)]
            full=d[1]; new=max(0,holes(d[0])-holes(b)); keys=["","up ","up up ","z "][r]+("left " *-sh if sh<0 else "right "*sh)+"space"
            c=[(x,y) for x,y in cells(t,r if t!="O" else 0)]; z=22
            px=(4 if t=="O" else 3)+sh
            while all(y+z-1>=0 and not (y+z-1<24 and b[y+z-1][x+px]) for x,y in c): z-=1
            o[k]=(min(xs),max(xs),new,full,max(y for _,y in c)+z+1,keys)
    return "places for the current piece (left to right, not ranked):\n"+"\n".join(f"columns {a+1}-{e+1}: covers {n}, completes {f}, top {h}, keys: {k}" for a,e,n,f,h,k in sorted(o.values(),key=lambda v:(v[0],v[1],v[5])))
def seq(seed):
    r=random.Random(seed); o=[]
    while len(o)<60: x=list("IJLOSTZ"); r.shuffle(x); o+=x
    return o
def game(seed):
    q=seq(seed); b=[[0]*10 for _ in range(24)]; hold=None; cur=q.pop(0); used=False; msgs=[{"role":"system","content":SYS}]; rows=0; tok=[]; n=0; bad=0; tries=0
    while n<N and tries<N*2:
        tries+=1
        msgs.append({"role":"user","content":txt(b,cur,q[:3]).replace("hold: none",f"hold: {hold+' ('+NAME[hold]+')' if hold else 'none'}")+"\n"+spots(b,cur)})
        r=post({"model":"qwen4","reasoning_effort":"none","max_tokens":1200,"messages":msgs}); a=r["choices"][0]["message"].get("content") or ""; tok.append(r["usage"]["completion_tokens"]); msgs.append({"role":"assistant","content":a})
        m=re.findall(r"KEYS:(.*)",a); k=re.findall(r"\b(up|z|left|right|c|space)\b",m[-1].lower()) if m else []
        if not m: bad+=1
        if "c" in k and not used:
            used=True; cur,hold=(hold or q.pop(0)),cur
            k=k[k.index("c")+1:]
            if "space" not in k: continue
        sh=k.count("right")-k.count("left"); ro=(k.count("up")-k.count("z"))%4; d=None
        while d is None: d=drop(b,cur,ro,sh); sh-=(sh>0)-(sh<0)
        b=d[0]; rows+=d[1]; n+=1; cur=q.pop(0); used=False
        if max(H(b))>=20: break
    return seed,n,rows,holes(b),max(H(b)),sorted(tok)[len(tok)//2],max(tok),bad,H(b)
t=time.time()
with cf.ThreadPoolExecutor(4) as ex:
    R=[]
    for r in ex.map(game,range(200,206)): R.append(r); print(style,"seed %d pieces %d rows %d holes %d top %d tokens %d max %d bad %d"%r[:8],r[8],flush=True)
print(f"TOTAL {style}: pieces {sum(r[1] for r in R)} rows {sum(r[2] for r in R)} holes {sum(r[3] for r in R)} mean top {sum(r[4] for r in R)/len(R):.1f} median tokens {sorted(r[5] for r in R)[len(R)//2]} took {time.time()-t:.0f}s")

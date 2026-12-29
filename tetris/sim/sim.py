import sys,re,time,random,concurrent.futures as cf
import modes as M
from modes import *
from fast_post import post
style=sys.argv[1]; N=14; T=open(style).read()
body=T[T.index("Choosing the place"):T.index("Lessons you wrote")]
SYS="You play Tetris live. Each turn you get what the tool look shows. You have about 10 seconds per piece. There is no tool here: instead of the run_steps call, end every answer with one line KEYS: the keys in order (up, z, left, right, c, space).\nKeys: left / right = one column, up = rotate clockwise, z = rotate counter-clockwise, space = drop, c = hold (alone, then you get a new look; once per piece).\n\n"+body
def seq(seed):
    r=random.Random(seed); o=[]
    while len(o)<60: x=list("IJLOSTZ"); r.shuffle(x); o+=x
    return o
def game(seed):
    q=seq(seed); b=[[0]*10 for _ in range(24)]; hold=None; cur=q.pop(0); used=False; msgs=[{"role":"system","content":SYS}]; rows=0; tok=[]; n=0; bad=0; tries=0
    while n<N and tries<N*2:
        tries+=1
        msgs.append({"role":"user","content":txt(b,cur,q[:3]).replace("hold: none",f"hold: {hold+' ('+NAME[hold]+')' if hold else 'none'}")})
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
with cf.ThreadPoolExecutor(2) as ex:
    R=[]
    for r in ex.map(game,range(100,106)): R.append(r); print(style,"seed %d pieces %d rows %d holes %d top %d tokens %d max %d bad %d"%r[:8],r[8],flush=True)
print(f"TOTAL {style}: pieces {sum(r[1] for r in R)} rows {sum(r[2] for r in R)} holes {sum(r[3] for r in R)} mean top {sum(r[4] for r in R)/len(R):.1f} median tokens {sorted(r[5] for r in R)[3]} took {time.time()-t:.0f}s")

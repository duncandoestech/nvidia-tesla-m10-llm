from fast_post import post
import json,os,random,re,time,urllib.request,concurrent.futures as cf
SH={"I":["....","####","....","...."],"J":["#..","###","..."],"L":["..#","###","..."],"O":["##","##"],"S":[".##","##.","..."],"T":[".#.","###","..."],"Z":["##.",".##","..."]}
NAME={"I":"light blue","O":"yellow","T":"purple","S":"green","Z":"red","J":"dark blue","L":"orange"}
def rot(m): return ["".join(m[len(m)-1-y][x] for y in range(len(m))) for x in range(len(m))]
def cells(t,r):
    m=SH[t]
    for _ in range(r): m=rot(m)
    return [(x,-y) for y in range(len(m)) for x in range(len(m)) if m[y][x]=="#"]
def drop(b,t,r,shift):
    c=[(x+(4 if t=="O" else 3)+shift,y) for x,y in cells(t,r if t!="O" else 0)]
    if min(x for x,_ in c)<0 or max(x for x,_ in c)>9: return None
    k=22
    while all(y+k-1>=0 and not (y+k-1<24 and b[y+k-1][x]) for x,y in c): k-=1
    n=[r[:] for r in b]
    for x,y in c: n[y+k][x]=1
    full=sum(all(r) for r in n); n=[r for r in n if not all(r)]; n+=[[0]*10 for _ in range(24-len(n))]
    return n,full
def H(b): return [max([r+1 for r in range(24) if b[r][c]],default=0) for c in range(10)]
def holes(b): h=H(b); return sum(not b[r][c] for c in range(10) for r in range(h[c]))
def cost(b): h=H(b); return 8*holes(b)+sum(abs(a-c) for a,c in zip(h,h[1:]))+.6*sum(h)
def moves(b,t):
    for r in range(1 if t=="O" else 4):
        for s in range(-5,6):
            d=drop(b,t,r,s)
            if d: yield (cost(d[0])-6*d[1],holes(d[0]),d[1],r,s)
random.seed(5); P=[]
for g in range(8):
    b=[[0]*10 for _ in range(24)]
    for i in range(random.randint(7,16)):
        m=sorted(moves(b,random.choice("IJLOSTZ")) ) if False else None
        t=random.choice("IJLOSTZ"); m=sorted(moves(b,t)); q=m[0] if random.random()<.7 else m[min(len(m)-1,random.randint(1,4))]; b=drop(b,t,q[3],q[4])[0]
    P.append((b,random.choice("IJLOSTZ"),[random.choice("IJLOSTZ") for _ in range(3)]))
task=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"../prompts/1-pausing.txt")).read(); rules=task[task.index("Choosing the place"):task.index("With every run_steps")]
def txt(b,t,nx):
    top=max(H(b)); return f"current: {t} ({NAME[t]})\nhold: none     next: "+", ".join(f"{n} ({NAME[n]})" for n in nx)+"\nstack (columns 1 to 10, # = block):\n"+"\n".join(f"row {r+1:2d}  "+"".join("#" if x else "." for x in b[r]) for r in range(top-1,-1,-1))+"\nheights 1-10: "+" ".join(map(str,H(b)))
OUT="End with one line: KEYS: the rotation and move keys separated by spaces (up, z, left, right), ending with space. Do not use hold here."
PLAN="Write a short plan first, exactly these lines and nothing more:\nHeights: ...\nLowest columns: ...\nOption A: rotation, columns, floor there, covered empty cells, new height\nOption B: ...\nOption C: ...\nBest: ...\nStart column: ..., wanted column: ...\n"
def ask(p,mode):
    b,t,nx=p; d={"model":"qwen4","temperature":.3,"max_tokens":6000,"messages":[{"role":"user","content":"You are playing Tetris. Choose the place for the current piece.\n\n"+rules+"\n"+txt(b,t,nx)+"\n\n"+(PLAN if mode!="low" else "")+OUT}],"reasoning_effort":"low" if mode=="low" else "none"}
    s=time.time(); r=post(d); s=time.time()-s
    a=r["choices"][0]["message"].get("content") or ""; m=re.findall(r"KEYS:\W*(.*)",a); k=re.findall(r"up|z|left|right",m[-1].lower()) if m else None
    best=min(moves(b,t)); h0=holes(b)
    if k is None: return mode,t,H(b),"NO ANSWER",r["usage"]["completion_tokens"],round(s),None
    ro=(k.count("up")-k.count("z"))%4; sh=k.count("right")-k.count("left"); q=drop(b,t,ro,sh)
    if not q: return mode,t,H(b),"off the board",r["usage"]["completion_tokens"],round(s),None
    return mode,t,H(b)," ".join(k),r["usage"]["completion_tokens"],round(s),(holes(q[0])-h0,q[1],"best possible",best[1]-h0,best[2])
if __name__=="__main__":
    with cf.ThreadPoolExecutor(4) as ex: R=list(ex.map(lambda a:ask(*a),[(p,m) for m in ("plan","low") for p in P]))
    for r in R: print(*r)
    for m in ("plan","low"):
        v=[r for r in R if r[0]==m]; g=[r for r in v if r[6]]; print(m,"answers",len(g),"/",len(v),"| new holes",sum(r[6][0] for r in g),"(best play",sum(r[6][3] for r in g),")| rows",sum(r[6][1] for r in g),"| median tokens",sorted(r[4] for r in v)[len(v)//2],"max",max(r[4] for r in v))

# no model: which simple trade-off between covers / completes / top survives, using only what the list shows?
import random,sys,concurrent.futures as cf
sys.path.insert(0,__file__.rsplit("/",2)[0]+"/reader" if __file__.count("/")>1 else "../reader"); import spots as S
def play(a):
    (wc,wr,bump),seed=a; r=random.Random(seed); st=[["."]*10 for _ in range(20)]; q=[]; rows=0
    for n in range(150):
        if not q: q=list("IJLOSTZ"); r.shuffle(q)
        t=q.pop(); L=S.spots(st,(0,t,0,set(),1,4 if t=="O" else 3))
        def f(v):
            h=[max([i+1 for i in range(26) if v[6][i][c]],default=0) for c in range(10)]
            return v[4]+wc*v[2]-wr*v[3]+bump*sum(abs(x-y) for x,y in zip(h,h[1:]))
        v=min(L,key=f)
        if v[4]>=20: break
        rows+=v[3]; st=[["#" if x else "." for x in q_] for q_ in v[6][:20]]
    return n+1,rows
C=[(0,0,0),(1,0,0),(1,2,0),(2,2,0),(3,3,0),(5,3,0),(100,3,0),(2,2,.3),(3,3,.5),(100,3,.5)]
import multiprocessing as mp
with cf.ProcessPoolExecutor(3,mp_context=mp.get_context("fork")) as ex:
    for c in C:
        R=list(ex.map(play,[(c,s) for s in range(12)])); print("cover weight %s, row weight %s, unevenness %s:"%c,"pieces survived of 150: mean",sum(x[0] for x in R)//12,"min",min(x[0] for x in R),"rows",sum(x[1] for x in R)//12,flush=True)

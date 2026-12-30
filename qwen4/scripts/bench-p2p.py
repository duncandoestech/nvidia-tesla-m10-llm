#!/usr/bin/env python3
"""bench-p2p.py URL LABEL [mix|long|needle ...]: greedy; warm-up not counted. Ledger ledger-p2p.jsonl"""
import sys,json,time,statistics as st,hashlib,random
url_,label_,modes=sys.argv[1],sys.argv[2],sys.argv[3:] or ["mix","long"]
sys.argv=[sys.argv[0],url_,label_]
S=open("/home/user/opt/bench-404.py").read().split("if not long_: post(")[0].replace("if long_: T=","TL=")
exec(S)
o=dict(label=label,t=time.strftime("%F %T"))
def run(name,p,n,ign=False):
    r=post(p,n,ign); t=r["timings"]; o[name]=dict(n_in=t["prompt_n"],n=t["predicted_n"],pp=round(t["prompt_per_second"],1),tg=round(t["predicted_per_second"],2),ms=t["predicted_ms"],sha=hashlib.sha256(r["content"].encode()).hexdigest()[:8],acc=round(t.get("draft_n_accepted",0)/max(1,t.get("draft_n",0)),2)); return r
def show(name): d=o[name]; print(f"{label:14s} {name:9s} in {d['n_in']:6d} read {d['pp']:6.1f} write {d['tg']:6.2f} acc {d['acc']:.2f} n {d['n']} {d['sha']}",flush=True)
post(C%"Write a Python class for a priority queue with a heap, with docstrings.",160,True); post(C%"Tell a short story about a dog.",100,True)
if "mix" in modes:
    for k in (0,1): run(T[k][0],T[k][1],192,True); show(T[k][0])
    A=[]
    for i,l in enumerate(open(H+"tasks404.jsonl")):
        if i>=12: break
        d=json.loads(l); r=run(f"t{i}",C%("Complete this function. Answer with the whole function in one code block.\n```python\n"+(d.get("prompt") or d["p"])+"\n```"),500); A.append(dict(d,answer=r["content"]))
    json.dump(A,open(H+"answers-p2p-"+label.replace(" ","_")+".json","w")); v=[o[f"t{i}"] for i in range(12)]
    print(f"{label:14s} 12 tasks  write {1000*sum(d['n'] for d in v)/sum(d['ms'] for d in v):.2f} (median {st.median(d['tg'] for d in v):.2f}, {min(d['tg'] for d in v)}..{max(d['tg'] for d in v)})",flush=True)
if "long" in modes: run("read19k",TL[0][1],400,True); show("read19k")
if "needle" in modes:
    R=random.Random(7); codes=[str(R.randrange(100000,999999)) for _ in range(3)]
    b=TL[0][1].split("\n"); import os
    txt="".join(open(H+"src/llama.cpp/src/"+f,errors="replace").read() for f in ("llama-context.cpp","llama-kv-cache.cpp","llama-graph.cpp"))[:int(os.environ.get("NCH","104000"))]
    L=txt.split("\n")
    for q,c,nm in zip((.08,.5,.93),codes,("RED","GREEN","BLUE")): L.insert(int(len(L)*q),f"// NOTE: the {nm} code is {c}.")
    r=run("needle",C%("\n".join(L)+"\n\nThe text above contains three notes with a RED, a GREEN and a BLUE code. Give the three codes."),120); show("needle"); print(f"{label:14s} codes found {sum(c in r['content'] for c in codes)}/3",flush=True)
if "long4" in modes:
    Q=("Summarise what each file does.","List the ten most important functions and explain each in one sentence.","Write a Python script that parses these files and counts the functions in each. Code only.","Explain to a new developer how the parts work together, in plain prose.","Which bugs or risks do you see? Quote the lines.","Write unit tests in C++ for three functions of your choice.")
    doc=TL[0][1].split("\n",1)[1].split("<|im_end|>")[0]; v=[]
    for i,q in enumerate(Q):
        b=json.dumps(dict(prompt=C%(doc+"\n\n"+q),n_predict=200,temperature=0,top_k=1,seed=1,cache_prompt=True,ignore_eos=True)).encode()
        t=json.load(urllib.request.urlopen(urllib.request.Request(url+"/completion",b,{"Content-Type":"application/json"}),timeout=800))["timings"]
        d=dict(n_in=t["prompt_n"],n=t["predicted_n"],pp=round(t["prompt_per_second"],1),tg=round(t["predicted_per_second"],2),ms=t["predicted_ms"],acc=round(t.get("draft_n_accepted",0)/max(1,t.get("draft_n",0)),2)); o[f"q{i}"]=d; v.append(d)
    print(f"{label:14s} 6 x 19K   write {1000*sum(d['n'] for d in v)/sum(d['ms'] for d in v):.2f} (median {st.median(d['tg'] for d in v):.2f})  each",[(d["n_in"],d["tg"],d["acc"]) for d in v],flush=True)
open(H+"ledger-p2p.jsonl","a").write(json.dumps(o)+"\n")

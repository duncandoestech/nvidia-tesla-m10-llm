#!/usr/bin/env python3
"""Greedy server bench: code, prose, ~19K-token read. Prints prefill and decode from llama-server timings.
usage: bench-srv.py URL LABEL [quick]   Appends one JSON line per run to ~/opt/ledger.jsonl"""
import json,sys,time,urllib.request,hashlib,os,glob
url,label=sys.argv[1],sys.argv[2]; quick='quick' in sys.argv[3:]
def post(p,n):
    b=json.dumps(dict(prompt=p,n_predict=n,temperature=0,top_k=1,seed=1,cache_prompt=False,ignore_eos=True)).encode()
    r=urllib.request.Request(url+'/completion',b,{'Content-Type':'application/json'})
    return json.load(urllib.request.urlopen(r,timeout=1800))
C='<|im_start|>user\n%s<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'
code=C%'Write a complete Python module with a class LRUCache (get, put, delete, resize, iteration in recency order), full type hints, docstrings, and a pytest test file covering every method.'
prose=C%'Write a detailed, vivid short story about a lighthouse keeper who finds a letter in a bottle from her future self.'
src=''.join('\n### '+f+'\n'+open(f,errors='replace').read() for f in sorted(glob.glob(os.path.expanduser('~/opt/src/llama.cpp/src/llama-*.cpp')))[:12])
long_=C%('Read this source code, then summarise what each file does.\n'+src[:66000])
out=dict(label=label,t=time.strftime('%F %T'))
for name,p,n in [('code',code,192),('prose',prose,192)]+([] if quick else [('read19k',long_,96)]):
    r=post(p,n); t=r['timings']; h=hashlib.sha256(r['content'].encode()).hexdigest()[:10]
    d=dict(n_in=t['prompt_n'],pp=round(t['prompt_per_second'],1),tg=round(t['predicted_per_second'],2),sha=h)
    if t.get('draft_n'): d['acc']=round(t['draft_n_accepted']/t['draft_n'],2)
    out[name]=d; print(f"{label:22s} {name:8s} in {d['n_in']:6d}  prefill {d['pp']:7.1f}  decode {d['tg']:6.2f}  {d.get('acc','')}  {h}  {r['content'][:60]!r}",flush=True)
open(os.path.expanduser('~/opt/ledger.jsonl'),'a').write(json.dumps(out)+'\n')

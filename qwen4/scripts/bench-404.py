#!/usr/bin/env python3
"""bench-404.py URL LABEL [long]: greedy, code / prose / file edit / 4 HumanEval+ tasks; tok/s, acceptance, hash. Ledger ~/opt/ledger404.jsonl"""
import json,sys,time,urllib.request,hashlib,os
url,label=sys.argv[1:3]; long_='long' in sys.argv[3:]; H=os.path.expanduser('~/opt/')
def post(p,n,ign=False):
    b=json.dumps(dict(prompt=p,n_predict=n,temperature=0,top_k=1,seed=1,cache_prompt=False,ignore_eos=ign)).encode()
    return json.load(urllib.request.urlopen(urllib.request.Request(url+'/completion',b,{'Content-Type':'application/json'}),timeout=800))
C='<|im_start|>user\n%s<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'
src=open(H+'bench-srv.py').read()
T=[('code',C%'Write a complete Python module with a class LRUCache (get, put, delete, resize, iteration in recency order), full type hints, docstrings, and a pytest test file covering every method.',192,True),
('prose',C%'Write a detailed, vivid short story about a lighthouse keeper who finds a letter in a bottle from her future self.',192,True),
('edit',C%('Rename the function post to send_request everywhere in this file and change nothing else. Answer with the whole file in one code block.\n```python\n'+src+'\n```'),900,False)]
for i,l in enumerate(open(H+'tasks404.jsonl')):
    if i in (0,5,12,20): d=json.loads(l); T.append((f'he{i}',C%('Complete this function. Answer with the whole function in one code block.\n```python\n'+(d.get('prompt') or d['p'])+'\n```'),400,False))
if long_: T=[('read19k',C%('Read this source code, then summarise what each file does.\n'+''.join('\n### '+f+'\n'+open(H+'src/llama.cpp/src/'+f,errors='replace').read() for f in sorted(x for x in os.listdir(H+'src/llama.cpp/src') if x.startswith('llama-') and x.endswith('.cpp'))[:12])[:66000]),96,True)]
if not long_: post(C%"Write a Python class for a priority queue with a heap, with docstrings.",160,True); post(C%"Tell a short story about a dog.",100,True)   # warm-up, not counted
out=dict(label=label,t=time.strftime('%F %T')); s=[]
for name,p,n,ign in T:
    r=post(p,n,ign); t=r['timings']; d=dict(n=t['predicted_n'],pp=round(t['prompt_per_second'],1),tg=round(t['predicted_per_second'],2),sha=hashlib.sha256(r['content'].encode()).hexdigest()[:8])
    if t.get('draft_n'): d['acc']=round(t['draft_n_accepted']/t['draft_n'],2)
    if name=='edit':
        c=r['content']; b=c.split('```python\n')[-1].rsplit('```',1)[0].strip(); d['right']=b==src.replace('post(','send_request(').strip()
    out[name]=d; s.append(f"{name} {d['tg']}({d.get('acc','-')}) {d['sha']}"+(f" right={d['right']}" if 'right' in d else '')+(f" read {d['pp']}" if long_ else ''))
print(f"{label:16s} "+' | '.join(s),flush=True); open(H+'ledger404.jsonl','a').write(json.dumps(out)+'\n')

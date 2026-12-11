#!/usr/bin/env python3
"""Inkling A/B probe: streaming chat requests against :8080, client-side numbers (time to first token = reading, tokens/s
after it = writing). usage: probe.py LABEL OUT.jsonl. Each prompt starts with a unique nonce, so nothing is cached."""
import json, random, sys, time, urllib.request, uuid
URL = "http://127.0.0.1:8080/v1/chat/completions"
label, out = sys.argv[1], sys.argv[2]
rng = random.Random(1234)
WORDS = ("engine card cache token layer expert router window kernel buffer stream copy prefill decode draft accept "
         "server client socket thread queue batch slot memory page block tensor shard index offset vector matrix "
         "river mountain forest harbor village market bridge lantern garden winter summer autumn signal").split()
def filler(n_words):
    lines = []
    for i in range(n_words // 12):
        lines.append(f"{i:06d}: " + " ".join(rng.choice(WORDS) for _ in range(12)) + f" #{rng.randint(0, 99999)}")
    return "\n".join(lines)
DOCS = {"30k": filler(21000), "120k": filler(84000)}
TESTS_ALL = [
  ("fresh", "Write a 900-word short story about a lighthouse keeper who repairs an old radio. Plain prose, no headings.", 1200),
  ("read30k", DOCS["30k"] + "\n\nAbove is a log. In about 250 words, describe what kinds of words it contains and how the lines are numbered.", 400),
  ("read120k", DOCS["120k"] + "\n\nAbove is a log. In about 250 words, describe what kinds of words it contains and how the lines are numbered.", 400),
]
def run(name, prompt, max_tokens):
    body = {"model": "inkling2-mini", "stream": True, "temperature": 0, "max_tokens": max_tokens,
            "stream_options": {"include_usage": True},
            "messages": [{"role": "user", "content": f"[{uuid.uuid4().hex}]\n" + prompt}]}
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    timings = {}; t0 = time.time(); tf = None; n = 0; usage = None; text = []
    with urllib.request.urlopen(req, timeout=3600) as r:
        for raw in r:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:") or line == "data: [DONE]": continue
            d = json.loads(line[5:])
            if d.get("usage"): usage = d["usage"]
            if d.get("timings"): timings = d["timings"]
            for c in d.get("choices") or []:
                delta = c.get("delta") or {}
                piece = (delta.get("content") or "") + (delta.get("reasoning_content") or delta.get("reasoning") or "")
                if piece:
                    if tf is None: tf = time.time()
                    n += 1; text.append(piece)
    t1 = time.time()
    gen = (usage or {}).get("completion_tokens") or n
    res = {"label": label, "test": name, "prompt_tokens": (usage or {}).get("prompt_tokens"), "gen_tokens": gen,
           "chunks": n, "ttft_s": round((tf or t1) - t0, 2), "write_s": round(t1 - (tf or t1), 2),
           "write_tps": round(gen / max(1e-6, t1 - (tf or t1)), 1),
           "read_tps": round(((usage or {}).get("prompt_tokens") or 0) / max(1e-6, (tf or t1) - t0), 1),
           "srv_read_tps": round(timings.get("prompt_per_second") or 0, 1), "srv_write_tps": round(timings.get("predicted_per_second") or 0, 1),
           "draft": "%s/%s" % (timings.get("draft_n_accepted"), timings.get("draft_n")), "head": "".join(text)[:160]}
    print(json.dumps(res), flush=True)
    open(out, "a").write(json.dumps(res) + "\n")
TESTS = TESTS_ALL[2:3]
for name, prompt, mt in TESTS:
    run(name, prompt, mt)

#!/usr/bin/env python3
"""smoke.py LABEL [PORT]: one fixed greedy request (no nonce), prints timings and the text; appends to smoke.jsonl."""
import json, sys, time, urllib.request
label = sys.argv[1]; port = sys.argv[2] if len(sys.argv) > 2 else "18080"
body = {"model": "inkling2-mini", "temperature": 0, "max_tokens": 200, "reasoning_effort": "none",
        "messages": [{"role": "user", "content": "Explain in three short paragraphs how a lighthouse lens concentrates light."}]}
req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
t0 = time.time()
with urllib.request.urlopen(req, timeout=900) as r:
    d = json.loads(r.read())
t = d.get("timings", {}); m = d["choices"][0]["message"]
text = (m.get("reasoning_content") or "") + "|||" + (m.get("content") or "")
res = {"label": label, "wall_s": round(time.time() - t0, 1), "write_tps": round(t.get("predicted_per_second") or 0, 2),
       "read_tps": round(t.get("prompt_per_second") or 0, 1), "n": t.get("predicted_n"), "text": text}
print(json.dumps(res)); open("/data/inkling2/m10-4x/smoke.jsonl", "a").write(json.dumps(res) + "\n")

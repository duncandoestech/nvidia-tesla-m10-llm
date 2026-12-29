"""Move clock: a relay between Hermes and the model server (127.0.0.1:8090). It passes requests on unchanged, but limits the
thinking per answer to LIMIT tokens. If the time is up, the model gets its own notes back and must answer at once, without
more thinking. The relay never looks at the game and adds nothing about it."""
import copy, json, os, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
UP = os.environ.get("UP", "http://127.0.0.1:8080"); LIMIT = int(os.environ.get("LIMIT", 5000)); LOG = "/tmp/clock.log"

def post(d):
    r = urllib.request.Request(UP + "/v1/chat/completions", json.dumps(d).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=400))

def answer(d):
    d = copy.deepcopy(d); d.pop("stream", None); d.pop("stream_options", None); d.pop("max_completion_tokens", None); d["max_tokens"] = LIMIT
    t = time.time(); r = post(d); c = r["choices"][0]; m = c["message"]; late = False
    if c.get("finish_reason") == "length" and not m.get("tool_calls"):
        late = True; notes = (m.get("reasoning_content") or m.get("reasoning") or m.get("content") or "")[-6000:]
        e = copy.deepcopy(d); e["reasoning_effort"] = "none"; e["max_tokens"] = 400
        for k in ("reasoning", "thinking"): e.pop(k, None)
        e["messages"] = e["messages"] + [{"role": "user", "content": "Time is up for this move. These are your own notes so far:\n<notes>\n" + notes + "\n</notes>\nDecide now with the best option from the notes and make the next tool call immediately."}]
        q = post(e); q["choices"][0]["message"]["reasoning_content"] = notes[-1500:]
        for k in ("completion_tokens", "total_tokens"): q["usage"][k] = q["usage"].get(k, 0) + r["usage"].get(k, 0)
        r = q
    with open(LOG, "a") as f: f.write(f"{time.strftime('%T')} {time.time()-t:.1f}s tokens {r['usage'].get('completion_tokens')} prompt {r['usage'].get('prompt_tokens')} cached {(r['usage'].get('prompt_tokens_details') or {}).get('cached_tokens')} {'TIME UP' if late else 'ok'} {r['choices'][0].get('finish_reason')}\n")
    return r

class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def send(self, code, body, ct="application/json"):
        self.send_response(code); self.send_header("Content-Type", ct); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        try: self.send(200, urllib.request.urlopen(UP + self.path, timeout=20).read())
        except urllib.error.HTTPError as e: self.send(e.code, e.read())
        except Exception as e: self.send(502, json.dumps({"error": {"message": str(e)}}).encode())
    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); out = {}
        if not self.path.endswith("/chat/completions"): return self.send(404, b"{}")
        def work():
            try: out["r"] = answer(d)
            except urllib.error.HTTPError as e: out["e"] = (e.code, e.read())
            except Exception as e: out["e"] = (502, json.dumps({"error": {"message": str(e)}}).encode())
        w = threading.Thread(target=work); w.start()
        if not d.get("stream"):
            w.join(); return self.send(200, json.dumps(out["r"]).encode()) if "r" in out else self.send(*out["e"])
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.send_header("Connection", "close"); self.end_headers(); self.close_connection = True
        def ev(x): self.wfile.write(b"data: " + (x if isinstance(x, bytes) else json.dumps(x).encode()) + b"\n\n"); self.wfile.flush()
        base = {"id": f"chatcmpl-clock{time.time_ns()}", "object": "chat.completion.chunk", "created": int(time.time()), "model": d.get("model")}
        ch = lambda delta, fin=None: {**base, "choices": [{"index": 0, "delta": delta, "finish_reason": fin}]}
        ev(ch({"role": "assistant", "content": ""}))
        while w.is_alive():
            w.join(3)
            if w.is_alive(): ev(ch({"reasoning_content": " "}))
        if "e" in out: ev(out["e"][1]); return
        r = out["r"]; m = r["choices"][0]["message"]
        if m.get("reasoning_content"): ev(ch({"reasoning_content": m["reasoning_content"]}))
        if m.get("content"): ev(ch({"content": m["content"]}))
        for i, t in enumerate(m.get("tool_calls") or []): ev(ch({"tool_calls": [{"index": i, "id": t["id"], "type": "function", "function": t["function"]}]}))
        ev(ch({}, r["choices"][0].get("finish_reason") or "stop")); ev({**base, "choices": [], "usage": r.get("usage")}); ev(b"[DONE]")

ThreadingHTTPServer(("127.0.0.1", 8090), H).serve_forever()

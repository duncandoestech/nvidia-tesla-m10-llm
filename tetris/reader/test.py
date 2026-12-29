"""usage: test.py learn|score SECONDS   compares the reader with the truth in the window title of testpage.html"""
import json, os, re, subprocess, sys, time, collections
import numpy as np, reader
def title(w):
    o = subprocess.run(["xprop", "-id", w, "-f", "_NET_WM_NAME", "8u", "_NET_WM_NAME"], capture_output=True, text=True).stdout
    m = re.search(r'TETRIS (\{.*\})', o); 
    if not m: return None
    d = json.loads(m.group(1).replace('\\"', '"')); A = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_'; I = '.IOTSZJL'
    d["b"] = "".join(I[A.index(c) // 8] + I[A.index(c) % 8] for c in d["b"]); return d
OFF = os.path.isdir(sys.argv[2]); S = collections.Counter(); bad = []; lib = []; ms = []; seen = set()
def live(sec):
    w = [l.split()[0] for l in subprocess.run(["wmctrl", "-l"], capture_output=True, text=True).stdout.splitlines() if "TETRIS" in l][0]
    pos = reader.window(); T = time.time() + sec; last = None
    while time.time() < T:
        try:
            a = title(w)
            if not a or a["n"] == last: time.sleep(.01); continue
            time.sleep(.15); a = title(w); im = reader.grab(pos); b = title(w)
        except Exception: continue
        if a and b and b["n"] == a["n"]: last = a["n"]; yield a, im
def saved(d, part):
    from PIL import Image
    for k, v in enumerate(json.load(open(d + "/t.json")).values()):
        if k % 2 == part: yield v, np.asarray(Image.open(f"{d}/{v['n']}.png").convert("RGB"), float)
for a, im in (saved(sys.argv[2], int(sys.argv[1] == "score")) if OFF else live(float(sys.argv[2]))):
    seen.add(a["n"])
    if sys.argv[1] == "learn":
        for k, v in (("score", a["s"]), ("level", a["v"]), ("lines", a["l"])):
            g = reader.Digits.glyphs(im, *reader.BOX[k])
            if len(g) != len(f'{v:,}' if k == 'score' else str(v)): S["glyph count off"] += 1; continue
            for d, x in zip(f'{v:,}' if k == 'score' else str(v), g):
                S["glyphs"] += 1
                if all(np.abs(np.array(y) - x).sum() > 1.5 for e, y in lib if e == d): lib.append((d, x.round(2).tolist()))
        continue
    t0 = time.time(); f = reader.read(im); p = reader.split(f) if "grid" in f and a["st"] != "over" else None; ms.append(1000 * (time.time() - t0))
    st = {"playing": "running", "paused": "paused", "over": "game over"}[a["st"]]; S["n " + st] += 1
    def ck(name, ok, info=""):
        S[f"{st}: {name} " + ("ok" if ok else "WRONG")] += 1
        if not ok and len(bad) < 14: bad.append((st, name, info))
    ck("state", f["state"] == st, f["state"]); ck("numbers", (f["score"], f["lines"], f["level"]) == (a["s"], a["l"], a["v"]), str((f["score"], a["s"], f["lines"], a["l"], f["level"], a["v"])))
    if "grid" not in f: continue
    ck("hold+next", (f["hold"], "".join(x or "-" for x in f["next"])) == (a["h"], a["q"]), str((f["hold"], a["h"], f["next"], a["q"])))
    tr = [list(a["b"][(19 - r) * 10:(20 - r) * 10]) for r in range(20)]; full = [r[:] for r in tr]
    for c, r in a["c"] if a['st'] != 'over' else []: full[r][c] = a["t"]
    g = f["grid"]; q = sum(x == "?" for r in g for x in r); S[st + ": hidden cells"] += q
    e = [(r, c, g[r][c], full[r][c]) for r in range(20) for c in range(10) if g[r][c] not in ("?", full[r][c])]
    ck("all cells", not e, str(e[:4]))
    if a["st"] != "over":
        cs = {(c, r) for c, r in a["c"]}
        ck("falling piece", p is not None and p[1] == a["t"] and p[3] == cs, str((p and (round(p[0], 1), p[1], sorted(p[3])), a["t"], sorted(cs))))
if sys.argv[1] == "learn": json.dump(lib, open(os.path.join(reader.HERE, "digits.json"), "w")); print(dict(S), len(lib), "templates", len(seen), "scenes")
else:
    print(len(seen), "scenes", f"{np.median(ms):.0f} ms to read one, {max(ms):.0f} ms worst"); [print("  ", k, v) for k, v in sorted(S.items())]; [print(*x) for x in bad]

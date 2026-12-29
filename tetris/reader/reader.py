"""Tetris screen reader: looks at the screen pixels of the game window only and says what is there.
It never reads the game's code or memory, sends no keys and gives no advice."""
import collections, json, os, re, subprocess, threading, time
import numpy as np
from PIL import ImageGrab

DISPLAY = os.environ.get("DISPLAY", ":1")
W, H = 545, 540                      # the game window size the positions below belong to (page zoom 70 %)
BX, BY, CELL = 167.9, 97.9, 21.0     # left/top edge of the board, cell size
OV = np.array([10, 13, 17.0])        # colour of the 90 % pause overlay
COL = {"I": (62, 199, 224), "O": (242, 193, 78), "T": (176, 133, 224), "S": (95, 201, 126),
       "Z": (239, 106, 106), "J": (91, 156, 245), "L": (240, 149, 79)}
NAME = {"I": "light blue", "O": "yellow", "T": "purple", "S": "green", "Z": "red", "J": "dark blue", "L": "orange"}
SHAPES = {"I": ["....", "####", "....", "...."], "J": ["#..", "###", "..."], "L": ["..#", "###", "..."], "O": ["##", "##"],
          "S": [".##", "##.", "..."], "T": [".#.", "###", "..."], "Z": ["##.", ".##", "..."]}
KEYS = list(COL); PAL = np.array([COL[k] for k in KEYS], float)
HERE = os.path.dirname(os.path.abspath(__file__))


def rot(m): return ["".join(m[len(m) - 1 - y][x] for y in range(len(m))) for x in range(len(m))]
ROTS = {}
for _t, _m in SHAPES.items():
    ROTS[_t] = []
    for _r in range(1 if _t == "O" else 4):
        ROTS[_t].append((_r, [(x, y) for y in range(len(_m)) for x in range(len(_m)) if _m[y][x] == "#"])); _m = rot(_m)


def window():
    out = subprocess.run(["wmctrl", "-l"], capture_output=True, text=True, env={**os.environ, "DISPLAY": DISPLAY}).stdout
    ids = [l.split()[0] for l in out.splitlines() if re.search(r"TETRIS", l)]
    if not ids: raise RuntimeError("no TETRIS window on the screen")
    i = subprocess.run(["xwininfo", "-id", ids[0]], capture_output=True, text=True, env={**os.environ, "DISPLAY": DISPLAY}).stdout
    g = [int(re.search(p + r":\s+(-?\d+)", i).group(1)) for p in ("Absolute upper-left X", "Absolute upper-left Y", "Width", "Height")]
    if g[2:] != [W, H]: raise RuntimeError(f"the game window is {g[2]}x{g[3]}, the reader needs {W}x{H}")
    return g[0], g[1]


def grab(pos):
    return np.asarray(ImageGrab.grab(bbox=(pos[0], pos[1], pos[0] + W, pos[1] + H), xdisplay=DISPLAY).convert("RGB"), float)


def patch(a, x, y, r=2): return a[int(round(y)) - r:int(round(y)) + r + 1, int(round(x)) - r:int(round(x)) + r + 1].reshape(-1, 3)


def which(rgb, bg):
    """piece letter for a colour, by direction from the background colour"""
    v = rgb - bg; P = PAL - bg
    return KEYS[int(np.argmax((P @ v) / (np.linalg.norm(P, axis=1) * (np.linalg.norm(v) + 1e-9))))]


def state_of(a):
    """an overlay always has a wide light-blue button; the title above it tells which one"""
    col = lambda x: (a[120:500, x, 2] > 180) & (a[120:500, x, 1] > 170) & (a[120:500, x, 0] < 110)
    on = [int(y) for y in np.where(col(238) & col(307))[0]]
    if len(on) < 14 or max_run(on) < 14: return "running"
    # blocks have dark gaps between them, the button is one solid bar: some row must be light blue all the way
    r = a[[y + 120 for y in on], 238:308]
    if not ((r[..., 2] > 180) & (r[..., 1] > 170) & (r[..., 0] < 110)).all(1).any(): return "running"
    b = a[int(BY) + 2:int(BY) + 418, int(BX) + 2:int(BX) + 207]
    red = (b[..., 0] > 200) & (b[..., 1] < 120) & (b[..., 2] < 120)
    if red[140:170].sum() > 150: return "game over"
    return "paused" if white_title(b) else "start screen"


def max_run(v):
    best = cur = 1
    for p, q in zip(v, v[1:]): cur = cur + 1 if q == p + 1 else 1; best = max(best, cur)
    return best


def white_title(b):
    """PAUSED is written in near-white capitals across the middle"""
    r = b[175:205]; return bool((r.min(2) > 190).sum() > 150)


class Digits:
    def __init__(self, path=os.path.join(HERE, "digits.json")):
        self.t = [(d, np.array(g, float)) for d, g in json.load(open(path))] if os.path.exists(path) else []

    @staticmethod
    def glyphs(a, x0, y0, x1, y1):
        """the numbers are in a fixed-width font: cut at fixed steps from the left edge"""
        g = np.clip((a[y0:y1, x0:x1].max(2) - 45) / 185, 0, 1); on = np.where(g.max(0) > .3)[0]
        if not len(on): return []
        n = int(round((on[-1] - LEFT + .5) / ADV + .15)); out = []
        for i in range(max(n, 1)):
            s = int(round(LEFT + i * ADV)); out.append(g[:, s:s + 9])
        return out

    def read(self, a, box):
        s = ""
        for g in self.glyphs(a, *box):
            if not self.t: return None
            m = min((np.abs(t - g).sum(), d) for d, t in self.t)
            if m[0] > 12: return None
            s += m[1]
        s = s.replace(",", ""); return int(s) if s else None


LEFT, ADV = 3.0, 9.24                # first digit starts 3 px into the box, one character is 9.24 px wide
BOX = {"score": (58, 206, 150, 226), "level": (58, 270, 150, 290), "lines": (58, 304, 150, 324)}
DIG = Digits()


def read(a):
    """one frame -> dict; grid[r][c], r=0 bottom, letters = colour of the block, . empty, ? hidden by the pause text"""
    st = state_of(a); d = {"state": st}
    for k, b in BOX.items(): d[k] = DIG.read(a, b)
    if st == "start screen": return d
    dim = st in ("paused", "game over"); bg = np.array([12, 15, 20.0])
    cell = np.zeros((20, 10, 3)); edge = np.zeros((20, 10))
    b = (a - .9 * OV) / .1 if dim else a
    grid = [["."] * 10 for _ in range(20)]; hid = np.zeros((20, 10), bool)
    for r in range(20):
        for c in range(10):
            x, y = BX + CELL * (c + .5), BY + CELL * (19 - r + .5)
            q = patch(a, x, y, 7)
            if dim and q.max() > 62: hid[r, c] = True; grid[r][c] = "?"; continue
            cell[r, c] = np.median(patch(b, x, y, 3), 0)
            if cell[r, c].max() - cell[r, c].min() > 55: grid[r][c] = which(cell[r, c], bg)
            else:
                m = np.median(patch(b, x, y, 3), 0)      # an outline has all four sides, a border line or text only one
                edge[r, c] = sorted((patch(b, x + dx, y + dy, 1).mean(0) - m).max() for dx, dy in ((-8, 0), (8, 0), (0, -8), (0, 8)))[1]
    d.update(grid=grid, hid=hid, ghost=edge > (14 if not dim else 18), dim=dim)
    bgp = np.median(a[100:108, 395:400].reshape(-1, 3), 0)
    def mini(x0, y0, x1, y1):
        p = a[y0:y1, x0:x1].reshape(-1, 3); ch = p.max(1) - p.min(1); k = p[ch > 28]
        return which(np.median(k, 0), np.array([22, 27, 34.0])) if len(k) > 40 else None
    d["hold"] = mini(60, 122, 148, 170); d["next"] = [mini(396, y - 20, 488, y + 20) for y in (147, 200, 253)]
    return d


def split(d):
    """find the falling piece: the one place where a piece of that colour, dropped straight down, explains the hollow outline"""
    g = d["grid"]; best = None
    for t, rots in ROTS.items():
        if not any(t in row for row in g): continue
        for r, cs in rots:
            for px in range(-2, 9):
                for py in range(-2, 20):
                    vis = [(px + x, 19 - py - y) for x, y in cs]          # column, row from the bottom
                    if any(c < 0 or c > 9 or q < 0 for c, q in vis): continue
                    on = [(c, q) for c, q in vis if q < 20]
                    if len(on) < 2 or any(g[q][c] not in (t, "?") for c, q in on) or sum(g[q][c] == t for c, q in on) < 2: continue
                    s = set(on); free = lambda c, q: q >= 0 and (q > 19 or (c, q) in s or g[q][c] in ".?")
                    k = 0
                    while all(free(c, q - k - 1) for c, q in vis): k += 1
                    gh = {(c, q - k) for c, q in vis if q - k < 20} - s if k else set()
                    seen = {(c, q) for q in range(20) for c in range(10) if d["ghost"][q][c]}
                    chk = {x for x in gh if not d["hid"][x[1]][x[0]]}
                    sc = 3 * len(chk & seen) - 3 * len(chk - seen) - 2 * len(seen - gh) + (0 if k else -4) + .6 * len(on) + .05 * max(q for _, q in on) \
                        - .5 * sum(g[q][c] == "?" for c, q in on)
                    if best is None or sc > best[0]: best = (sc, t, r, s, k, px)
    return best


def spawned(d):
    """fallback when the outline is hidden: a piece in its starting position at the very top"""
    g = d["grid"]
    for t, rots in ROTS.items():
        px = 4 if t == "O" else 3
        on = [(px + x, 20 - y) for x, y in rots[0][1] if 20 - y < 20]
        if all(g[r][c] == t for c, r in on) and sum(x != "." for x in g[19]) == len(on) and all(g[18][c] == "." for c, _ in on): return (0, t, 0, set(on), 1, px)
    return None


class Eyes:
    """keeps the latest different pictures of the window, so that cells behind the PAUSED sign can be taken from a bright
    picture of the same situation (same score, lines, next pieces and hold). If there is none they stay '?'."""
    def __init__(self): self.ring = collections.deque(maxlen=90); self.used = 0; self.on = False

    def watch(self):
        self.used = time.time()
        if not self.on: self.on = True; threading.Thread(target=self.loop, daemon=True).start()

    def loop(self):
        last = None; pos = None; t = 0
        while time.time() - self.used < 180:
            try:
                if time.time() - t > 5: pos = window(); t = time.time()
                f = np.asarray(ImageGrab.grab(bbox=(pos[0], pos[1], pos[0] + W, pos[1] + H), xdisplay=DISPLAY).convert("RGB"))[80:530]
                if last is None or np.abs(f[::3, ::3].astype(int) - last).max() > 12: self.ring.append(f); last = f[::3, ::3].astype(int)
                time.sleep(.004)
            except Exception: time.sleep(1); t = 0
        self.on = False

    @staticmethod
    def settled(f, b): return [["." if (c, r) in b[3] else f["grid"][r][c] for c in range(10)] for r in range(20)]

    def look(self):
        f = read(grab(window())); self.watch()
        if "grid" not in f: return f
        clearing = any(all(x not in ".?" for x in r) for r in f["grid"])       # a full row flashes: no piece is falling yet
        b = split(f) if f["state"] != "game over" and not clearing else None
        if f["state"] != "game over" and not clearing and (not b or b[0] < 0): b = spawned(f) or (b if b and b[0] >= -3 else None)
        s = self.settled(f, b) if b else [r[:] for r in f["grid"]]
        if f["state"] == "paused" and any("?" in r for r in s):
            key = lambda d: (d["score"], d["lines"], d["next"], d["hold"])
            for raw in list(self.ring)[::-1][:60]:
                a = np.zeros((H, W, 3)); a[80:530] = raw; g = read(a)
                if g["state"] != "running": continue
                if key(g) != key(f): break
                p = split(g)
                if not p or p[0] < 0: continue
                l = self.settled(g, p)
                if any(s[r][c] != "?" and s[r][c] != l[r][c] for r in range(20) for c in range(10)): continue
                for r in range(20):
                    for c in range(10):
                        if s[r][c] == "?": s[r][c] = l[r][c]
                break
        f.update(stack=s, piece=b); return f


def text(f):
    o = [f"state: {f['state']}   score {f['score']}   lines {f['lines']}   level {f['level']}"]
    if "stack" not in f: return o[0]
    n = lambda t: f"{t} ({NAME[t]})" if t else "none"
    if f["piece"]:
        cs = sorted({c + 1 for c, _ in f["piece"][3]}); o.append(f"current: {n(f['piece'][1])}, in columns {cs[0]}-{cs[-1]}" + (f", rotated {f['piece'][2]}x" if f["piece"][2] else ""))
    elif any(all(x not in ".?" for x in r) for r in f["stack"]): o.append("current: none yet, a full row is just being cleared")
    else: o.append("current: not visible")
    o.append(f"hold: {n(f['hold'])}     next: " + ", ".join(n(t) for t in f["next"]))
    s = f["stack"]; top = max([r for r in range(20) if any(x != "." for x in s[r])], default=-1)
    o.append("stack (columns 1 to 10, # = block):"); o += [f"row {r + 1:2d}  " + "".join("#" if x not in ".?" else x for x in s[r]) for r in range(top, -1, -1)] or ["  empty"]
    o.append("heights 1-10: " + " ".join(str(max([r + 1 for r in range(20) if s[r][c] not in ".?"], default=0)) for c in range(10)))
    if any("?" in r for r in s): o.append("? = hidden behind the PAUSED sign: run_steps p, p and look again to see it")
    return "\n".join(o)

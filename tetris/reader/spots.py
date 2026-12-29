"""Plain facts about every place where the current piece can land, left to right. No ranking, no advice."""
import re
SH = {"I": ["....", "####", "....", "...."], "J": ["#..", "###", "..."], "L": ["..#", "###", "..."], "O": ["##", "##"], "S": [".##", "##.", "..."], "T": [".#.", "###", "..."], "Z": ["##.", ".##", "..."]}

def cells(t, r):
    m = SH[t]
    for _ in range(0 if t == "O" else r): m = ["".join(m[len(m) - 1 - y][x] for y in range(len(m))) for x in range(len(m))]
    return [(x, -y) for y in range(len(m)) for x in range(len(m)) if m[y][x] == "#"]

def holes(b): return sum(not b[r][c] and any(b[q][c] for q in range(r + 1, len(b))) for r in range(len(b)) for c in range(10))

def land(b, t, r, px):
    """b[row][col] with row 0 at the bottom; px = column of the piece's box -> (board after, rows completed, top height) or None"""
    c = [(x + px, y) for x, y in cells(t, r)]
    if min(x for x, _ in c) < 0 or max(x for x, _ in c) > 9: return None
    z = 23
    while all(y + z - 1 >= 0 and not (y + z - 1 < len(b) and b[y + z - 1][x]) for x, y in c): z -= 1
    n = [q[:] for q in b] + [[0] * 10 for _ in range(26 - len(b))]
    for x, y in c: n[y + z][x] = 1
    k = [q for q in n if not all(q)]
    return k + [[0] * 10 for _ in range(26 - len(k))], len(n) - len(k), max(y for _, y in c) + z + 1

def spots(stack, piece):
    """stack from reader (row 0 = bottom), piece = (y, type, rotation, cells on screen, drop distance, column of its box) -> list of (first, last, covers, completes, top, keys, board after)"""
    t, rot = piece[1], piece[2]; b = [[int(x not in ".?") for x in q] for q in stack]
    now = piece[5]; h0 = holes(b); out = {}
    for d in range(1 if t == "O" else 4):
        for px in range(-3, 10):
            l = land(b, t, (rot + d) % 4, px)
            if not l or str(l[0]) in out: continue
            xs = [x + px for x, _ in cells(t, (rot + d) % 4)]; s = px - now
            keys = [[], ["up"], ["up", "up"], ["z"]][d] + ["left"] * -s + ["right"] * s + ["space"]
            out[str(l[0])] = (min(xs) + 1, max(xs) + 1, max(0, holes(l[0]) - h0), l[1], l[2], " ".join(keys), l[0])
    return sorted(out.values(), key=lambda v: (v[0], v[1], v[5]))

def text(stack, piece):
    return "places for the current piece (left to right, not ranked):\n" + "\n".join(f"columns {a}-{e}: covers {n}, completes {f}, top {h}, keys: {k}" for a, e, n, f, h, k, _ in spots(stack, piece))

#!/usr/bin/env python3
"""Compare two nvrec logs (stock vs nvdriver): class lists, then call-by-call.

Usage: nvrec_diff.py STOCK.log NVDRIVER.log [--all]
"""
import re
import sys


def parse(path):
    recs, cur = [], None
    for line in open(path, errors="replace"):
        if line.startswith("#"):
            m = re.match(r"#(\d+) fd=\d+ esc=0x([0-9a-f]+) size=0x([0-9a-f]+) rc=(-?\d+)(.*)", line)
            cur = {"seq": int(m[1]), "esc": int(m[2], 16), "rc": int(m[4]), "rest": m[5].strip(), "hex": {}}
            c = re.search(r"cmd=0x([0-9a-f]+)", line)
            k = re.search(r"class=0x([0-9a-f]+)", line)
            s = re.search(r"status=0x([0-9a-f]+)", line)
            cur["cmd"] = int(c[1], 16) if c else None
            cur["cls"] = int(k[1], 16) if k else None
            cur["status"] = int(s[1], 16) if s else None
            recs.append(cur)
        elif cur and line.startswith("  "):
            tag, data = line.strip().split("]", 1)
            cur["hex"][tag.split("[")[0].strip()] = data.split()
    return recs


def key(r):
    if r["esc"] == 0x2A:
        return f"CTRL 0x{r['cmd']:08x}"
    if r["esc"] == 0x2B:
        return f"ALLOC 0x{r['cls']:x}"
    return f"ESC 0x{r['esc']:02x}"


def words_le(ws):
    return [int.from_bytes(bytes.fromhex(w), "little") for w in ws]


def class_list(recs):
    for r in recs:
        if r["esc"] == 0x2A and r["cmd"] == 0x00800292 and "pout" in r["hex"]:
            w = words_le(r["hex"]["pout"])
            n = w[0]
            return n, sorted(w[1:1 + n])
    return None, []


def main():
    a, b = parse(sys.argv[1]), parse(sys.argv[2])
    na, ca = class_list(a)
    nb, cb = class_list(b)
    print(f"class list (0x800292): stock {na} classes, nvdriver {nb} classes")
    print("  only stock   :", " ".join(f"{c:#x}" for c in sorted(set(ca) - set(cb))))
    print("  only nvdriver:", " ".join(f"{c:#x}" for c in sorted(set(cb) - set(ca))))
    # Call-by-call: match the i-th occurrence of each key.
    seen_a, seen_b = {}, {}
    idx_a = {}
    for r in a:
        k = key(r)
        seen_a[k] = seen_a.get(k, 0) + 1
        idx_a[(k, seen_a[k])] = r
    print("\nper-call differences (nvdriver order; status, then params out):")
    shown = 0
    for r in b:
        k = key(r)
        seen_b[k] = seen_b.get(k, 0) + 1
        s = idx_a.get((k, seen_b[k]))
        if s is None:
            print(f"  #{r['seq']:4} {k}: not in stock run (status {r['status']})")
            continue
        diffs = []
        if r["status"] != s["status"]:
            diffs.append(f"status stock={s['status']} nvdriver={r['status']}")
        po_s, po_r = s["hex"].get("pout"), r["hex"].get("pout")
        if po_s and po_r and po_s != po_r and k.startswith("CTRL"):
            dw = [i for i, (x, y) in enumerate(zip(po_s, po_r)) if x != y]
            if dw:
                diffs.append(f"pout differs at word(s) {dw[:12]}{'...' if len(dw) > 12 else ''} of {len(po_s)}")
                if "--all" in sys.argv or len(dw) <= 8:
                    for i in dw[:8]:
                        diffs.append(f"    w{i}: stock={po_s[i]} nvdriver={po_r[i]}")
        if diffs:
            shown += 1
            print(f"  #{r['seq']:4} {k} (stock #{s['seq']}):")
            for d in diffs:
                print("      " + d)
    print(f"\n{shown} differing calls")


if __name__ == "__main__":
    main()

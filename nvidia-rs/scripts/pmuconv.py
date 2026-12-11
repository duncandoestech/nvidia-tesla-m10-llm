# Reconstruct the stock RM<->PMU conversation (DMEM bursts + queue regs) from an mmiotrace.
import sys
path, start, end = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
dmemc = None; burst = None; out = []
def flush():
    global burst
    if burst:
        kind, addr, words = burst
        out.append(f"{kind} DMEM {addr:#06x} [{len(words)}] " + " ".join(f"{w:x}" for w in words))
    burst = None
for n, line in enumerate(open(path, errors="ignore"), 1):
    if n < start: continue
    if n > end: break
    f = line.split()
    if len(f) < 6 or not f[4].startswith("0xfd10a"): continue
    rw, reg, val = f[0], int(f[4], 16) - 0xfd000000, int(f[5], 16)
    if reg == 0x10a1c0 and rw == "W":
        flush(); dmemc = val; addr = val & 0xfffc
        burst = ("RD" if val & (1 << 25) else "WR", addr, [])
        continue
    if reg == 0x10a1c4 and burst is not None:
        burst[2].append(val); continue
    if reg in (0x10a1c4,): continue
    flush()
    if reg in range(0x10a4a0, 0x10a4d0) or reg in (0x10a040, 0x10a044, 0x10a000, 0x10a004, 0x10a008):
        out.append(f"L{n} {rw} {reg:#x} = {val:#x}")
flush()
print("\n".join(out))

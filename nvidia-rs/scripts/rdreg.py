import mmap, os, struct, sys, time
dev = sys.argv[1]; regs = [int(r, 16) for r in sys.argv[2].split(",")]; n = int(sys.argv[3]) if len(sys.argv) > 3 else 1
fd = os.open(f"/sys/bus/pci/devices/{dev}/resource0", os.O_RDWR | os.O_SYNC)
m = mmap.mmap(fd, 16 << 20, mmap.MAP_SHARED, mmap.PROT_READ)
def rd(r): return struct.unpack_from("<I", m, r)[0]
if n == 1:
    print(" ".join(f"{r:06x}={rd(r):08x}" for r in regs))
else:
    hits = {r: {} for r in regs}
    for i in range(n):
        for r in regs:
            v = rd(r); hits[r][v] = hits[r].get(v, 0) + 1
        time.sleep(0.001)
    for r in regs:
        top = sorted(hits[r].items(), key=lambda kv: -kv[1])[:5]
        print(f"{r:06x}", " ".join(f"{v:08x}:{c}" for v, c in top))

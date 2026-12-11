#!/usr/bin/env python3
# Read-only: compare VRAM words read through PRAMIN (BAR0 0x700000, window 0x1700) and through
# BAR1 at the same offset. No driver may be bound. Restores 0x1700.
import mmap, os, random, struct, sys
die = sys.argv[1]
p = f"/sys/bus/pci/devices/0000:{die}:00.0"
assert not os.path.exists(p + "/driver"), "driver bound"
f0 = os.open(p + "/resource0", os.O_RDWR | os.O_SYNC); b0 = mmap.mmap(f0, 16 << 20)
f1 = os.open(p + "/resource1", os.O_RDONLY | os.O_SYNC); b1 = mmap.mmap(f1, 256 << 20, mmap.MAP_SHARED, mmap.PROT_READ)
rd0 = lambda a: struct.unpack_from("<I", b0, a)[0]
win0 = rd0(0x1700)
random.seed(int(die, 16))
same = diff = nontriv = 0; ex = []
try:
    print(f"die {die} 0x1704={rd0(0x1704):08x}")
    for i in range(400):
        a = random.randrange(0, (256 << 20) - 64) & ~3
        struct.pack_into("<I", b0, 0x1700, a >> 16)
        rd0(0x1700)
        for k in range(0, 64, 4):
            v0 = rd0(0x700000 + ((a + k) & 0xffff)) if ((a + k) >> 16) == (a >> 16) else None
            if v0 is None: continue
            v1 = struct.unpack_from("<I", b1, a + k)[0]
            if v0 == v1:
                same += 1
                if v0 not in (0, 0xffffffff): nontriv += 1
            else:
                diff += 1
                if len(ex) < 6: ex.append(f"{a + k:#x}: pramin {v0:08x} bar1 {v1:08x}")
finally:
    struct.pack_into("<I", b0, 0x1700, win0)
print(f"same={same} (non-zero/non-ff {nontriv}) diff={diff}")
for e in ex: print("  ", e)

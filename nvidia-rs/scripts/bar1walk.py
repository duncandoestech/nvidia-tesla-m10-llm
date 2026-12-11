#!/usr/bin/env python3
# Read-only walk of a GM107 die's BAR1 page tables (as stock left them). No driver may be bound.
# Formats from nvidia_rs legacy_hal.rs mmu_v1 (gmmuFmtInit*_GM10X). Only write: PRAMIN window 0x1700,
# restored at the end.
import mmap, os, struct, sys
die = sys.argv[1]; span = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x10000000
p = f"/sys/bus/pci/devices/0000:{die}:00.0"
assert not os.path.exists(p + "/driver"), "driver bound"
fd = os.open(p + "/resource0", os.O_RDWR | os.O_SYNC)
m = mmap.mmap(fd, 16 << 20, mmap.MAP_SHARED, mmap.PROT_READ | mmap.PROT_WRITE)
rd = lambda a: struct.unpack_from("<I", m, a)[0]
def wr(a, v): struct.pack_into("<I", m, a, v)
win0 = rd(0x1700); cur = [None]
def vram32(a):
    w = a >> 16
    if cur[0] != w: wr(0x1700, w); cur[0] = w
    return rd(0x700000 + (a & 0xffff))
vram64 = lambda a: vram32(a) | (vram32(a + 4) << 32)
try:
    mmuctl = rd(0x100c80); big = 16 if mmuctl & 1 else 17
    blk = rd(0x1704)
    print(f"die {die} 0x1704={blk:08x} mmuctl={mmuctl:08x} big_shift={big}")
    assert blk & 0x80000000 and (blk >> 28) & 3 == 0, "BAR1 block not bound to VRAM"
    inst = (blk & 0x0fffffff) << 12
    lo, hi = vram32(inst + 0x200), vram32(inst + 0x204)
    lim = vram32(inst + 0x208) | (vram32(inst + 0x20c) << 32)
    pdb = (lo & 0xfffff000) | ((hi & 0xff) << 32)
    print(f"inst={inst:#x} pdb_lo={lo:08x} pdb={pdb:#x} target={lo & 3} limit={lim:#x}")
    assert lo & 3 == 0, "PDB not in VRAM"
    runs = []  # (va_start, va_end, kind) kind: ('id'|'off'|'unmapped'|..., delta)
    def add(va, desc):
        if runs and runs[-1][2] == desc and runs[-1][1] == va: runs[-1][1] = va + 0x1000
        else: runs.append([va, va + 0x1000, desc])
    pde_cov = 1 << (big + 10)
    va = 0
    while va < span:
        pde = vram64(pdb + (va // pde_cov) * 8)
        ab, asm = pde & 3, (pde >> 32) & 3
        addr_big = ((pde >> 4) & (0x01ffffff if ab == 1 else 0x0fffffff)) << 12
        addr_sm = ((pde >> 36) & (0x01ffffff if asm == 1 else 0x0fffffff)) << 12
        pte = 0
        if asm:  # small page table first (4 KiB pages win where present)
            if asm != 1: add(va, ("small-PT-in-sysmem",)); va += 0x1000; continue
            pte = vram64(addr_sm + ((va >> 12) & ((1 << (big - 2)) - 1)) * 8)
        if not (pte & 1) and ab:
            if ab != 1: add(va, ("big-PT-in-sysmem",)); va += 0x1000; continue
            pte = vram64(addr_big + ((va >> big) & 0x3ff) * 8)
            if pte & 1:
                pa = (((pte >> 4) & 0x01ffffff) << 12) + (va & ((1 << big) - 1))
                ap = (pte >> 33) & 3
                add(va, ("big", ap, pa - va, (pte >> 36) & 0xff)); va += 0x1000; continue
        if pte & 1:
            ap = (pte >> 33) & 3
            pa = ((pte >> 4) & (0x01ffffff if ap < 2 else 0x0fffffff)) << 12
            add(va, ("small", ap, pa - va, (pte >> 36) & 0xff))
        else:
            add(va, ("unmapped",))
        va += 0x1000
    for s, e, d in runs:
        if d[0] in ("big", "small"):
            print(f"  {s:#010x}-{e - 1:#010x} {d[0]:5s} aperture={d[1]} phys=va{d[2]:+#x} kind={d[3]:#x}")
        else:
            print(f"  {s:#010x}-{e - 1:#010x} {d[0]}")
finally:
    wr(0x1700, win0)
    m.close(); os.close(fd)

#!/usr/bin/env python3
"""Scan NVIDIA 580.178.04 nv-kernel.o_binary for packed firmware descriptors and report
which decode to GR netlists (header: version, region count, then {id, size, offset}).
Usage: scan_netlists.py nv-kernel.o_binary OUTDIR"""
import hashlib, struct, sys, zlib, json
from pathlib import Path
source = Path(sys.argv[1]).read_bytes()
e_shoff, = struct.unpack_from("<Q", source, 40)
e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", source, 58)
def _sh(idx):
    return struct.unpack_from("<IIQQQQIIQQ", source, e_shoff + idx * e_shentsize)
shstr_off = _sh(e_shstrndx)[4]
secs = {}
for idx in range(e_shnum):
    s = _sh(idx)
    end = source.index(b"\0", shstr_off + s[0])
    secs[source[shstr_off + s[0]:end].decode()] = (idx, s)
_, symtab = secs[".symtab"]
sym_off, sym_ent = symtab[4], symtab[9]
regions = {}
for name, base in ((".data", 0x00f7e890), (".rodata", 0x0111d660)):
    idx, s = secs[name]
    regions[idx] = (base, source[s[4]:s[4] + s[5]])
pointers = {}
for rname, tname in ((".rela.data", ".data"), (".rela.rodata", ".rodata")):
    _, rs = secs[rname]
    tidx, _ = secs[tname]
    tbase = regions[tidx][0]
    for off in range(rs[4], rs[4] + rs[5], rs[9]):
        r_off, r_info, r_add = struct.unpack_from("<QQq", source, off)
        if (r_info & 0xffffffff) == 1:
            r_sym = r_info >> 32
            _, _, _, st_shndx, st_val, _ = struct.unpack_from("<IBBHQQ", source, sym_off + r_sym * sym_ent)
            if st_shndx in regions:
                pointers[tbase + r_off] = regions[st_shndx][0] + st_val + r_add


def read(address, length):
    for base, data in regions.values():
        if base <= address and address + length <= base + len(data):
            return bytes(data[address - base:address - base + length])
    raise SystemExit(f"{address:#x}+{length:#x} is outside the object's data sections")


def word(a):
    return struct.unpack("<I", read(a, 4))[0]

out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
found = []
for ptr_at in sorted(pointers):
    d = ptr_at - 8
    try:
        dsz, ssz, flags = word(d), word(d + 4), word(d + 0x10)
    except SystemExit:
        continue
    if not (16 <= dsz <= 4 << 20 and 8 <= ssz <= 4 << 20 and flags < 0x100):
        continue
    try:
        stored = read(pointers[ptr_at], ssz)
        data = zlib.decompressobj(-15).decompress(stored) if flags & 1 else stored
    except (Exception, SystemExit):
        continue
    if len(data) < 32:
        continue
    ver, nreg = struct.unpack_from("<II", data, 0)
    if not (4 <= nreg <= 64) or 8 + 12 * nreg > len(data):
        continue
    regs = [struct.unpack_from("<III", data, 8 + 12 * i) for i in range(nreg)]
    if not all(o + s <= max(len(data), dsz) and o >= 8 + 12 * nreg - 4 for (_, s, o) in regs):
        continue
    ids = [r[0] for r in regs]
    if 0 not in ids or 1 not in ids:
        continue
    info = {"descriptor": hex(d), "decoded": len(data), "version": ver, "regions": nreg,
            "ids": ids, "sha": hashlib.sha256(data).hexdigest()[:16]}
    # region 15 (MAJORV) / 16 (NETLIST_NUM) carry the chip netlist identity in nvgpu's numbering
    for rid, sz, off in regs:
        if rid in (15, 16, 17) and sz == 4:
            info[f"r{rid}"] = hex(struct.unpack_from("<I", data, off)[0])
    found.append(info)
    (out / f"netlist-{d:x}.bin").write_bytes(data)
for f in found:
    print(json.dumps(f))

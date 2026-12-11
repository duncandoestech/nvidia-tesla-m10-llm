import mmap, os, struct, sys
for d in sys.argv[1:]:
    for r in ("resource0", "resource1", "resource3"):
        p = f"/sys/bus/pci/devices/0000:{d}:00.0/{r}"
        fd = os.open(p, os.O_RDONLY | os.O_SYNC)
        m = mmap.mmap(fd, 4096, mmap.MAP_SHARED, mmap.PROT_READ)
        w = struct.unpack("<4I", m[0:16])
        print(d, r, " ".join(f"{x:08x}" for x in w))
        m.close(); os.close(fd)

import mmap, os, struct, sys
fd = os.open(f"/sys/bus/pci/devices/{sys.argv[1]}/resource0", os.O_RDONLY | os.O_SYNC)
mm = mmap.mmap(fd, 16 << 20, mmap.MAP_SHARED, mmap.PROT_READ)
print(" ".join(f"{r}={struct.unpack_from('<I', mm, int(r, 16))[0]:08x}" for r in sys.argv[2:]))

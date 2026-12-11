import struct, sys
d = open(sys.argv[1], "rb").read()
n = struct.unpack_from("<I", d, 4)[0]
for i in range(n):
    rid, sz, off = struct.unpack_from("<III", d, 8 + 12 * i)
    if rid == 6:
        for j in range(sz // 8):
            a, v = struct.unpack_from("<II", d, off + 8 * j)
            print(f"{a:x} {v:08x}")

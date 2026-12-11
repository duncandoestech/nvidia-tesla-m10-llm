import struct, sys
for p in sys.argv[1:]:
    d = open(p, "rb").read()
    n = struct.unpack_from("<I", d, 4)[0]
    regs = {struct.unpack_from("<III", d, 8 + 12 * i)[0]: struct.unpack_from("<III", d, 8 + 12 * i)[1:] for i in range(n)}
    print(p.split("/")[-1], len(d), "fecs i/d", regs[1][0], regs[0][0], "gpccs i/d", regs[3][0], regs[2][0],
          "nonctx", regs.get(6, (0,))[0] // 8, "bundle", regs[4][0] // 8, "method", regs[7][0] // 8)

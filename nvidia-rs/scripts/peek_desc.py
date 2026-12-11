import sys, struct, zlib
exec(open(sys.argv[1]).read().split("\ndef word(a):")[0].replace("Path(sys.argv[1])", "Path(sys.argv[2])"))
def word(a): return struct.unpack("<I", read(a, 4))[0]
for d in [int(x, 16) for x in sys.argv[3:]]:
    dsz, ssz, flags = word(d), word(d + 4), word(d + 0x10)
    st = read(pointers[d + 8], ssz)
    data = zlib.decompressobj(-15).decompress(st) if flags & 1 else st
    print(hex(d), dsz, ssz, flags, len(data), [hex(x) for x in struct.unpack_from("<16I", data, 0)])

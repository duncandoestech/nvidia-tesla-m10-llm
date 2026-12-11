import sys
path, start, end = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
ops = []
for n, line in enumerate(open(path, errors="ignore"), 1):
    if n < start: continue
    if n > end: break
    f = line.split()
    if len(f) >= 6 and f[0] == "W" and f[4].startswith("0xfd10a"):
        ops.append((int(f[4], 16) - 0xfd000000, int(f[5], 16)))
L = ["/// hwtest 29g: every PMU (0x10a000) register write the stock driver makes between the",
     "/// PMU INIT message and the first FECS method (mmio-mmio2.txt lines %d-%d): the" % (start, end),
     "/// RM<->PMU command conversation (DMEM payloads via 0x10a1c0/1c4, queue heads 0x10a4a0/",
     "/// 0x10a4a4, IRQ clears 0x10a004) verbatim. A write to MSGQ tail 0x10a4cc consumes one",
     "/// PMU message, so the replay waits for MSGQ head != tail before it.",
     "pub static GM107_PMU_RPC_REPLAY: [(u32, u32); %d] = [" % len(ops)]
for k in range(0, len(ops), 4):
    L.append("    " + " ".join("(0x%06x, 0x%08x)," % o for o in ops[k:k+4]))
L.append("];")
open(sys.argv[4], "w").write("\n".join(L) + "\n")
print(len(ops))

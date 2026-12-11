import sys
p = sys.argv[1] + "/src/nvidia/kernel/rmapi_engine.rs"
s = open(p).read()
old = """        if self.rd32(0x40_9800) & 1 == 0 {
            return;
        }
        // Watchdog timeout (no reply expected), then the size queries."""
new = """        if self.rd32(0x40_9800) & 1 == 0 {
            return;
        }
        // M10 exploration: the tail of nouveau gf100_gr_init / the values stock leaves on a
        // GM107: PGRAPH FIFO access on (0x400500) and the FECS exception routing (0x409c24).
        // GR interrupt enables stay off (nvidia_rs has no GR ISR on this path); pending bits
        // in 0x400100 are still visible.
        self.wr32(0x40_0500, 0x0001_0001);
        self.wr32(0x40_9c24, 0x000e_0000);
        note(0x4d39_0017, self.rd32(0x40_0500));
        // Watchdog timeout (no reply expected), then the size queries."""
assert s.count(old) == 1
open(p, "w").write(s.replace(old, new)); print("patched")

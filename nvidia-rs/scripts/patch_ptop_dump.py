import sys
p = sys.argv[1] + "/src/nvidia/kernel/rmapi_engine.rs"
s = open(p).read()
old = "        let bar1_block = self.rd32(0x1704);\n"
new = """        // M10 exploration: dump the PTOP device-info table (engine -> runlist on this chip).
        for i in 0..64u64 {
            let v = self.rd32(0x22700 + 4 * i);
            if v != 0 {
                unsafe { nv_rs_bringup_note(self.pci, 0x4d38_0000 | i as u32, v) };
            }
        }
        let bar1_block = self.rd32(0x1704);
"""
assert s.count(old) == 1
open(p, "w").write(s.replace(old, new)); print("patched")

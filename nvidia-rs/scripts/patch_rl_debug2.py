import sys
p = sys.argv[1] + "/src/nvidia/kernel/rmapi_engine.rs"
s = open(p).read()
old = """            for r in regs {
                let v = self.rd32(r);
                unsafe { nv_rs_bringup_note(self.pci, 0x4d32_0000 | (r as u32 & 0xffff), v) };
            }"""
new = """            for r in regs {
                let v = self.rd32(r);
                unsafe { nv_rs_bringup_note(self.pci, 0x4d32_0000 | (r as u32 & 0xffff), v) };
            }
            // Error codes: BIND_ERROR, SCHED_ERROR, CHSW_ERROR.
            for r in [0x252cu64, 0x254c, 0x256c] {
                let v = self.rd32(r);
                unsafe { nv_rs_bringup_note(self.pci, 0x4d33_0000 | (r as u32 & 0xffff), v) };
            }
            // CCSR of channels 0..15 (inst + state).
            for ch in 0..16u64 {
                let a = self.rd32(0x80_0000 + 8 * ch);
                let b = self.rd32(0x80_0004 + 8 * ch);
                if a != 0 || b != 0 {
                    unsafe {
                        nv_rs_bringup_note(self.pci, 0x4d34_0000 | ch as u32, a);
                        nv_rs_bringup_note(self.pci, 0x4d35_0000 | ch as u32, b);
                    }
                }
            }
            // Runlist entries through the PRAMIN window (save/restore 0x1700).
            let saved = self.rd32(0x1700);
            self.wr32(0x1700, (buf >> 16) as u32);
            let n = core::cmp::min(self.runlist_entries, 12) * 2;
            for i in 0..u64::from(n) {
                let v = self.rd32(0x70_0000 + (buf & 0xffff) + 4 * i);
                unsafe { nv_rs_bringup_note(self.pci, 0x4d36_0000 | i as u32, v) };
            }
            self.wr32(0x1700, saved);"""
assert s.count(old) == 1
s = s.replace(old, new)
s = s.replace("const M10_RL_TRACE: bool = true;", "const M10_RL_TRACE: bool = false;")
open(p, "w").write(s)
print("patched")

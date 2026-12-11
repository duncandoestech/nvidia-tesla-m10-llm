import sys
p = sys.argv[1] + "/src/nvidia/kernel/rmapi_engine.rs"
s = open(p).read()
old = """        self.runlist_flip[rl] ^= 1;
        if cleared {
            status::OK
        } else {
            NvStatus(0x65) // NV_ERR_TIMEOUT
        }"""
new = """        self.runlist_flip[rl] ^= 1;
        if !cleared || M10_RL_TRACE {
            // M10 exploration: dump PFIFO state when a runlist submit does not complete.
            let regs: [u64; 16] = [
                0x200, 0x204, 0x2254, 0x2270, 0x2274, eng_rl_reg, 0x2100, 0x2140, 0x2630, 0x2a00,
                0x2504, 0x2390, 0x2394, 0x40000, 0x40004, 0x2a30,
            ];
            unsafe {
                nv_rs_bringup_note(self.pci, 0x4d31_0000 | (runlist & 0xff), self.runlist_entries);
                nv_rs_bringup_note(self.pci, 0x4d31_0100, buf as u32);
                nv_rs_bringup_note(self.pci, 0x4d31_0101, (buf >> 32) as u32);
            }
            for r in regs {
                let v = self.rd32(r);
                unsafe { nv_rs_bringup_note(self.pci, 0x4d32_0000 | (r as u32 & 0xffff), v) };
            }
        }
        if cleared {
            status::OK
        } else {
            NvStatus(0x65) // NV_ERR_TIMEOUT
        }"""
assert s.count(old) == 1
s = s.replace(old, new)
s = s.replace("const RUNLIST_BASE_REG: u64 = 0x2270;", "const RUNLIST_BASE_REG: u64 = 0x2270;\nconst M10_RL_TRACE: bool = true;", 1)
open(p, "w").write(s)
print("patched")

import sys
p = sys.argv[1] + "/src/nvidia/kernel/rmapi_engine.rs"
s = open(p).read()
# Call site: right after the PTOP dump added by patch_ptop_dump.py (GM107 activation path).
old = "        let bar1_block = self.rd32(0x1704);\n"
new = """        if (self.rd32(0) >> 20) & 0x1f0 == 0x110 {
            self.m10_fecs_boot();
        }
        let bar1_block = self.rd32(0x1704);
"""
assert s.count(old) == 1
s = s.replace(old, new)
# Helpers: appended as a separate impl block on the same type as activate_legacy.
anchor = "    pub fn activate_legacy(\n        &mut self,\n        gpu_id: u32,\n        pci: *mut c_void,\n        profile: &'static LegacyChipProfile,\n        main_ctx_size: u64,\n        vram_bytes: u64,\n    ) {\n        self.gpu_id = gpu_id;"
assert s.count(anchor) == 1
helpers = r'''    /// M10 exploration: load NVIDIA's GM10x FECS/GPCCS ctxsw ucode (non-secure: GM107 has no
    /// ACR) from the 580.178.04 GR netlist through the falcon IMEM/DMEM ports, start both
    /// falcons, wait for init-complete in CTXSW_MAILBOX(0), then ask FECS for the context
    /// image sizes (methods 0x10 / 0x16 / 0x25). Notes: 0x4d39xxxx.
    fn m10_fecs_boot(&mut self) {
        let pci = self.pci;
        let note = |code: u32, value: u32| unsafe { nv_rs_bringup_note(pci, code, value) };
        note(0x4d39_0000, self.rd32(0x409100));
        note(0x4d39_0001, self.rd32(0x41a100));
        note(0x4d39_0002, self.rd32(0x200));
        let (Some(fecs_i), Some(fecs_d), Some(gpccs_i), Some(gpccs_d)) = (
            m10_netlist_region(1),
            m10_netlist_region(0),
            m10_netlist_region(3),
            m10_netlist_region(2),
        ) else {
            note(0x4d39_00ff, 0);
            return;
        };
        note(0x4d39_0003, fecs_i.len() as u32);
        note(0x4d39_0004, gpccs_i.len() as u32);
        self.wr32(0x260, 0);
        self.m10_falcon_load(0x40_9000, fecs_i, fecs_d);
        self.m10_falcon_load(0x41_a000, gpccs_i, gpccs_d);
        self.wr32(0x260, 1);
        self.wr32(0x40_9840, 0xffff_ffff);
        self.wr32(0x41_a10c, 0);
        self.wr32(0x40_910c, 0);
        self.wr32(0x41_a100, 2);
        self.wr32(0x40_9100, 2);
        let mut waited = 0u32;
        while waited < 2_000_000 && self.rd32(0x40_9800) & 1 == 0 {
            unsafe { nv_rs_os_busy_us(20) };
            waited += 20;
        }
        note(0x4d39_0010, self.rd32(0x40_9800));
        note(0x4d39_0011, waited);
        note(0x4d39_0012, self.rd32(0x40_9100));
        note(0x4d39_0013, self.rd32(0x41_a100));
        note(0x4d39_0014, self.rd32(0x40_9804));
        note(0x4d39_0015, self.rd32(0x40_9c18));
        note(0x4d39_0016, self.rd32(0x40_9030));
        if self.rd32(0x40_9800) & 1 == 0 {
            return;
        }
        // Watchdog timeout (no reply expected), then the size queries.
        self.wr32(0x40_9840, 0xffff_ffff);
        self.wr32(0x40_9500, 0x7fff_ffff);
        self.wr32(0x40_9504, 0x21);
        for (i, method) in [0x10u32, 0x16, 0x25].iter().enumerate() {
            self.wr32(0x40_9840, 0xffff_ffff);
            self.wr32(0x40_9500, 0);
            self.wr32(0x40_9504, *method);
            let mut t = 0u32;
            while t < 2_000_000 && self.rd32(0x40_9800) == 0 {
                unsafe { nv_rs_os_busy_us(20) };
                t += 20;
            }
            note(0x4d39_0020 + i as u32, self.rd32(0x40_9800));
            note(0x4d39_0030 + i as u32, t);
        }
    }

    fn m10_falcon_load(&self, base: u64, code: &[u8], data: &[u8]) {
        let word = |bytes: &[u8], off: usize| -> u32 {
            let mut w = [0u8; 4];
            for (k, slot) in w.iter_mut().enumerate() {
                if let Some(&b) = bytes.get(off + k) {
                    *slot = b;
                }
            }
            u32::from_le_bytes(w)
        };
        // DMEM from offset 0, auto-increment on write.
        self.wr32(base + 0x1c0, 0x0100_0000);
        let mut off = 0;
        while off < data.len() {
            self.wr32(base + 0x1c4, word(data, off));
            off += 4;
        }
        // IMEM from offset 0, auto-increment, one tag per 256-byte block.
        self.wr32(base + 0x180, 0x0100_0000);
        let blocks = code.len().div_ceil(256);
        for blk in 0..blocks {
            self.wr32(base + 0x188, blk as u32);
            for j in 0..64 {
                self.wr32(base + 0x184, word(code, blk * 256 + j * 4));
            }
        }
    }

'''
s = s.replace(anchor, helpers + anchor)
# The netlist itself (local experiment only: extracted from the user's own 580.178.04 blob).
glob_anchor = "static GOLDEN_SCRATCH_INST: AtomicU64 = AtomicU64::new(0);"
assert s.count(glob_anchor) == 1
s = s.replace(glob_anchor, glob_anchor + r'''

/// M10 exploration: the GM10x GR netlist (descriptor 0x11482b8 of 580.178.04 nv-kernel.o).
static M10_NETLIST: &[u8] = include_bytes!("/data/nvdriver-m10/netlists/netlist-11482b8.bin");

fn m10_netlist_region(id: u32) -> Option<&'static [u8]> {
    let d = M10_NETLIST;
    let rd = |o: usize| d.get(o..o + 4).map(|b| u32::from_le_bytes([b[0], b[1], b[2], b[3]]));
    let n = rd(4)? as usize;
    for i in 0..n {
        let b = 8 + 12 * i;
        if rd(b)? == id {
            let (size, off) = (rd(b + 4)? as usize, rd(b + 8)? as usize);
            return d.get(off..off + size);
        }
    }
    None
}''')
open(p, "w").write(s)
print("patched")

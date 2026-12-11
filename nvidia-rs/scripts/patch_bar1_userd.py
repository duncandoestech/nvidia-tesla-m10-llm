import sys
root = sys.argv[1]
# 1. Program NV_PFIFO_BAR1_BASE (0x2254) = VALID | BAR1 offset 0 on legacy activation,
#    as the GV100 path does after its FIFO load (fifo_bringup.rs set_bar1_userd_base(1, 0)).
p = root + "/src/nvidia/kernel/rmapi_engine.rs"
s = open(p).read()
old = """        self.gr_ctx_count = 2;
        if let Some(ctx_vram) = self.alloc_vram(main_sz, 0x1000) {
            self.pramin_zero(ctx_vram, main_sz);
            self.gr_ctx_vram = ctx_vram;
        }
        self.active = true;
    }"""
new = """        self.gr_ctx_count = 2;
        if let Some(ctx_vram) = self.alloc_vram(main_sz, 0x1000) {
            self.pramin_zero(ctx_vram, main_sz);
            self.gr_ctx_vram = ctx_vram;
        }
        // M10 exploration: channels with RM-owned USERD (chid * 512 at VRAM 0, reached through
        // BAR1 in physical mode) need NV_PFIFO_BAR1_BASE valid, or PFIFO raises BIND_ERROR 2
        // (SNOOP_WITHOUT_BAR1) and the runlist never leaves PENDING.
        let bar1_block = self.rd32(0x1704);
        unsafe { nv_rs_bringup_note(self.pci, 0x4d37_1704, bar1_block) };
        self.wr32(0x2254, 0x1000_0000);
        let readback = self.rd32(0x2254);
        unsafe { nv_rs_bringup_note(self.pci, 0x4d37_2254, readback) };
        self.active = true;
    }"""
assert s.count(old) == 1, "engine anchor"
s = s.replace(old, new)
open(p, "w").write(s)
# 2. Keep the user video heap clear of the USERD slots (2048 channels * 512 B = 1 MiB).
p = root + "/src/nvidia/kernel/rmapi_node.rs"
s = open(p).read()
old = """            facts.video = Some(nv_rs_core::rmapi::memory::VideoRegion {
                base: 0,
                last: user_top.saturating_sub(1),
            });"""
new = """            // M10 exploration: VRAM [0, 1 MiB) holds the BAR1 USERD slots (chid * 512).
            facts.video = Some(nv_rs_core::rmapi::memory::VideoRegion {
                base: 0x10_0000,
                last: user_top.saturating_sub(1),
            });"""
assert s.count(old) == 1, "node anchor"
s = s.replace(old, new)
open(p, "w").write(s)
print("patched")

import sys
p = sys.argv[1] + "/src/nvidia/src/gpu/legacy_hal.rs"
s = open(p).read()
old = """        let w0 = 1u32
            | (((timeslice_timeout as u32) & 0xf) << 8)
            | (((timeslice_scale as u32) & 0xf) << 12)
            | ((tsg_length as u32) << 16);
        let w1 = tsg_id & 0x0fff;
        [w0, w1]"""
new = """        // M10 exploration: the Kepler..Pascal NV_RAMRL TSG entry, as nouveau
        // gk110_runl_insert_cgrp and nvgpu hw_ram_gm20b.h define it:
        // word0 = ID[11:0] | TYPE_TSG (bit 13) | TIMESLICE_SCALE[17:14] |
        //         TIMESLICE_TIMEOUT[25:18] | TSG_LENGTH[31:26]; word1 = 0.
        // The previous encoding raised PFIFO SCHED_ERROR 0x20 (BAD_TSG) on a GM107.
        let w0 = (tsg_id & 0x0fff)
            | 0x2000
            | (((timeslice_scale as u32) & 0xf) << 14)
            | ((timeslice_timeout as u32) << 18)
            | (((tsg_length as u32) & 0x3f) << 26);
        [w0, 0]"""
assert s.count(old) == 1
open(p, "w").write(s.replace(old, new))
print("patched")

import sys
p = sys.argv[1] + "/src/nvidia/src/rmapi/gpu.rs"
s = open(p).read()
def edit(old, new):
    global s
    assert s.count(old) == 1, old[:50]
    s = s.replace(old, new)
# Responses recorded from stock 580.196.07 on a Tesla M10 die (GM107, BOOT42 arch 0x110),
# data/recordings/stock-580.196.07-vm-cuprobe.log in the nvdriver-m10 notes repo.
edit("""            CMD_CE_ALL_CAPS => match gpu.ce {""",
"""            // M10 exploration: GM107 has CE0 (GRCE) and CE2 only; stock lists present=0x5.
            CMD_CE_ALL_CAPS if gpu.arch()[0] == 0x110 => {
                clear(params);
                if params.len() < 0x84 {
                    return status::INVALID_PARAM_STRUCT;
                }
                params[0] = 0x60;
                params[1] = 0x03;
                params[4] = 0x61;
                params[5] = 0x03;
                params[0x80] = 0x05;
                status::OK
            }
            CMD_CE_ALL_CAPS => match gpu.ce {""")
edit("""            CMD_ENGINES => {
                let stage = gpu.engine_stage();""",
"""            // M10 exploration: stock GM107 engine list: GR, CE0, CE2, and 0x13/0x1b/0x22/0x26.
            CMD_ENGINES if gpu.arch()[0] == 0x110 => {
                clear(params);
                const GM107: [u32; 8] = [7, 0x01, 0x09, 0x0b, 0x13, 0x1b, 0x22, 0x26];
                for (i, &w) in GM107.iter().enumerate() {
                    put(params, 4 * i, w);
                }
                status::OK
            }
            CMD_ENGINES => {
                let stage = gpu.engine_stage();""")
edit("""            CMD_GR_CAPS_V2 => match &gpu.gr_fs {""",
"""            // M10 exploration: stock GM107 GR caps (48 bytes).
            CMD_GR_CAPS_V2 if gpu.arch()[0] == 0x110 && gpu.gr_fs.is_some() => {
                clear(params);
                const GM107: [u32; 12] = [
                    0x0000_2eb0, 0x0100_0000, 0x1000_0000, 0x1000_0800, 0x0080_0010, 0x0000_801c,
                    0, 0, 0, 0, 1, 0,
                ];
                for (i, &w) in GM107.iter().enumerate() {
                    if 4 * i + 4 <= params.len() {
                        put(params, 4 * i, w);
                    }
                }
                status::OK
            }
            CMD_GR_CAPS_V2 => match &gpu.gr_fs {""")
edit("""            CMD_GPU_ECC_STATUS => {
                clear(params);""",
"""            // M10 exploration: the M10 has no ECC; stock answers NOT_SUPPORTED.
            CMD_GPU_ECC_STATUS if gpu.arch()[0] == 0x110 => status::NOT_SUPPORTED,
            CMD_GPU_ECC_STATUS => {
                clear(params);""")
open(p, "w").write(s)
print("patched")

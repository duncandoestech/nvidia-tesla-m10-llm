import sys
root = sys.argv[1]
def edit(path, old, new):
    p = root + path; s = open(p).read()
    assert s.count(old) == 1, (path, old[:60]); open(p, "w").write(s.replace(old, new))
# 1. GM107 engine -> runlist, decoded from its PTOP device info (data/gm107-ptop.txt):
#    GR rl0, CE2 (GRCE) rl0, CE0 rl4, and the video/security engines on rl1..3.
edit("/src/nvidia/kernel/rmapi_engine.rs",
"""    fn engine_runlist(&mut self, _gpu: u32, engine: u32) -> Option<u32> {
""",
"""    fn engine_runlist(&mut self, _gpu: u32, engine: u32) -> Option<u32> {
        // M10 exploration: GM107 (BOOT0[28:20] = 0x117) PTOP device info.
        if (self.rd32(0) >> 20) & 0x1f0 == 0x110 {
            return match engine {
                1 | 0x0b => Some(0),
                9 => Some(4),
                0x13 => Some(1),
                0x1b => Some(2),
                0x26 => Some(3),
                _ => None,
            };
        }
""")
# 2. A copy object without parameters on a channel that already has a runlist takes the copy
#    engine on that runlist (the GRCE for a GR channel), as stock does on GM107.
edit("/src/nvidia/src/rmapi/channel.rs",
"""            c if is_copy_class(c) => (ENGDESC_COPY, ENGINE_COPY0),""",
"""            c if is_copy_class(c) => {
                let current = self
                    .channel(request.client, request.parent)
                    .filter(|ch| ch.runlist_set)
                    .map(|ch| ch.runlist);
                let index = current
                    .and_then(|rl| {
                        (0..20u32).find(|&i| engine.engine_runlist(ch_gpu, ENGINE_COPY0 + i) == Some(rl))
                    })
                    .unwrap_or(0);
                (ENGDESC_COPY | index, ENGINE_COPY0 + index)
            }""")
print("patched")

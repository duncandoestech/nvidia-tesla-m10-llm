import sys, re
root = sys.argv[1]
def edit(path, old, new, count=1):
    p = root + path
    s = open(p).read()
    assert s.count(old) == count, (path, old[:60], s.count(old))
    open(p, "w").write(s.replace(old, new))
# 1. GM107 (arch 0x110) advertises KEPLER_CHANNEL_GPFIFO_B (0xa16f), as stock 580 does on a
#    Tesla M10 (class list recorded with nvrec); 0xb06f is GM20x only.
edit("/src/nvidia/src/rmapi/providers/class_db.rs",
     "            0xc36f => Some(0xb06f), // MAXWELL_CHANNEL_GPFIFO_A",
     "            // M10 exploration: stock 580 lists KEPLER_CHANNEL_GPFIFO_B on GM10x.\n"
     "            0xc36f => Some(if arch[0] == 0x110 { 0xa16f } else { 0xb06f }),")
# 2. Channel class constant + RM-owned USERD branch.
edit("/src/nvidia/src/rmapi/channel.rs",
     "pub const CLASS_CHANNEL_MAXWELL: u32 = 0xb06f;",
     "pub const CLASS_CHANNEL_MAXWELL: u32 = 0xb06f;\n/// M10 exploration: KEPLER_CHANNEL_GPFIFO_B, the GM10x channel class.\npub const CLASS_CHANNEL_KEPLER_B: u32 = 0xa16f;")
edit("/src/nvidia/src/rmapi/channel.rs",
     "            if matches!(request.class, CLASS_CHANNEL_MAXWELL | CLASS_CHANNEL_PASCAL) {",
     "            if matches!(\n                request.class,\n                CLASS_CHANNEL_KEPLER_B | CLASS_CHANNEL_MAXWELL | CLASS_CHANNEL_PASCAL\n            ) {")
# 3. Allocation dispatch.
edit("/src/nvidia/src/rmapi/gpu.rs",
     "            | channel::CLASS_CHANNEL_MAXWELL\n            | channel::CLASS_CHANNEL_PASCAL => self.gpfifo_channel(object, params, scope),",
     "            | channel::CLASS_CHANNEL_KEPLER_B\n            | channel::CLASS_CHANNEL_MAXWELL\n            | channel::CLASS_CHANNEL_PASCAL => self.gpfifo_channel(object, params, scope),")
print("patched")

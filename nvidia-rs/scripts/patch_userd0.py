import sys
root = sys.argv[1]
# 1. address-space answer: a channel with internal USERD at slot 0 is still a channel.
p = root + "/src/nvidia/src/rmapi/gpu.rs"
s = open(p).read()
old = """                Some((_, userd)) if userd != 0 => memory::ADDR_SPACE_FBMEM,"""
new = """                // Channel id 0 has USERD at offset 0 (id * 512): 0 is a valid slot.
                Some(_) => memory::ADDR_SPACE_FBMEM,"""
assert s.count(old) == 1; s = s.replace(old, new); open(p, "w").write(s)
# 2. RM_MAP_MEMORY of the channel handle: same.
p = root + "/src/nvidia/src/rmapi/node.rs"
s = open(p).read()
old = """            Kind::Channel => match self.classes.channels.channel_userd(client, handle) {
                Some((gpu, userd)) if userd != 0 => memory::Object {"""
new = """            Kind::Channel => match self.classes.channels.channel_userd(client, handle) {
                // M10 exploration: channel id 0 owns USERD offset 0, a valid slot.
                Some((gpu, userd)) => memory::Object {"""
assert s.count(old) == 1; s = s.replace(old, new); open(p, "w").write(s)
print("patched")

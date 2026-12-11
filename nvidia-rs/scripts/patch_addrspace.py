import sys
p = sys.argv[1] + "/src/nvidia/src/rmapi/gpu.rs"
s = open(p).read()
old = """            // An object without a GPU behind it.
            Kind::ConfidentialCompute => return status::INVALID_OBJECT,
            _ => return status::NOT_SUPPORTED,
        };
        put(params, 8, kind);"""
new = """            // An object without a GPU behind it.
            Kind::ConfidentialCompute => return status::INVALID_OBJECT,
            // M10 exploration: pre-Volta channels allocated with RM-owned USERD (BAR1) are
            // mapped by libcuda through the channel handle. Stock 580.196.07 on a GM107
            // (Tesla M10) answers 2 (FBMEM) here; recorded with nvrec, 2026-12-02.
            Kind::Channel => match self.classes.channels.channel_userd(client, handle) {
                Some((_, userd)) if userd != 0 => memory::ADDR_SPACE_FBMEM,
                _ => return status::NOT_SUPPORTED,
            },
            _ => return status::NOT_SUPPORTED,
        };
        put(params, 8, kind);"""
assert s.count(old) == 1, "anchor not found"
open(p, "w").write(s.replace(old, new))
print("patched", p)

import sys
root = sys.argv[1]
def patch(rel, old, new):
    p = f"{root}/{rel}"; s = open(p).read()
    assert s.count(old) == 1, (rel, s.count(old), old[:70]); open(p, "w").write(s.replace(old, new)); print("patched", rel)

patch("src/nvidia/src/rmapi/system.rs", """    /// PCI BAR1 physical base address of a GPU, if present and non-zero.
    pub fn bar1_phys(""", """    /// PCI BAR1 size of a GPU, if present and non-zero.
    pub fn bar1_size(&self, gpu_id: u32) -> Option<u64> {
        self.gpus
            .iter()
            .flatten()
            .find(|gpu| gpu.card.gpu_id == gpu_id)
            .map(|gpu| gpu.card.fb_size)
            .filter(|&size| size != 0)
    }
    /// PCI BAR1 physical base address of a GPU, if present and non-zero.
    pub fn bar1_phys(""")

patch("src/nvidia/kernel/rmapi_node.rs", """/// Ensures the GV100 hardware PCIe P2P Mailbox""", """/// GM10x peer window: `owner`'s PCI BAR1 base and size, only with the `force_p2p` GM10x opt-in bit.
/// With no RM loaded (stock unbinds before nvidia_rs takes the die) BAR1 sits in physical mode
/// (`0x1704` bit 31 clear) and maps VRAM 1:1 from offset 0 (checked 2026-12-06 on all four dies:
/// 6400/6400 words equal through BAR1 and PRAMIN). A peer reaches VRAM `[0, bar1_size)` there.
#[cfg(not(nv_rs_edu_guest))]
pub(crate) unsafe fn gm10x_peer_bar1(owner: u32) -> Option<(u64, u64)> {
    unsafe {
        let ptr = RMAPI_NODE_PTR;
        if ptr.is_null() {
            return None;
        }
        let gpus = &(&*ptr).gpus;
        if gpus.force_p2p & nv_rs_core::rmapi::client::FORCE_P2P_GM10X_BIT == 0 {
            return None;
        }
        Some((gpus.bar1_phys(owner)?, gpus.bar1_size(owner)?))
    }
}

/// Ensures the GV100 hardware PCIe P2P Mailbox""")

patch("src/nvidia/kernel/uvm_node.rs", """        if is_peer_vram && tree.maxwell {
            return Ok(status::NOT_SUPPORTED);
        }""", """        if is_peer_vram && tree.maxwell {
            let Some((bar1, bar1_size)) = (unsafe { rmapi_node::gm10x_peer_bar1(mem_gpu_id) }) else {
                return Ok(status::NOT_SUPPORTED);
            };
            return Ok(map_peer_bar1_v1(
                tree,
                base,
                bar1,
                bar1_size,
                token_or_vram + offset,
                length,
                attributes,
            ));
        }""")

patch("src/nvidia/kernel/uvm_node.rs", """// hwtest 20: bind-path diagnostics""", """#[cfg(not(nv_rs_edu_guest))]
unsafe extern "C" {
    fn nv_rs_log_gm10x_peer_map(gpu: u32, va: u64, vram: u64, len: u64, mapped: u64);
}

/// GM10x peer VRAM through the owner's BAR1 physical window (see `gm10x_peer_bar1`): 4 KiB v1 PTEs,
/// system-memory aperture, uncached, pitch, at `bar1 + vram`. Pages past the window are left
/// unmapped (an access there faults): CUDA maps every peer allocation once peer access is on,
/// and only the first `bar1_size` bytes of the owner's VRAM can be reached.
#[cfg(not(nv_rs_edu_guest))]
#[inline(never)]
fn map_peer_bar1_v1(
    tree: &mut SysmemPageTree,
    base: u64,
    bar1: u64,
    bar1_size: u64,
    vram: u64,
    length: u64,
    attributes: &MappingAttributes,
) -> NvStatus {
    let (p, _) =
        mmu_v2::decode_external_attrs(attributes.mapping_type, attributes.caching_type, false);
    let p = if matches!(p, Protection::ReadWriteAtomic) {
        Protection::ReadWrite
    } else {
        p
    };
    let mut cur = 0u64;
    let mut mapped = 0u64;
    while cur < length {
        let v = vram + cur;
        if v + PAGE_4K <= bar1_size {
            if !tree.map_page_4k_kind(base + cur, bar1 + v, false, p, false, mmu_v2::PTE_KIND_PITCH) {
                return status::NO_MEMORY;
            }
            mapped += PAGE_4K;
        }
        cur += PAGE_4K;
    }
    unsafe { rmapi_node::flush_gpu_tlb(tree.gpu_id, tree.root_phys) };
    unsafe { nv_rs_log_gm10x_peer_map(tree.gpu_id, base, vram, length, mapped) };
    status::OK
}

// hwtest 20: bind-path diagnostics""")

patch("kernel-open/nvidia/uvm_node.c", '#include <linux/device.h>\n', """/* GM10x BAR1 peer mappings (uvm_node.rs map_peer_bar1_v1): one rate-limited line each. */
#include <linux/printk.h>
#include <linux/types.h>
void nv_rs_log_gm10x_peer_map(u32 gpu, u64 va, u64 vram, u64 len, u64 mapped);
void nv_rs_log_gm10x_peer_map(u32 gpu, u64 va, u64 vram, u64 len, u64 mapped)
{
    pr_info_ratelimited("nvidia_rs: gm10x peer map gpu %#x va %#llx vram %#llx len %#llx: %#llx mapped\\n",
                        gpu, va, vram, len, mapped);
}
#include <linux/device.h>
""")

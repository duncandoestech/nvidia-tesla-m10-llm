
## Hardware test 16 (ccdab5e, Maxwell PDB words, first handoff run)

TL;DR: Still hangs at cuCtxCreate, and the PDB fix missed the real writer again. The RAMFC change landed (+0x9c = 0x100; +0xac/+0xb8/+0xfc = 0). But chid 0/2 instance +0x200 still reads 0x058bfc06 (VER2 | 64K | sysmem | VOL) with limit 0x1ffff. CUDA channel instance blocks are written by `src/nvidia/src/rmapi/channel_image.rs::PdbWords::new` + `directory_words` (GV100 kgmmuInstBlkPageDirBaseGet), called from `rmapi/channel.rs`, with the limit taken from the VA space (0x1_ffff_ffff_ffff). The five rmapi_engine.rs sites cover the golden, scrub and CE instance blocks, not these. Worse, the tree under that PDB is built by `kernel/uvm_node.rs` with `mmu_v2` (Volta 5-level PDE3/2/1/0) unconditionally. Fixing only the PDB word would point a Maxwell MMU at a Volta tree.

- [verified] chid 0 RAMFC: +0x9c = 0x100, +0x30 = 0x7ffff902, +0xac/+0xb8/+0xfc = 0. PBDMA0 copies it (0x4009c = 0x100). GP_PUT 1, GP_GET 0, GP_FETCH 0, no intr. 0x3080/0x3084 idle. chid 2 USERD GP_PUT 1.
- [verified] Channel inst (47470440/48): +0x200 = 0x058bfc06, +0x208 = 0xffffffff, +0x20c = 0x0001ffff, GR ctx 0x00200004/4. Unchanged in form from test 15.
- [verified] PT walk is still garbage (PDE 0xbfffffff_fffffdfe) because it walks VRAM at a sysmem address. The golden control (47470500) is still sane, and the golden notes (47470008/0c/27 = 0, 29 = 0x000fcb9f) show no regression from the golden-PDB change.
- [verified] Code: channel_image.rs:63-80 (PdbWords::new adds PDB_VER2 | PDB_BIG_PAGE_64K, plus sys-coherent | VOL when sysmem). uvm_node.rs:11/204/211/224/283 use mmu_v2 only. src/nvidia/src/uvm/mmu_v1.rs already has exact Maxwell encoders (580 uvm_maxwell_mmu.c), but no kernel caller uses them for the UVM tree.

### Next (Juan)
1. `rmapi/channel_image.rs`: give PdbWords a Maxwell form (no VER2/64K bits; target 0 VRAM, or 2 + VOL for sysmem) and a 40-bit limit (0xff_ffffffff) when the chip is GM10x. Do the same for the VA-space limit in rmapi/vaspace.rs.
2. `kernel/uvm_node.rs`: build the CUDA VA space with `uvm::mmu_v1` on Maxwell (2-level PDE/PT, 128K big pages from mmu_ctl, GF100 dual PDE, v1 PTEs). Stock puts the directory in VRAM (0x210000); prefer VRAM.
3. Keep the PT walker note: after the fix it should report mapped = 1 for the GPFIFO VA (0x2_0000_0000, PDE index 0x40).
4. Gates, then handoff/ready.

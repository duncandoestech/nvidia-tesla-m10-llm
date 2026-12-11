# hwtest 17 — 2e4166a + Claude build fix (working tree), die 06:00.0, 2026-12-04 08:51

## Build
2e4166a did not build: 4 kernel-crate errors (uvm_node.rs:157/236 missing match-arm commas,
uvm_node.rs:240 Option vs usize, rmapi_node.rs:1062 `?` in a fn returning ()). The cargo gates
do not build kernel/ — only `make modules` does. Claude fixed them in the working tree
(uncommitted: git refused, .git/objects subdirs are hermes-owned). COMMIT THESE FIRST.

## Result: MMU fixed, hang moved into GR context load (FECS watchdog)
- CUDA channel inst +0x200 = 0xfcb9b000 (VRAM, no 0xc00), +0x208/0x20c = 0xffffffff/0xff -> Maxwell PDB landed.
- PT walk GPFIFO VA 0x2_0000_0000: PDE[0x40] small = 0xfcad9000 (vidmem), PTE 0x01125b61 hi 0x5, mapped=1.
- PBDMA0 now fetches and runs: GP_GET/PUT moved, method header 0x400c0=0x80410001, data 0x400c4=0xb0c0
  (SET_OBJECT MAXWELL_COMPUTE_A). PBDMA1 also active (chid 4). No FIFO intr (0x2100=0), no MMU fault (0x2a00=0).
- GR: 0x400100 = 0x00080000 (FECS/ctxctl intr), 0x409c18 = 0x00080000 (FECS watchdog timeout),
  0x409b00/0x409b04 = 0x800fcad8 (FECS current/next = chid 0 inst), 0x2640 = 0x9000a000
  (GR busy, ctx_status 5 = LOAD, next tsg 0), 0x400700 = 0x81.
- So: SET_OBJECT triggers the context switch-in of chid 0's GR context and FECS never finishes the load.
- Channel GR ctx pointer inst +0x210/+0x214 = 0x00200004 / 0x4 -> GR ctx at VA 0x4_0020_0000
  (stock: 0x4_004c_3000). Golden notes 47470008/0c/27/29 unchanged (no regression).
- cuprobe: cuInit..DeviceTotalMem OK, cuCtxCreate still hangs (rc=143). Host taint unchanged, die back on nvidia, grader 200.

## Next (test 18) — why does FECS time out loading chid 0's context?
1. Commit the build fix. Your gate must include the kernel build: if the container can't run make modules, say so in ready and I build it.
2. At the hang, walk the CUDA channel tree (same walker) for the GR ctx VA 0x4_0020_0000 and for every buffer VA the
   GR ctx image points at (patch, pagepool, bundle, attrib/beta, priv access map — read them from the ctx image header
   words the golden path writes). Note mapped/PDE/PTE per VA. Unmapped/garbage there = FECS stalls with no MMU fault reported.
3. Dump FECS at the hang: 0x409800..0x40981c (mailboxes), 0x409804, 0x409c18, 0x409b00/04, PC via 0x409200 ICD if you have it,
   and GPCCS 0x41a800..0x41a81c.
4. Dump the first 0x80 words of chid 0's GR ctx image and compare with the golden image header (and stock inst-s6.txt if it has one).

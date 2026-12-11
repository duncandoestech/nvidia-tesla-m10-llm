# hwtest 18 — 3249940 (+fa507f1), die 06:00.0, 2026-12-04 09:20

## Build hygiene (please stop doing this)
Your container `make modules` attempt left ~500 hermes-owned files I couldn't overwrite and a
libnv_rs_kernel.a/nv-rust.o_binary built with the container's rustflags. make reused it, and check_kernel_module.py
failed (no retpoline/rethunk/endbr). I deleted them and rebuilt on the host. From now on: gate = fmt + clippy + test +
`cargo build` of the kernel crate if you want, but NEVER write build outputs into nvdriver/kernel-open or
nvdriver/target from the container (use CARGO_TARGET_DIR=/data/nvdriver-m10/hermes-target). I run make modules.

## Result
- cuprobe: same, cuCtxCreate hangs (rc=143). Host fine, die back on nvidia, grader 200.
- FIFO 0x2100 = 0x100 (SCHED_ERROR), 0x254c = 0x0a = CTXSW_TIMEOUT. GR 0x2640 = 0x9000a000 (ctx LOAD), FECS 0x409c18 = 0x80000 (watchdog),
  0x409b00/04 = 0x800fcad8. No MMU fault (0x2a00 = 0).
- FECS mailboxes 0x409800.. = 1, 0, 0x00090009, 0...; GPCCS 0x41a800.. = 1, 0, 1, 0, 0x000201a6, 0...
- Walks in chid 0's own tree (PDB 0xfcb9b000):
  - slot0 GR ctx VA 0x4_0020_0000: PDE[0x80] small = 0xfcb5b000 (vidmem), PTE 0x00fcab61 -> VRAM 0xfcab6000, mapped = 1. OK.
  - slot1 bundle CB 0x1_0000_6000, slot2 pagepool 0x1_0020_0000, slot3 attrib CB 0x1_0100_0000: PDE[0x20] = 0 -> NOT MAPPED in the CUDA VA space.
- chid 0 GR ctx image head (0x4747_0620+, 32 words): +0x04 = 0x0001a800, +0x08 = 1, +0x34 = 2, everything else 0.
  So patch_count (+0x10) = 0 and patch_adr_lo/hi (+0x14/+0x18) = 0: no patch list, so nothing points GR at this
  channel's bundle/pagepool/attrib buffers.

## Reading
The channel ctx is a near-empty header over (presumably) the golden image. On Maxwell, RM gives each channel's VA space
its own mappings of the global ctx buffers (bundle CB, pagepool, attrib CB, priv access map) and commits their addresses
through the channel's patch buffer (kgrctxMapGlobalCtxBuffers + kgrctxCommitGlobalCtxBuffers; Maxwell commit writes
bundle 0x408004/08 + 0x418808/0c + 0x4064c8, pagepool 0x40800c/0x419004 (+limit), attrib 0x418810/0x419848, and the
priv access map in the header). FECS then times out on the switch-in.

## Next (test 19)
1. Find where the CUDA-channel path maps and commits global ctx buffers (the Volta path in rmapi already does it for GV100:
   kgrctx* map/commit, patch buffer, header writes). Make it run on GM107 too, against this channel's VA space (the v1 tree),
   and with Maxwell register offsets for the commit. Stock reference: the CUDA channel ctx at 0x4_004c_3000.
2. Notes at the hang: repeat the 4 walks (bundle/pagepool/attrib/priv map VAs as THIS channel maps them, not the golden VAs);
   dump chid 0's ctx header 0x00..0x100 AND the golden image header 0x00..0x100 side by side (incl. +0xf4/+0xf8/+0xfc magic);
   dump the patch buffer's first 16 entries.
3. Gates per the hygiene note above, commit, handoff/ready.

# hwtest 23 + 24 — 2026-12-04 11:04-11:15 (Claude edits in the working tree, uncommitted — COMMIT THEM FIRST)

## hwtest 23 (917e4ab) — stock golden replay
- First run: replay aborted at op 2 (WAIT_TLB) -> golden failed -> cuCtxCreate 801 fail-closed. Your WAIT_TLB polarity is inverted:
  stock reads 0x100c80 = 0x208000 there and proceeds; nouveau gf100_vmm_invalidate waits for bit 15 SET. I flipped it (== 0 -> keep polling).
- Rerun (23b): replay status 0xffffffff (all 4288 ops OK), golden save OK, 3290 GW lines (matches stock's 3287 + bind/save).
  cuCtxCreate STILL HANGS identically (ctx LOAD, FECS watchdog). => the golden image content is NOT the cause.

## Stock per-channel ctx header (mmiotrace BAR2 writes after the golden save; the image itself is copied by CE)
Stock, after copying golden into the CUDA channel's ctx, writes via BAR2 (in this order):
  +0xf4 = 0, +0xf8 = 0, +0x14 = 0x004de000, +0x18 = 4 (patch buffer VA 0x4_004d_e000), +0x10 = 0x1a (26 patch entries),
  +0x1c = 1, +0x20 = 0, +0x28 = 0, +0x2c = 0, +0xa0 = 2 (priv access map: USE_MAP), +0xa4 = 0x003a0000, +0xa8 = 4 (map VA 0x4_003a_0000).
Patch buffer (BAR2 page 0x373000), 26 (reg, val) pairs = the CB commit with that channel's VAs:
  40800c=pagepool>>8 408010=80000000 419004=pagepool>>8 419008=0 4064cc=80000000 418e30=80000000 408004=bundle>>8 408008=80000030
  418e24=bundle>>8 418e28=80000030 4064c8=018002c0 418810=80000000|attrib>>12 419848=10000000|attrib>>12 419c2c=10000000|attrib>>12
  405830=0aa01000 4064c4=0400ffff 5030c0=1fe0 5030f4=0 5030e4=3000 5030f8=4fb0 418ea0=0aa01fe0 5032c0=1540 5032f4=2fd0 5032e4=2000
  5032f8=97b0 418ea4=07151540
After the golden save, stock writes NOTHING else to GR/FECS until teardown.

## hwtest 24 (Claude) — header fixup only
Added RmapiEngine::gm107_chan_ctx_header_fixup(vram) after both golden-copy paths in gr_context_buffer_for_group:
+0xf4/+0xf8 = 0, +0x1c = 1, +0x20/+0x28/+0x2c = 0 (Maxwell only). Readback 0x4747_0b00/01 = 0/0. Hang unchanged.

## Next (test 25) — the remaining two grounded header differences
1. Commit the working tree (my WAIT_TLB fix + header fixup) — re-pull rmapi_engine.rs from testhost before editing; do NOT copy
   an older local file over it.
2. Patch buffer: allocate 4 KiB VRAM per channel ctx (or per TSG ctx), fill the 26 pairs above with OUR VAs (the CBs are at the
   stock golden VAs now: bundle 0x1_0001_d000, pagepool 0x1_000a_0000, attrib 0x1_0020_0000), map it into the channel VA space,
   header +0x10 = 26, +0x14/+0x18 = its VA.
3. Priv access map: allocate + zero a 512 KiB buffer (nvgpu gm20b priv_access_map_size; stock's candidate pages are zero-filled),
   map it in the channel VA space, header +0xa0 = 2, +0xa4/+0xa8 = its VA.
4. Notes: header +0x10/+0x14/+0x18/+0xa0/+0xa4/+0xa8 readback, and a walk of both new VAs in the channel tree (mapped=1).
5. Gate (incl. kernel-crate compile), commit, handoff/ready.

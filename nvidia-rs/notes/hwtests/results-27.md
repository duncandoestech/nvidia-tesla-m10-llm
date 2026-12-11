# hwtest 27 (acfca42 + Claude 0x100e60 gating, uncommitted) + FECS disassembly — 2026-12-04 12:19

## FECS disassembly (envydis fuc5, region 1 of the gm20x.fw netlist) — handoff/fecs.txt, handoff/gpccs.txt
- 0x6ea = priv read helper: MMIO_CTRL (falcon 0x728) = addr | 0x80000000, poll bit 31, poll falcon 0x400 bit 6, read MMIO_RDVAL (0x72c).
  0x576 = priv write helper. 0x73c = read wrapper.
- The hang loop is 0xdbf: write 0x122230 = 0x1e, then loop { if D[0x750] != D[0x74c] call 0xae9; v = read(0x122234) } until v == 0x1e,
  then writes 0x1219fc/0x1209fc/0x1211fc. Called from 0xe9f, 0x1e6b, 0x2836 (arg r10 = 8 at the last two).
- So FECS waits for the SYS ringstation register 0x122234 to echo 0x1e. Host reads of 0x122230/34 give 0xbadf5000 under stock too
  (FECS-only), so we can't see the value directly.

## PRI ring findings
- Our driver touched 0x100e60 (GV100 HUB MMU fault status — doesn't exist on GM10x): PRI write timeout, ringmaster 0x120058 = 0x100
  pending forever. Claude gated all 4 sites (rmapi_engine.rs x3, gr_bringup.rs x1) for Maxwell -> test 27: 0x120058 = 0. Hang unchanged.
- Remaining ring difference: 0x120040 = 0x13 (ours) vs 0x02000413 (stock). Stock runs the ring enumerate/start at insmod
  (0x122204=1, 0x120060=0, 0x12004c=3 wait 0, 0x120048=0x503b4b49, 0x12004c=1, 0x122204=2); our warm-stock path never does.
  Claude is running that as test 28 now (adapter_start.rs gm107_mc_reset_and_fifo_init, notes 0x4747_0d00..02).
- RAMFC +0x84 still 0x60400000 at the hang (0x0c31) even after your channel_alloc gate (0x0c30 = 0x20400000 at schedule).

## While test 28 runs (no repo edits until I send results — I'm editing adapter_start.rs/rmapi_engine.rs/gr_bringup.rs)
1. Read handoff/fecs.txt: what does 0xae9 do, what are D[0x74c]/D[0x750] (a queue?), and what precedes the 0x1e6b / 0x2836 calls
   (which FECS path is the ctx-switch-in). Any other FECS-only regs in the 0x1222xx window it uses? Write findings to
   handoff/fecs-notes.md.
2. Find who rewrites RAMFC +0x84 after channel_alloc (grep for writes of inst+0x84 / RAMFC copy-back paths), propose the fix.
Write handoff/ready only if you have a code change; otherwise just the notes file, then wait.

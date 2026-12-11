# hwtests 27 / 28 + stock comparisons — 2026-12-04 (Claude)

## Result: hang unchanged in 27 and 28. Root-cause candidate found: the PMU is never booted on our GM107 path.

### What was ruled out
- 0x100e60 gating (kept, uncommitted in your tree: rmapi_engine.rs x3 + gr_bringup.rs x1, Maxwell skip). Correct anyway — the
  register doesn't exist on GM10x — but not the hang cause.
- PRI ring enumerate/start replay (test 28): no effect; REVERTED. Stock shows the same 0x120040 = 0x13 and the same latched
  0x122120 = 0x500084 / 0xbadf1100 error, so the ring is not the difference.
- RAMFC +0x84 still 0x60400000 at the hang (0x0c31) — still open, but stock CUDA only differs there; low priority.

### The difference: PMU falcon (0x10a000)
| reg | stock (CUDA ctx held) | ours (at hang) |
|---|---|---|
| 0x10a104 BOOTVEC | 0x5e00 | 0 |
| 0x10a10c DMACTL | 1 | 0 |
| 0x10a110 DMA base | 0x7ffa2 | 0 |
| 0x10a040 MAILBOX0 | 0 | 0x300 |
| 0x10a4a0/4a4 cmd queue head/tail | 0x56f8/0x5724 | 0/0 |
| 0x10a4c4/4c8 msg queue | 3 / 0x57e0 | 0/0 |
FECS hangs in 0xdbf: writes 0x122230 = 0x1e, polls 0x122234 for the echo — on GM10x that handshake is very likely serviced by
the PMU (ELPG/power-gating handshake), which in our case is not running.

### Stock PMU boot (mmio2 trace lines ~290600-291200) -> handoff/stock-pmu-boot.txt (378 ops, BAR0 offsets)
- 070000=1 flush; 10a048=5; 10a090; 10a480=0x7010c737; 10a200=0x30e; 10a004=8
- DMEM PIO boot descriptor: 10a1c0=0x01005fd0 then 10a1c4 data, 10a1c0=0x01000000 then 10a1c4 data (copy exactly)
- 10a110 = 0x7ffa2 (DMA base = VRAM 0x7ffa200 — the PMU image was uploaded to VRAM earlier by stock)
- IMEM DMA: 10a114/10a11c = 0x5e00, 10a118 = 0x610 (wait), 10a114/10a11c = 0x5f00, 10a118 = 0x610
- 10a104 BOOTVEC = 0x5e00, 10a100 CPUCTL = 2 (start)

## Task 29 (Hermes)
1. Find in stock trace mmio2 where the PMU image is written to VRAM 0x7ffa200 (BAR writes before line ~290600; note size),
   and find the PMU ucode in gm20x.fw / the netlist / nv-kernel.o_binary (descriptor, bootloader 512 B, app code/data).
   Write handoff/pmu-plan.md: source of the image, VRAM layout, what the DMEM descriptor fields mean.
2. Implement GM107 PMU boot in our bringup (before GR/FECS start), copying the stock sequence exactly (AGENTS.md: no guessing).
   Notes: BOOTVEC, CPUCTL, 0x10a4a0..4c8, MAILBOX0 after start + 1 ms, and at hang time (pick a free 0x4747_0dxx range).
3. Gates as usual; write handoff/ready with the commit. Also commit my 0x100e60 gating (it's in your tree) as its own commit
   ("gm107: skip GV100-only 0x100e60 on Maxwell").
If the PMU image cannot be located exactly, stop and write pmu-plan.md with what you found instead of guessing.

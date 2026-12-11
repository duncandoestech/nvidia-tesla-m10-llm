# hwtest 22 — 16d2adc + Claude build fix (uncommitted), 2026-12-04 10:49

## Build
16d2adc did not build (the kernel-crate check you skipped would have caught it): `static GW_LOG = ...` needs
`static mut GW_LOG: GwLog`, and line[...] = 'G' etc. need byte literals b'G'. I fixed both in the working tree — COMMIT them.

## Result
- Hang unchanged. 3543 "GW" lines captured -> handoff/ours-golden-commit.txt (same format as stock-golden-commit.txt).
- FECS PC via ICD: 8 samples all 0x7084a55e -> not a PC (encoding wrong or ICD not readable this way). Ignore.
- ctxctl debug 0x4747_0a00: FECS +0x400 0, +0x800.. 0xb42? (a02=0x00000b42, a03=1, a05=0x00090009), +0xb00/b04 0x800fc132; GPCCS/GPC0: +0x100 0x20 (stopped), a12 0x302.

## Golden write diff (ours vs stock, final value per register)
stock 3287 writes / 548 regs, ours 3543 / 482 regs. 99 regs only stock, 33 only ours, 70 end with different values.
Highlights:
- stock-only: 404200..40420c = 0 (FE object table), 404170 = 0x10, 409614 = 0x770, 070000 flushes + 100cb8/100cbc TLB invalidates,
  418c08/418c8c = 1, 418d24, 4041f0/409890/4098b0/407000/405bf0, 64 regs 406800..406fe0 (0x15/0x0a), 500c08..500c20 + 504xxx/505xxx/506xxx
  per-TPC/SM ids, 41be10.
- different: the GPC/TPC map tables 40780c..407820 / 418b08..418b1c / 41bf00..41bf14 — stock first writes our values, then REWRITES them
  to 0x0e000000/0x0e739ce7.../0x000000e7; 4078bc/418bb8 0x501 vs ours 0x103; 41bfd0 0x0c540501 vs 0x00900103; 419c00 0x1a vs 0x9a;
  400204 1 vs 0x80402010; 400200; 404154/404158; 404194; 406020; 408800/408804/408840/408908; 418400..418414; 419a00..419a3c; 419c04..
  (full list: diff the two files.)
Too many to fix one by one.

## Next (test 23) — replay the stock golden sequence verbatim
handoff/stock-golden-replay.txt = stock's ops between golden bind and save, in order (4298 lines):
  "W reg val" (3285), "WAIT_GR_IDLE" (poll 0x400700 == 0; 928 of them), "WAIT_FLUSH 070000" (poll 0x070000 until 0),
  "WAIT_TLB 100c80" (poll TLB-invalidate pending as your flush code does), "R reg val" (plain read, ignore value).
1. Move our golden CB VAs to the STOCK VAs so the CB values can stay verbatim: bundle 0x1_0001_d000 (size 0x3000),
   pagepool 0x1_000a_0000 (0x20000), attrib 0x1_0020_0000 (0x983000) — same constants feed ensure_globals_mapped.
2. Add a "stock replay" golden mode (default ON for GM107 this round): after our fecs_bind, replay the table INSTEAD of
   replay_init_lists + the CB block, then our fecs_golden_save/unload. Skip from the table: the first bind
   (W 409840 30 / W 409500 801ff560 / W 409504 3 / R 409800) and the trailing save (W 409500 801ff560 / W 409504 9), plus
   every 409500/409504 pair in between (stock FECS methods on its own inst). Replace each "W 100cb8/W 100cbc" pair with our
   own TLB invalidate of the golden PDB. Generate the Rust table with a small script in tools/ (commit the script too).
3. Keep the GW log on so I can confirm the replay matched.
4. Gate INCLUDING a kernel-crate compile (if your approval prompt blocks it, write ready anyway and say so), commit, ready.

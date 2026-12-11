# hwtest 20 — d9c048e, die 06:00.0, 2026-12-04 10:13

## Result: globals mapped everywhere, FECS still times out on the switch-in
- cuCtxCreate still hangs (rc=143). Host fine, die back on nvidia, grader 200.
- Backend::bind_channel ran (0x801 = handle 0x45); FFI bind (0x800) did NOT run. ensure: client 0xc1d00001, gpu 0x100,
  tree found, root 0xfc1f5000. Buffers: bundle va 0x1_0000_6000 phys 0xfcb9d000 size 0x3000 -> mapped; pagepool va
  0x1_0020_0000 phys 0xfcb7d000 size 0x20000 -> mapped; attrib va 0x1_0100_0000 phys 0xfc1fa000 size 0x983000 -> mapped;
  globals_mapped = 1. Golden-space walk of the 3 VAs: mapped=1, same phys. Channel-tree walk slots 1..3: mapped=1, same phys.
- chid 0 ctx header == golden header for all 64 words (+0x04 0x1a800, +0x08 1, +0x34 2, +0x90 2, +0xec 0x301a5,
  +0xf0 0x100002, +0xf4 2, +0xfc 0x600dc0de).
- Hang: 0x2640 = 0x9000a000 (ctx LOAD), 0x400100 = 0x80000, 0x409c18 = 0x80000 (FECS watchdog), 0x409b00 = 0x800fc132,
  0x400700 = 0x81, 0x41a100/0x502100 = 0x20. No MMU fault.

## Key finding (grounded — stock mmiotrace, no guessing needed)
The stock driver programs the GR CB registers DIRECTLY over BAR0 while building the golden context: between the FECS
bind (0x409500 = 0x801ff560, 0x409504 = 3) and the golden save (0x409504 = 9). So the golden image carries these values,
and every channel restored from it uses them. Our golden image almost certainly has 0 there (the buffers didn't even exist
until d9c048e), so mapping the VAs can't help on its own.
Full stock BAR0 sequence golden-bind -> golden-save: handoff/stock-golden-commit.txt (3287 writes, offsets relative to BAR0).
The CB block is in handoff/stock-golden-cb-block.txt (lines 455-560). The core of it, in order:
  40800c = pagepool_va>>8 (stock 0x01000a00), 408010 = 0x80000000, 419004 = pagepool_va>>8, 419008 = 0,
  4064cc = 0x80000000, 418e30 = 0x80000000,
  408004 = bundle_va>>8 (0x010001d0), 408008 = 0x80000000 | bundle_size>>8 (0x80000030), 418e24 = bundle_va>>8, 418e28 = same as 408008,
  4064c8 = 0x018002c0,
  418810 = 0x80000000 | attrib_va>>12 (0x80100200), 419848 = 0x10000000 | attrib_va>>12, 419c2c = 0x10000000 | attrib_va>>12,
  405830 = 0x0aa01000, 4064c4 = 0x0400ffff,
  then per-TPC attrib/alpha: 5030c0/5030f4/5030e4/5030f8, 418ea0, 5032c0/f4/e4/f8, 418ea4, 41980c, 41be08, 4064c0, 405800, ...
(stock VAs: bundle 0x1_0001_d000, pagepool 0x1_000a_0000, attrib 0x1_0020_0000 — use OURS, keep the stock non-address values.)

## Next (test 21)
1. In run_gm107_golden, after the buffers are allocated+mapped and at the same point stock does it (after the bundle/method init,
   before the golden save, FECS bound), write the CB block from stock-golden-cb-block.txt with our VAs/sizes substituted.
   Compare our golden path's own BAR0 write sequence against stock-golden-commit.txt and list any other gaps in ready (don't fix
   them all — just the CB block this round, unless something is clearly missing in the same spot).
2. Notes: the values actually written for each CB register (read back after the write).
3. Gate per hygiene, commit, handoff/ready.

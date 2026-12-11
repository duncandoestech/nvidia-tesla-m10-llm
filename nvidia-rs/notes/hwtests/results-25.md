# hwtest 25 — 1be9855, 2026-12-04 11:34

## Result: header now matches stock, hang unchanged
- Readback: +0x10 = 0x1a, +0x14/0x18 = 0x004de000/4, +0xa0 = 2, +0xa4/0xa8 = 0x003a0000/4; walks of patch VA and map VA in
  chid 0's tree: mapped=1 (PTE 0x00fc1f91 / 0x00fc1791). +0xf4/0xf8 = 0.
- cuCtxCreate still hangs: FECS 0x409c18 = 0x80000 (watchdog), 0x409b00/04 = 0x800fc0b1, GR ctx LOAD.

## Ruled out this round (Claude, from stock trace)
- Runlist: our first submit (7.29 s) = TSG header 0x2200e000 (TSG 0, 8 channels, timeslice 128/scale 3) + chid 0..7, count 9.
  Stock CUDA TSG header 0x2200e005 (TSG 5, 8 ch) — same form. (Stock channel entries carry inst>>12 in word 1; ours 0 —
  nouveau/nvgpu write 0 there, low priority.) The 0x0600e000 headers in the notes are from teardown (46-48 s).
- Stock CUDA channel instance block (BAR2 page 0x367000, final values): zeroed 4 KiB + RAMFC + +0x200 0x210000 /
  +0x208 0xff_ffffffff / +0x210 0x4c3004 / +0x214 4; nothing else. Ours matches EXCEPT RAMFC +0x84: ours 0x60400000,
  stock 0x20400000 (nouveau gk104 ramfc also 0x20400000).

## Next (test 26)
1. RAMFC +0x84 = 0x20400000 on Maxwell (grounded: stock + nouveau). Find the writer (fifo.rs initialize_ramfc or
   channel_image ramfc_words) and gate the extra bit 30 off for GM10x.
2. FECS PC, properly (nvgpu falcon ICD): write 0x409200 = 0x00001508 (opc RREG 0x8 | idx 21 = PC << 8), read 0x40920c
   (ICD_RDATA, not 0x409204). 16 samples at the hang -> 0x4747_0c00..0c0f. Also SP (idx 20: 0x1408) once -> 0x4747_0c10,
   and the same PC sampling for GPCCS (0x41a200 / 0x41a20c) -> 0x4747_0c20..0c27. If FECS must be halted for ICD reads, say so
   and skip (don't halt it).
3. Gate (incl. kernel-crate compile), commit, handoff/ready.

# hwtest 26 — a101450, 2026-12-04 11:53

- +0x84: your schedule-time clear worked (note 0x0c30 = 0x20400000) but the hang-time RAMFC dump shows +0x84 = 0x60400000
  again -> something rewrites it after schedule (the C-side GSP bind, or a RAMFC save-back). Hang unchanged.
- ICD works now. FECS PC samples: 0x727 0x721 0x731 0x727 0x72a 0xddf 0x72a 0xddb 0x72a x5 0xddf 0x72a 0xddb; SP 0xf6c.
  0x40914c (falcon debug PC) = 0x72d (stock idle 0x3f22). => FECS is spinning in a poll loop around 0x721-0x731 that calls a
  helper at ~0xddb. GPCCS PC fixed at 0x2700 (8/8 samples). FECS DMA idle (0x409118 = 2, same as stock); 0x409614 = 0x770 = stock.
- Claude is now disassembling the FECS ucode around 0x721/0xddb (envytools) to see what it polls.

## Next (test 27)
1. Make RAMFC +0x84 = 0x20400000 stick on GM10x: find the C-side writer (kernel-open GSP bind path that writes 0x60400000)
   and gate bit 30 there for Maxwell; keep the readback note, and add a hang-time readback of +0x84 for chid 0.
2. Tell me in ready where the FECS ucode bytes come from (netlist file path + region ids for FECS code/data, GPCCS code/data)
   so I can disassemble the exact image that runs. Don't wait on me for this round.
3. Gate (incl. kernel-crate compile), commit, handoff/ready.

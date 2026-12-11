
## Hardware test 15 (03971fb, nouveau RAMFC words + walker control)

TL;DR: Still hangs at cuCtxCreate. The RAMFC fix did not reach chid 0: its RAMFC and PBDMA0 read exactly as in test 14 (+0x30 0x7ffff902, +0x9c/+0xac/+0xb8/+0xfc = 0). The commit changed the two writers in kernel/rmapi_engine.rs, but chid 0's RAMFC comes from `src/nvidia/src/fifo.rs::initialize_ramfc` (via `rmapi/channel_image.rs::ramfc_words`), which still returns `acquire_word`'s 0x7ffff902 and writes none of the other words. The walker is now validated: it gives a sane PDE/PTE on the golden VA. The channels' PDB is in sysmem, which the walker does not follow.

- [verified] chid 0 RAMFC (47470200+): +0x30 = 0x7ffff902, +0x84 = 0x60400000, +0x9c = 0, +0xac = 0, +0xb8 = 0, +0xfc = 0, +0xe4 = 0x20, +0xf8 = 0x10003080. Same as test 14, apart from +0x2c, which now reads 0 (it was 1).
- [verified] PBDMA0 is still a word-for-word copy, with GP_PUT 1, GP_GET 0 and GP_FETCH 0, no intr (0x40108 = 0). 0x3080 = 0x10001000 and 0x3084 = 0x10011001 (idle), as before. chid 2 USERD GP_PUT is 1 and 0x2254 = 0x10000000.
- [verified] Code: `grep 7fff_f902` → src/nvidia/src/fifo.rs:70 (acquire_word), fifo.rs:88 initialize_ramfc, rmapi/channel_image.rs:157 ramfc_words, channel_tests.rs:1278 expects 0x7fff_f902. None of these were touched by 03971fb.
- [verified] Walker control (47470500, GOLDEN_CTX_VA in the golden PD): pde_index 0x20; PDE lo 0, hi 0x00fcba01 (small PT, target 1 = VRAM, at 0xfcba0000); PTE 0x00fcbe41, mapped = 1. The walker is correct for a VRAM page directory.
- [verified] Channel inst +0x200..+0x214 (47470440 chid 0, 47470448 chid 2, both the same): PDB 0x05880c06 / 0, limit 0xffffffff / 0x1ffff, GR ctx 0x00200004 / 4. The PDB's low bits (0x6) are target 2 (sysmem coherent) plus VOL, so the page directory is at system address 0x05880000. The walker reads it as VRAM, which is where the garbage PDE (0xfeffffff_ffffffff this time) comes from. The PT walk is therefore inconclusive, not evidence of a missing mapping.
- [note] The hang/regs dumps were skipped this run, because my decode script was fed to the guest console over stdin and its text matched "STEP CtxCreate". The decode now runs with </dev/null. The PBDMA/RAMFC notes cover what the dumps showed in tests 10-14.

### Next (Juan)
1. Apply the nouveau words in `src/nvidia/src/fifo.rs::initialize_ramfc` (and `channel_image::ramfc_words` if it copies separately): +0x30 0xfffff902, +0x9c 0x100, +0xac 0x1f, +0xb8 0xf8000000, +0xfc 0x10000010. Update the channel_tests.rs:1278 expectation. Check that chid 0's RAMFC note (47470200+) reads them back.
2. Make the PT walker follow the PDB target: for target 2/3 (sysmem), read the PD through the CPU mapping of that DMA allocation instead of PRAMIN. Or note the first PDE of the PD allocation from the CPU side.
3. Gates, then write /data/nvdriver-m10/handoff/ready (commit hash + note codes).

# GM107 PMU image — FOUND (Claude, 2026-12-04 13:45). Stop searching the trace.

## Source
- Bundle 0x11437b8 in 580.178.04 nv-kernel.o_binary, ALREADY in gm20x.fw (the extractor labels it "GM20x PMU LS",
  _nv052096rm, but stock GM107 boots exactly this image non-secure):
  - tag 0x12 desc 0x114f620 (660 B decoded) -> pmu_ucode_desc
  - tag 0x23 image 0x114f638 (120576 = 0x1d700 B decoded)
- Decoded copies: /data/nvdriver-m10/fwdump/pmu/11437b8-12.bin, 11437b8-23.bin (raw zlib -15 inflate of the stored bytes).
  In the Rust driver: Pack::parse(gm20x.fw).descriptor(0x114f620) / descriptor(0x114f638) (or tagged(0x11437b8, 0x12/0x23)).

## Descriptor (u32 index: value) — nvgpu pmu_ucode_desc layout, every field matches the stock trace
- 0 desc size 0x290, 1 image size 0x1d700, 3 app_version 0x2498436, 4..~20 date string
- 21 bootloader_start_offset 0, 22 bootloader_size 0x107, 23 bootloader_imem_offset 0x5e00, 24 bootloader_entry 0x5e00
- 25 app_start_offset 0x200, 26 app_size 0x1d500
- 31 app_resident_code_size 0x260c, 32 app_resident_data_offset 0x17d00, 33 app_resident_data_size 0x17c8
- 34 nb_overlays 0x38, then (start, size) pairs

## How stock maps it (from stock-pmu-boot.txt)
- PMU VA of image base = 0x8000000. DMA base 0x10a110 = 0x7ffa2 (= (0x8000000 - 0x5e00) >> 8), so the IMEM DMA of the
  bootloader from offset 0x5e00/0x5f00 reads VA 0x8000000..0x80001ff (bootloader 0x107 B, 2 x 256 B blocks).
- DMEM 0 loader config (21 words, copy verbatim): [9] 0x8000200 = code base (image + app_start_offset), [12] 0x260c,
  [16] 0x8017f00 = data base (0x8000200 + 0x17d00), [18] 0x17c8, [19] argc 1, [20] argv 0x5fd0.
- DMEM 0x5fd0 args (12 words): 0x134fd900, 0 x6, 0x801e000 (VA right after the image, 0x1d700 rounded to 0x1e000 = a
  PMU-side buffer stock allocates), 0, 0x20079500, 0, 0.
- 0x10a480 = 0x7010c737: PMU instance block, target bits 29:28 = 3 (NONCOHERENT SYSMEM) at 0x10c737000. Its page tables
  are in sysmem, so they are NOT in the mmiotrace. You must build our own PMU inst block + MMU v1 tree mapping
  VA 0x8000000 (image, 0x1e000) + 0x801e000 (the args buffer; size unknown, start with what 0x20079500 decodes to) —
  you already have the Maxwell PDB/mmu_v1 code from 2e4166a for channels; reuse it.

## Open questions (don't guess — say which you hit)
1. What 0x134fd900 / 0x20079500 in the args block encode (likely the RM<->PMU init args: queue sizes/offsets).
2. After start, stock talks to the PMU via the cmd/msg queues 0x10a4a0..4c8 (PMU INIT message first). Whether FECS's
   0x122230/0x122234 handshake needs more than "PMU running" (e.g. ELPG init commands) is unproven.
Step 1 for task 29: boot it and read back BOOTVEC/CPUCTL/MAILBOX0/queues + the PMU INIT message. Then test cuprobe.

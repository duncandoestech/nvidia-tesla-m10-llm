Another Tesla M10 here (4× GM107GL, `10de:13bd`), so this is a second data point. Our setup differs from yours:
- **How the die runs:** one die passed through to a throwaway QEMU guest over VFIO.
- **No devinit:** nvidia_rs has none, so every run loads and unloads stock 580.178.04 first (warm-stock).
- **Userspace:** 580.178.04.

We reached the same `cuCtxCreate` stop you describe, then kept going. In order, these are the fixes we needed after #270 and the CE caps (#191, now also #286):

| # | Symptom | Fix |
|---|---|---|
| 1 | `0xd01` `GET_ADDR_SPACE_TYPE` fails on the GPFIFO channel, and so does the USERD mmap for chid 0 | RM-owned USERD is `chid * 512`, so channel 0 legitimately sits at offset 0. Upstream treats `userd == 0` as "no USERD". Stock answers 2 (FBMEM). |
| 2 | Channel class `0xb06f` | Stock lists `0xa16f` (KEPLER_CHANNEL_GPFIFO_B) on GM10x. |
| 3 | Runlist submit never completes; `BIND_ERROR` (`0x252c`) = 2 (SNOOP_WITHOUT_BAR1) | The legacy path never writes `NV_PFIFO_BAR1_BASE` (`0x2254`). Stock leaves `0x10000000` there. We also moved the user VRAM heap up 1 MiB, so it can't overlap the USERD slots. |
| 4 | `SCHED_ERROR` (`0x254c`) = `0x20` (BAD_TSG) | `encode_runlist_tsg_v1` uses a Volta-like layout. Kepler–Pascal wants `word0 = id \| 1<<13 \| scale<<14 \| timeout<<18 \| len<<26`, `word1 = 0` (nouveau `gk110_runl_insert_cgrp`, nvgpu `hw_ram_gm20b.h`). #282 reports the same correction on P100/P104. |
| 5 | CUDA quietly abandons the context after creating its CE channels | Stock GM107 answers for `GET_ENGINES_V2` (7 engines: `1, 9, 0xb, 0x13, 0x1b, 0x22, 0x26`), `GR_GET_CAPS_V2`, and `GPU_QUERY_ECC_STATUS` (`NOT_SUPPORTED`), all recorded from stock. |
| 6 | CE object alloc on the GR channel returns `INVALID_STATE` | `engine_runlist` is the hard-coded GV100 table. GM107's PTOP gives GR and CE2 (GRCE) on runlist 0, CE0 on runlist 4, and has no CE1. A copy object allocated without parameters should get the CE on the channel's runlist, as stock does (CE2 on the GR channel). |

With all six, **every RM control and alloc libcuda makes returns success**, and the CE0 channel executes its pushbuffer. `cuCtxCreate` then hangs on the first GR work:
- GR `ENG_STATUS` (`0x2640`) is `0x90021002`: busy, ctx load of TSG 2 pending.
- FECS and GPCCS are halted (`CPUCTL` `0x10`), which is your finding 4.

We put fixes 1–6 on master in a PR: **#TBD (fifo)**. They're small, and the only change outside GM107 is the TSG entry layout. On master + #270 + #286 + that PR, all 373 RM calls libcuda makes through `cuCtxCreate` succeed on our die.

**FECS/GPCCS on GM107.** GM107 has no ACR, so FECS has to be loaded non-secure, the way nouveau and nvgpu do it, from an external netlist. Scanning 580.178.04's `nv-kernel.o_binary` turned up 74 GR netlists. Descriptor **`0x11482b8`** is the GM10x one:
- FECS IMEM is 16431 B, and GPCCS IMEM is 10103 B.
- Its SW_NON_CTX_LOAD matches 125 of 181 registers read live under stock. The GM20x candidate matches 113 of 309.

We loaded it like this:
1. Write DMEM through `+0x1c0/0x1c4`, and IMEM through `+0x180/0x184` with a tag per 256 B at `+0x188`, bracketed by `0x260 = 0/1`.
2. Clear the mailbox, then start GPCCS and FECS.

Results:
- FECS reports init-complete (`0x409800` bit 0) in 20 µs.
- It answers the size methods: `0x10` gives a ctx image of `0x1a800`, and `0x25` gives a PM image of `0x1700`.

The next wall is GM107 GR init plus golden-context generation:
- Stock runs WFI_GOLDEN_SAVE (method 9) right after boot.
- nvidia_rs has no Maxwell-1 GR init, and its GR ctx buffer is all zeros.
- FECS never gets a current or next channel (`0x409b00/0x409b04` stay 0).

The netlist loader is up as **#TBD (ctxsw)**. It uses the existing pack/unpack/netlist code: the extractor adds `0x11482b8` to `gm20x.fw` (17 records), and nothing new is committed to the repository. On our die it gives `4c470007 = 0x14` (FECS init in 20 µs) and `4c470004 = 0x1a800` (a real image size instead of the `0x180000` fallback). GM107 GR init and the golden context are what's left before `cuCtxCreate` can finish.

One thing we noticed along the way: `pre_gsp_boot::fecs_method_push_mmio` reads `0x409040` (falcon `MAILBOX0`) right after the push, without polling. `CTXSW_MAILBOX(0)` is `0x409800`, so the legacy step-4 size query can't see a reply on any chip. Its `FECS_METHOD_GOLDEN_IMAGE_SAVE = 0x4` is `halt_pipeline` in nvgpu's numbering; golden save is `0x9`. The details are in the ctxsw PR.

Two smaller observations that match yours:
- **VRAM:** nvidia_rs reports 3822 MiB after warm-stock POST. Each die has 8192 MiB.
- **devinit:** without it, a VFIO-reset die isn't usable.

We can share our stock-vs-nvidia_rs ioctl recordings (cuInit → first context), the PTOP dump and the register diffs if they'd help.

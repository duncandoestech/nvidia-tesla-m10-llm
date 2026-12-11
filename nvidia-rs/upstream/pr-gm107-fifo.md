Title: legacy fifo/rmapi: GM107 (Tesla M10) channels, runlists and USERD — every cuCtxCreate RM call succeeds

Refs #245, #84, #282. Builds on #270 (M10 product row) and #191/#286 (pre-Volta CE caps). With those two applied, libcuda gets past `cuInit` on a GM107, and this PR takes it the rest of the way through the RM calls `cuCtxCreate` makes.

## What it changes

| # | Where | Change | Evidence |
|---|---|---|---|
| 1 | `rmapi/node.rs`, `rmapi/gpu.rs` | Channel id 0 owns RM-owned USERD offset 0 (`chid * 512`). `userd == 0` no longer counts as "no USERD", and `CLIENT_GET_ADDR_SPACE_TYPE` (`0xd01`) on a channel answers FBMEM. | [O] Stock 580.178.04 on GM107 answers 2 (FBMEM). This is the `0xd01` failure reported in #245. |
| 2 | `providers/class_db.rs`, `rmapi/channel.rs`, `rmapi/gpu.rs` | GM10x (`0x110`) advertises and accepts `KEPLER_CHANNEL_GPFIFO_B` (`0xa16f`). GM20x keeps `0xb06f`. | [O] Stock class list (`0x800292`) on a Tesla M10 die. |
| 3 | `kernel/rmapi_engine.rs` `activate_legacy`, `kernel/rmapi_node.rs` | Write `NV_PFIFO_BAR1_BASE` (`0x2254`) = `0x10000000` (valid, base 0). Move the legacy user VRAM heap to start at 1 MiB, so it can't overlap the USERD slots. | [O] Without it, `BIND_ERROR` (`0x252c`) = 2 (SNOOP_WITHOUT_BAR1) on the first channel, and the runlist stays PENDING. Stock leaves `0x10000000`. The GV100 path already does the equivalent. |
| 4 | `gpu/legacy_hal.rs` `encode_runlist_tsg_v1` | Kepler–Pascal `NV_RAMRL` TSG entry: `w0 = id \| 1<<13 \| scale<<14 \| timeout<<18 \| len<<26`, `w1 = 0`. | [O] The old layout raises `SCHED_ERROR` (`0x254c`) = `0x20` (BAD_TSG) on GM107. The layout matches nouveau `gk110_runl_insert_cgrp` and nvgpu `hw_ram_gm20b.h`/`hw_ram_gp10b.h`. #282 reports the same correction on GP100/GP104. |
| 5 | `kernel/rmapi_engine.rs` `engine_runlist` | GM107 PTOP table: GR and CE2 (GRCE) on runlist 0, CE0 on runlist 4, NVDEC/NVENC/SEC on runlists 1/2/3, no CE1. | [O] PTOP (`0x22700`) read on the die. |
| 6 | `rmapi/channel.rs` | A copy object allocated without parameters gets the CE that shares the channel's runlist (CE0 if none). | [O] Stock puts CE2 on the GR channel. Always picking CE0 returned INVALID_STATE on GM107, because CE0 is on runlist 4. |
| 7 | `rmapi/gpu.rs` | GM107 answers for `GET_ENGINES_V2` (7 engines), `GR_GET_CAPS_V2` (48 bytes) and `GPU_QUERY_ECC_STATUS` (`NOT_SUPPORTED`). | [O] Recorded from stock 580.178.04 with an LD_PRELOAD ioctl recorder. With the GV100-derived answers, libcuda abandons the context after creating its CE channels. |

Only #4 changes behaviour outside GM107: it affects every pre-Volta GPU that uses `encode_runlist_tsg_v1`, which is Maxwell and Pascal. The unit test now expects the Kepler–Pascal layout.

## Testing

- **Validation:** `tools/validate_all.sh` on this branch, everything except the `live` step (that host runs production on the other dies).
  - Passing: fmt, clippy, `cargo test --workspace` (984 passed, 0 failed), modules, audit, native_codegen, kernel_module_gate, kernel_archive and result_gate.
  - Failing: the 14 `tools/test_*.sh` C-fixture links and `guest_build`. Unmodified master fails exactly the same set on the same host (no static libc, and non-PIC fixtures), so they're host issues, not this change.
- **Hardware:** Tesla M10, one GM107GL die (`10de:13bd`) passed through to a disposable QEMU guest with `tools/vm/run_vfio_guest.py`-style VFIO. nvidia_rs has no GM107 devinit, so the stock driver is loaded and unloaded first (warm-stock). Userspace is 580.178.04, with master `db720ba` + #270 + #286 + this PR.
  - `cuInit`, `cuDeviceGet`, `cuDeviceGetName` and `cuDeviceTotalMem` pass.
  - All 373 RM calls libcuda makes through `cuCtxCreate` return success. The only non-zero status is `0x2080012f` → `0x56`, and stock returns the same.
  - The CE0 channel executes its pushbuffer, and PFIFO `BIND_ERROR` and `SCHED_ERROR` stay 0. We checked this with register dumps on our exploration build, which carries the same fixes; the PR build gives an identical ioctl transcript.
  - `cuCtxCreate` then waits on GR: FECS/GPCCS are not booted on GM107 (no ACR; #245 finding 4, #84 blocker 5). The separate ctxsw PR (#TBD) adds the non-secure netlist load. With it, FECS reports init-complete in 20 µs and answers image size `0x1a800`. The remaining work is GM107 GR init and the golden context.

Evidence categories: [O] means behaviour of the original driver, observed on the real card (ioctl recordings and register reads under stock 580.178.04). These fixes weren't derived from REA decompiles. If you'd like any of them cross-checked against `nv-kernel.o_binary` before merging, say which ones.

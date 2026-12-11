Title: pre-gsp/gm107: boot FECS/GPCCS non-secure from the GM10x GR netlist

Refs #245 (finding 4), #84 (blocker 5). This PR is independent of the GM107 FIFO PR (#TBD), but both are needed for a GM107 to reach GR.

## Problem

GM107 has no ACR (`acr_bootstrap_plan` → `0x56`), so on the legacy path nothing starts FECS or GPCCS. Step 4's image-size discovery then gets no answer, and `main_ctx_size` falls back to `0x180000`.

## Change

1. **Extractor** (`tools/extract_gv100_firmware.py`): `gm20x.fw` also carries descriptor `0x11482b8`, the GM10x GR netlist from 580.178.04 `nv-kernel.o_binary`.
   - The record is appended after the bundle records, so the existing 16 records keep their order.
   - With it, `gm20x.fw` goes from 16 to 17 records, 178,601 bytes, sha256 `167bb054…`.
   - How it was chosen: we scanned the blob for GR netlists and found 74. `0x11482b8` has the 32-region Maxwell layout, and its SW_NON_CTX_LOAD matches 125 of 181 registers read live on a GM107 under stock 580 (the GM20x candidate matches 113 of 309). Its FECS IMEM is 16,431 B and its GPCCS IMEM 10,103 B.
2. **Kernel** (`adapter_start.rs`, GM107 only, in the no-ACR arm), using the existing `Pack::descriptor`, `firmware_unpack` and `gr_netlist` code:
   - Unpack the netlist and load regions 0/1 (FECS data/code) and 2/3 (GPCCS data/code) through the falcon PIO ports. DMEM goes through `+0x1c0/0x1c4`, IMEM through `+0x180/0x184` with a tag per 256 B at `+0x188`, bracketed by `0x260 = 0/1`. This matches nouveau `gf100_gr_init_fw` and nvgpu `gr_gk20a_load_ctxsw_ucode_segments`.
   - Clear `CTXSW_MAILBOX(0)` and the DMACTLs, start GPCCS and FECS, and wait for `0x409800` bit 0. New note `0x4c470007` holds the µs to init-complete, or `-errno`.
   - Set the ctxsw watchdog (method `0x21`, `0x7fffffff`), then ask for the image size (method `0x10`), polling `0x409800` for the reply. Step 4 uses that size, and on this path it sends no further method.
   - Scratch (netlist plus unpack workspace, about 80 KiB) comes from `nv_rs_clock_store_alloc`, the same way the ACR path gets it. Nothing large goes on the stack.

## A note on the shared legacy FECS helper (not changed here)

`pre_gsp_boot::fecs_method_push_mmio` has two problems:
- **Wrong mailbox, no polling.** It reads `NV_PGRAPH_PRI_FECS_CTXSW_MAILBOX_0 = 0x409040` straight after the push. On Maxwell/Pascal, `CTXSW_MAILBOX(0)` is `0x409800`, cleared through `0x409840`; `0x409040` is the generic falcon `MAILBOX0`. FECS replies asynchronously, so even the right register needs polling. As written, step 4 can't see a reply on any legacy chip.
- **Method 4 may be the wrong method.** `FECS_METHOD_GOLDEN_IMAGE_SAVE = 0x4` doesn't match nvgpu, where `0x04` is `halt_pipeline` and `0x09` is `wfi_golden_save`. If the helper is fixed, that constant would start being sent.

We left the shared helper alone because we can't test GM20x or Pascal. If you'd like it fixed for all legacy chips, we're happy to follow up.

## Testing

- **Checks:** `cargo fmt --check` and `clippy -D warnings` pass. `cargo test --workspace --lib`: 966 passed. `tools/validate_all.sh` (without `live`) gives the same results as master on this host; the failures are host-toolchain only (no static libc, non-PIC C fixtures, and the guest build).
- **Hardware:** Tesla M10 die (GM107GL) in a disposable VFIO QEMU guest, warm-stock (nvidia_rs has no GM107 devinit). Branch merged with #270, #286 and the GM107 FIFO PR. Notes:
  ```
  4c470005 00000011   gm20x.fw: 17 records
  4c470003 00000000   no ACR
  4c470007 00000014   FECS init-complete after 20 us
  4c470004 0001a800   GR context image size from FECS (was the 0x180000 fallback)
  ```
  `cuInit` → device queries pass. `cuCtxCreate` still waits on GR, because GM107 GR init and golden-context generation (SW_NON_CTX_LOAD / bundle / method init, bind, WFI_GOLDEN_SAVE) aren't on this path yet. That's the next step, and the netlist this PR loads carries the regions it needs.

Evidence: [O] means behaviour observed on the card under stock 580.178.04 (register reads) and under this branch (bringup notes). The load sequence follows nouveau and nvgpu; it was not derived from REA. The netlist bytes are NVIDIA's and stay in the user-extracted `gm20x.fw`. Nothing is added to the repository.

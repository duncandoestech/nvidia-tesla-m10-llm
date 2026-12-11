# Code reading: what nvdriver does on GM107 (upstream f817744, 2026-12-02)

## Chip identification
- `src/nvidia/src/gpu/legacy_hal.rs`: `ChipId::Gm107` is modeled (Maxwell 1, HAL index 0x18).
  `legacy_hal_original.rs:94` row `(0x18, 0x11, 0x07, ...)` = arch 0x110 impl 7.
- `gv100_power.rs:523` lists device id `0x13bd` (M10) in its power table.
- Firmware pack for GM107 = `nvidia-rs/580.178.04/gm20x.fw` (`kernel/firmware_pack.rs:85`), extracted from
  NVIDIA's 580.178.04 `nv-kernel.o_binary` by `tools/extract_gv100_firmware.py`.

## Bring-up path (`kernel/adapter_start.rs`, `boot_maxwell_pascal_pre_gsp`)
1. Note 0x4c470001 = HAL index, 0x4c470002 = stage (1, 2, 3).
2. Loads the firmware pack (note 0x4c470005 = record count, 0 if missing).
3. VRAM sizing: Maxwell reads `0x10f20c`.
4. ACR: GM107/GM108 have **no ACR** (`_nv016915rm` returns 0x56), so note 0x4c470003 = 0 and it moves on.
   That is good for us: GM107 needs no signed HS-falcon secure boot (unlike GM20x/Pascal).
5. FECS golden-context size: pushes FECS method 0x10 (`DISCOVER_IMAGE_SIZE`) and reads the answer.
   If FECS doesn't answer, it falls back to a fixed 0x180000 (note 0x4c470004).
6. With `runtime_engines=1`, it activates the "legacy runtime" (`rmapi_node::activate_legacy_runtime`)
   and parks a thread that services telemetry.

## The gap that matters
- **Nothing in the Maxwell/Pascal path loads FECS/GPCCS microcode** (the graphics/compute context-switch
  falcons). `gr_bringup.rs` (netlist decode, golden context, FECS start) is wired only for GV100.
- On a freshly reset GPU (VFIO resets the die before the guest sees it) FECS is not running, so step 5
  gets no answer and any channel that needs a GR context cannot run compute work.
- Issue #84 (GTX 960 / GM206) names this as one of its walls: "missing FECS/GPCCS netlist boot".
- On GM107 specifically, FECS/GPCCS firmware is **not signature-checked** (no ACR on Maxwell 1). nouveau
  boots GM107 GR with its own or NVIDIA's unsigned ucode. So GM107 is the one Maxwell where a FECS
  bring-up could be done without any secure-boot work, using the netlist inside 580.178.04.

## Expected result before testing
- Bind + stage notes: likely yes.
- nvidia-smi: maybe (Pascal cards got this far).
- cuInit / CUDA kernels: likely no (CE caps, class list, then FECS).

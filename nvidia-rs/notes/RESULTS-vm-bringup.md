# Results: nvdriver on a Tesla M10 die (GM107)

## TL;DR (2026-12-02, overnight run)

- **nvdriver as shipped does not work on the M10.** It doesn't bind at all: the product table
  has no `10de:13bd` entry, so probe returns ENODEV without a message.
- **With 12 small patches it gets most of the way through CUDA context creation:**
  - It binds, and `nvidia-smi` works.
  - `cuInit`, the device queries (cc 5.0, 5 SMs) and every RM call CUDA makes return success.
  - Channels, TSGs, runlists, compute (0xb0c0) and copy (0xb0b5) objects all work.
  - The copy engine (CE0) runs pushbuffers.
- **FECS/GPCCS boot.** NVIDIA's own GM10x ctxsw ucode was pulled from the 580.178.04 blob
  (netlist descriptor `0x11482b8`, found with a new scanner) and loaded non-secure through the
  falcon ports. Result:
  - FECS reports init-complete in 20 µs.
  - It answers the size queries: GR context image 0x1a800 bytes, PM image 0x1700.
- **Current wall: GR initialisation and the golden context.** `cuCtxCreate` still hangs
  waiting on its first GR work, because GR never gets its first context:
  - The scheduler wants TSG 2 on GR (`ENG_STATUS 0x10021002`).
  - FECS never has a valid next or current channel (`0x409b04`/`0x409b00` = 0).
  - Stock, by contrast, ran WFI_GOLDEN_SAVE (method 0x9) after boot.

  nvdriver has no Maxwell-1 GR init (floorsweeping, bundle/method init) and no golden-context
  generation. That's the next real block of work, likely several days.
- **Second gap: no devinit.** After a VFIO reset the die is not POSTed, and nvdriver doesn't
  run devinit. Every run therefore loads the stock driver first, unloads it, then loads
  nvidia_rs (`GUEST_WARM_STOCK=1`).
- **Production on testhost was not touched.** All tests ran in a throwaway QEMU guest using VFIO
  passthrough of **one** M10 die (06:00.0). That die is back on `nvidia` now. See "Testhost
  state" at the bottom.

### Progress ladder (cuprobe, warm-stock VFIO guest)

| run | patch added | furthest step |
|---|---|---|
| r0 | none (upstream f817744) | no bind (ENODEV) |
| r1 | product entry 0x13bd | nvidia-smi OK; cuInit fails (CE_GET_ALL_CAPS 0x56) |
| r2 | upstream PR #191 (CE caps) | cuInit + device queries OK; CtxCreate fails at GET_ADDR_SPACE_TYPE |
| r3 | USERD fixes (chid 0 at offset 0) | channels/objects allocate; CtxCreate: TSG schedule NV_ERR_TIMEOUT |
| w6 | NV_PFIFO_BAR1_BASE (0x2254) programmed | BIND_ERROR gone; SCHED_ERROR 0x20 (bad TSG entry) |
| w7 | Kepler/Maxwell TSG runlist entry format | runlist submits complete; CtxCreate INVALID_VALUE |
| w8 | channel class 0xa16f (KEPLER_CHANNEL_GPFIFO_B) | same; CUDA silently gives up after creating CE channels |
| w9 | stock GM107 CE caps / engine list / GR caps / ECC answers | CE object on GR channel: INVALID_STATE |
| w11 | GM107 PTOP engine→runlist table; GRCE default | **every RM call OK; CtxCreate hangs on GR work** |
| w12 | (diagnostic) register dump during the hang | GR waiting on ctx load; FECS halted |
| w13 | FECS/GPCCS boot from the GM10x netlist | **FECS up** (init 20 µs, ctx 0x1a800, pm 0x1700); GR idle, ctx INVALID |
| w15 | PGRAPH FIFO enable 0x400500, FECS exceptions 0x409c24 | no change: FECS never gets a channel |
| s5/w14, s6/w16 | (diagnostic) FECS window + GR inst block, stock vs rust | stock did golden save (method 9); rust GR ctx is zeros |

## What each fix was, and why

All of them are in `patches/working-tree-vs-f817744.diff`; one script per fix is in `scripts/patch_*.py`.

1. **Product table** (`hardware/generated.rs`): adds `0x13bd "Tesla M10"`, route Proprietary.
   Without it `KernelGpu::prepare` refuses the GPU.
2. **PR #191** (upstream, open): `CE_GET_ALL_CAPS` for pre-Volta.
3. **USERD offset 0** (`rmapi/gpu.rs`, `rmapi/node.rs`): RM-owned USERD is `chid * 512`, so
   channel 0 sits at offset 0. Upstream treated 0 as "no USERD", which made
   GET_ADDR_SPACE_TYPE and the USERD mmap fail for chid 0.
4. **NV_PFIFO_BAR1_BASE** (`kernel/rmapi_engine.rs` `activate_legacy`): the legacy path never
   wrote 0x2254, so PFIFO raised BIND_ERROR 2 (SNOOP_WITHOUT_BAR1) on every channel. The GV100
   path does write it (`set_bar1_userd_base(1, 0)`). The patch also moves the user VRAM heap
   up 1 MiB so it can't overlap the USERD slots at VRAM 0.
5. **TSG runlist entry** (`gpu/legacy_hal.rs` `encode_runlist_tsg_v1`): the upstream encoding
   (type bit 0, id in word 1) made PFIFO raise SCHED_ERROR 0x20. The fix uses the Kepler–Pascal
   layout that nouveau and nvgpu use:
   - word0 = `id | TYPE_TSG (bit 13) | scale<<14 | timeout<<18 | len<<26`
   - word1 = 0

   This affects Pascal too; it's worth checking whether Pascal hardware accepts the upstream
   form.
6. **Channel class** (`providers/class_db.rs`, `rmapi/channel.rs`, `rmapi/gpu.rs`): stock 580
   advertises 0xa16f on GM10x, not 0xb06f (the GM20x class). Class lists were recorded and
   diffed (`data/recordings/diff-*.txt`).
7. **GM107 recorded answers** (`rmapi/gpu.rs`): GM107 returns the stock driver's recorded
   responses for these four:
   - `CE_GET_ALL_CAPS`: CE0 + CE2, with CE2 the GRCE. Upstream claimed CE0..2.
   - `GET_ENGINES_V2`: 7 engines.
   - `GR_GET_CAPS_V2`
   - `GPU_QUERY_ECC_STATUS`: NOT_SUPPORTED.

   Upstream's CE1 doesn't exist on GM107, and CUDA quietly abandoned context creation when it
   saw it.
8. **Engine→runlist table** (`kernel/rmapi_engine.rs` `engine_runlist`): upstream hard-codes the
   GV100 PTOP table. GM107's PTOP (`data/gm107-ptop.txt`, decoded) is:
   - GR → runlist 0, CE2 (GRCE) → 0
   - CE0 → 4
   - the video/security engines → 1, 2, 3
9. **GRCE default** (`rmapi/channel.rs`): a copy object allocated with no params on a channel
   that already has a runlist gets the CE on that runlist. Stock does the same: it puts CE2 on
   the GR channel. Upstream always picked CE0, which conflicted with the runlist (INVALID_STATE).
10. **FECS/GPCCS boot** (`kernel/rmapi_engine.rs` `m10_fecs_boot`, GM107 only): this follows
    nvgpu/nouveau's non-secure external-firmware path:
    - Write DMEM via `+0x1c0/0x1c4`, and IMEM via `+0x180/0x184` with a tag per 256 B at
      `+0x188`.
    - Set `0x260 = 0` before loading and `0x260 = 1` after.
    - Clear the mailbox and DMACTL, then start GPCCS and FECS (`CPUCTL = 2`).
    - Wait for `CTXSW_MAILBOX(0)` bit 0.
    - Send methods 0x21 (watchdog), then 0x10, 0x16 and 0x25 (sizes).

    The netlist is pulled in with `include_bytes!` from testhost's
    `/data/nvdriver-m10/netlists/`. It is NVIDIA firmware extracted from Duncan's own driver
    package, so it is **not** committed here.
11. **PGRAPH FIFO enable** (`0x400500 = 0x00010001`, `0x409c24 = 0x000e0000`): stock values,
    from the tail of nouveau `gf100_gr_init`. Harmless, but not enough on its own.
12. Debug only: M10DBG probe prints, the `m10_trace=1` ioctl trace, runlist-timeout register
    dumps (`0x4d3x` bringup notes), and a PTOP dump.

## Hang state (w12, `data/hang-w12.txt`)

| what | value | meaning |
|---|---|---|
| CCSR chid 0..11 | inst bound, `0x12000000` | busy, pending |
| PBDMA0 GP_GET/GP_PUT | 2/2, chid 2 | GR channel pushbuffer fetched |
| PBDMA1 GP_GET/GP_PUT | 0x1d/0x1d, chid 1 | CE channel fetched and executed |
| ENG_STATUS GR (0x2640) | `0x90021002` | busy, next = TSG 2: ctx load pending |
| FECS CPUCTL 0x409100 | `0x10` | halted (never started) |
| GPCCS CPUCTL 0x41a100 | `0x10` | halted |
| PFIFO_INTR / BIND / SCHED errors | 0 | FIFO side is clean now |

## FECS / GR findings (w13 to w16)

- **Netlist scan** (`tools/scan_netlists.py`, `data/netlist-scan.jsonl`): 74 GR netlists are in
  the 580.178.04 blob.
  - Five have the older 32-region Maxwell layout.
  - `0x11482b8` is the GM10x one: it's the smallest, its FECS IMEM is 16431 B and its GPCCS
    IMEM is 10103 B.
  - Its SW_NON_CTX_LOAD values match 125 of 181 live registers read under stock. The GM20x
    candidate matches 113 of 309.
- **Stock vs rust register diff** (`data/regs-diff-s5-w14.txt`), with a CUDA context live:
  - Stock has the GR and PFIFO interrupt enables on.
  - Stock has `0x400500 = 0x10001`.
  - Stock's FECS current and next channel = the golden/user instance, and its last FECS
    method was 9 with `0x409500` = bind pointer.
  - Stock's PMC_ENABLE has 8 more engine bits (0, 6, 14, 15, 18, 21, 26, 27).
- **Instance blocks** (`data/inst-s6.txt` vs `data/inst-w16.txt`): both set a GR context VA at
  `+0x210`. nvdriver's points at a zero-filled buffer, and it's unclear whether it is mapped in
  the channel VM at all.

## Next steps (not done)

1. **GR init + golden context for GM107.**
   - Apply the netlist SW_NON_CTX_LOAD and the floorsweeping config (1 GPC / 5 TPC).
   - Run bundle init (`0x400200` ICMD) and method init.
   - Bind a golden channel with FECS method 0x3 (`0x409500 = 0x80000000 | inst>>12`, wait for
     mailbox bit 4).
   - Run SW_CTX_LOAD, then save with method 0x9 (or nouveau's fake unload, `0x409b04` /
     `0x409000 = 0x100`).
   - Copy the image into each new TSG's context buffer, and map that buffer at the `+0x210` VA.

   References: nouveau `gf100_gr_init` and `gf100_grctx_generate` (ext-fw branch), nvgpu
   `gr_gk20a_init_golden_ctx_image`. nvdriver's GV100 `gr_golden` is the in-tree analogue.
2. **devinit**, so a cold or VFIO-reset die works without warm-stock. Also fix the FB size
   (nvdriver reports 3822 MiB POSTed / 16384 un-POSTed; the die has 8192).
3. Send fixes 1, 3–9 upstream as GM107 bring-up PRs, after checking them against Pascal. Fix 5
   (TSG entry format) probably matters for real Pascal too. Fixes 10–11 aren't ready.

## Upstream submission (2026-12-02, morning)

Two branches on testhost (`/data/nvdriver-m10/nvdriver`), each one commit on upstream master `db720ba`.
Copies are in `upstream/patches/`, with PR texts in `upstream/pr-*.md` and the #245 comment in `upstream/245-comment.md`.

| branch | commit | contents | hardware result (master + #270 + #286 + branch) |
|---|---|---|---|
| `gm107-fifo` | `e0443fd` | fixes 3–9 above, cleaned up (no debug code), 7 files, ~95 lines | identical to w11: all 373 RM calls OK, CtxCreate waits on GR |
| `gm107-ctxsw-netlist` | `a281c6e` | fix 10 redone on upstream's pack/unpack/netlist code: the extractor adds `0x11482b8` to `gm20x.fw`, and adapter_start boots FECS/GPCCS in the GM107 no-ACR arm and asks for the image size | `4c470007=0x14` (FECS init in 20 µs), `4c470004=0x1a800` (real size, was the 0x180000 fallback) |

- **Not sent, already in flight upstream:** fix 1 is #270, and fixes 2 and 7's CE caps are #191/#286 (#286 gets GM107 present=0x5 right). Fix 11 and the debug code stay local.
- **New upstream bug found:** `pre_gsp_boot::fecs_method_push_mmio` reads `0x409040` (falcon MAILBOX0) instead of `0x409800` (CTXSW_MAILBOX(0)) and doesn't poll. It also names method 4 "golden save", but in nvgpu 4 is halt_pipeline (golden save is 9). This is documented in the ctxsw PR and left unchanged.
- **Validation:** `tools/validate_all.sh` without `live`. The results are identical to unmodified master on testhost. The 14 C-fixture `test_*.sh` steps and `guest_build` fail on both, because testhost has no static libc and the fixtures aren't PIC.
- **Pushing:** push the two branches to a fork of upstream and open the PRs from there.
- **testhost firmware change:** `/usr/lib/firmware/nvidia-rs/580.178.04/gm20x.fw` was replaced by the 17-record pack. The old 16-record one is at `/data/nvdriver-m10/fw-new/gm20x.fw.orig-16rec`.
- **Test-harness lesson:** stop `nvidia-persistenced` before unbinding a die from `nvidia`. Otherwise the unbind blocks ("non-zero usage count"). `hwtest.sh` now does this.

## How to reproduce (on testhost)

```
cd /data/nvdriver-m10/nvdriver
export PATH=$HOME/.cargo/bin:$PATH && make modules -j12
GUEST_WARM_STOCK=1 GUEST_LD_LIBRARY_PATH=/repo/target/nv178/lib:/usr/lib64 \
  python3 tools/vm/run_vfio_guest_m10.py --bdf 0000:06:00.0 --driver rust --timeout 300 \
  --cmd "PATH=/repo/target/nv178/bin:\$PATH sh /repo/target/dbg3-rec.sh LABEL"
# results: reports/vfio-guest-0000_06_00_0-rust.log, target/rustrec-LABEL.log, target/guest-dmesg-LABEL.txt
```

Stock comparison: run the same command with `--driver stock`. `scripts/nvrec_diff.py STOCK NVDRIVER`
diffs two ioctl recordings.

## Testhost state

- Kernel args added: `intel_iommu=on iommu=pt`, needed for VFIO. Undo with:
  `sudo grubby --update-kernel=/boot/vmlinuz-7.3.4-200.fc44.x86_64 --remove-args="intel_iommu=on iommu=pt"`
- `/usr/lib/firmware/nvidia-rs/580.178.04/` was added (extracted firmware). Harmless, and
  deletable.
- Die 06:00.0 was moved to vfio-pci for the tests and then given back to `nvidia`; see the
  last commit. To test again, `scripts/01-host-setup.sh` rebinds it, or the harness does it
  itself.
- The guest kernel command line in the harness now includes `iomem=relaxed`, so bar0rd can read
  BAR0 while a driver is bound. This only affects the throwaway VM.
- Nothing else on testhost was touched. The other three dies and production containers kept
  running.

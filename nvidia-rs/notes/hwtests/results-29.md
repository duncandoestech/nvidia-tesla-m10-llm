# hwtest 29 (Claude took over from Hermes) — GM107 PMU boot

- 29a: PMU boot code (Hermes draft, fixed): bootloader DMA stuck 0x610, IRQSTAT 0x21 (EXTERR).
- 29b: + stock first-bind preamble (mmio-mmio2.txt l.270882-275606: 10a048|=1, 10a090|=0x10000, 058=2, FBIF 10a600..610 = 0,0,4,5,6, DMACTL=1): BL DMA done (0x612), PMU runs.
- 29c/d: PMU PC 0x0c10 = xdwait in the DMA helper 0x0b15; read of VA 0x0802e610 = surface (0x801e000) + 0x10610 from init overlay 0x17a2f. Surface is far bigger than 1 page.
- 29e: 512 KiB ZERO surface -> PMU INIT message after 231 polls, then die 06:00.0 FELL OFF THE BUS (D3cold). testhost rebooted 15:10 (Duncan OK), die back.
- surf1 (stock guest, read-only, pmusurf.py): stock PMU VA 0x8000000-0x80ba000 mapped (image VRAM, surface 0x801e000 VRAM to ~0x80a0000, then sysmem pages), PDB in VRAM, inst in sysmem, VA limit 0x27ffffff. Surface = RM board-object groups (perf/volt/therm/fan), InfoROM OBD/OEM copy, self-pointer at +0x10600. Dump: nvdriver/target/pmusurf-surf1.bin (contains board serial: do not publish).
- 29f (built, NOT run): surface filled from the stock dump (284 sparse words, serial left out, self-pointer = our VRAM). PMU boot still gated off (GM107_PMU_BOOT_ENABLED=false) pending Duncan OK, since a failure costs another reboot.
- 29f: stock surface -> PMU boots + idles (INIT posted, queues 0x5680/0x5700), die stays up; FECS still in 0xdbf loop.
- 29g: + replay of the stock RM<->PMU conversation (2547 PMU writes, mmio-mmio2.txt 290939-318909, handoff/stock-pmu-conv.txt). This time the PMU TRAPPED before INIT (CPUCTL 0x10, PC in trap handler 0x14c5, IRQSTAT 0x31), replay stopped after 2 writes. Guest finished; the HOST then HARD-FROZE (~15:36, during restore/hwhang start, no AER/IOMMU log). Duncan power-cycled 16:10. PMU boot gated OFF again.
- Offline decode of the stock RM->PMU commands (32 cmds, 2 queues, handoff/stock-pmu-conv.txt):
  - unit 0x18 (#1-6, 25, 26, 32): init/config RPCs (payload #1 = 370-word table).
  - unit 0x06 / 0x03 (#7-11, 28, 29): small control cmds (candidates for the FECS/PG handshake).
  - unit 0x04 (#12): points the PMU at surface buffer VA 0x8098000 (0x780/0x1200 B).
  - unit 0x11 / 0x14 (#13-20, 23, 24, 30, 31): clock/perf (values like 0x14b416a8 / 0x157c1770 are frequencies, not addresses).
  - unit 0x02 (#21, 22, 27, 456 words each): (reg, value) REGISTER SCRIPTS on FB/FBPA 0x10f2xx/0x10f9xx = memory-clock switch sequences. The "suspicious" values (0x80c0000, 0x82cf9000, 0x880a0000...) are register values in these scripts.
  - => a verbatim replay re-clocks VRAM: dangerous and almost certainly not what FECS needs. Next replay (if any) must EXCLUDE units 0x02/0x11/0x14 and only send the minimal set.
  - 29g froze before the replay got going (PMU trapped pre-INIT), so the freeze is not explained by the replay itself.
- 29h-k (stepwise, die left on vfio-pci, 1 guest/test): PMU reset before boot (PMC bit 13 off/on + scrub wait) fixed the intermittent pre-INIT trap (29i EXCI 0x00a014c5 = IMEM miss in trap handler) and the EXTERR. Stock cmds #1-#11 (unit 0x18 setup, 0x06/0x03 control) all accepted with stock replies (0x9 / 0x3) and stock queue positions. FECS still stuck.
- 29l: FECS r10 in the 0xdbf loop = 0xbadf5000: FECS gets the same PRI error as the host from 0x122234.
- 29n: stuck caller = 0x2836 in 0x2771 (FECS context-load routine, called from method handlers 0x35fa/0x3797/0x3c44).
- 29m: stock SYS ring-station master configs already equal stock; 0x1224xx/0x1226xx host-unreadable (badf510c). No effect, reverted.
- 29o: PMC_ENABLE ours 0xf011312c vs stock 0xbc35f16d; OR-ing in stock bits 0x0c24c041 -> 0xfc35f16d. No effect (kept).
- fecs1 (stock guest, read-only ICD sampling, 5.5M samples during cuCtxCreate): stock FECS passes the 0xdbf region only once -> under stock 0x122234 answers 0x1e almost at once.
- Guest flow is WARM_STOCK: stock insmod + nvidia-smi -L + rmmod, then ours. So the enabling state is either undone by stock teardown or set later (stock PMU clock cmds units 0x11/0x14 #13-20 are the main untested candidate; badf5 on a FECS-only target fits an unclocked unit).
- FECS ICD on stock (guest, read-mostly): STOP = cmd 0x0 (RSTAT idx4 0x0 -> 0x3), RREG 0x8, WREG 0x9 with data in 0x409208 (verified on r12), RSTAT 0xe, ICD addr reg 0x409204. JSTEP (0x6, addr 0x204) moved PC to 0xde9 but STEP (0x5) did not advance and JRUN (0x2) left PC at 0xde9, RSTAT4 0x8: stock FECS was in its idle sleep at 0x3ee4, so a stopped sleeping core does not execute. That VM s FECS was left broken (VM gone, harmless). Next: catch FECS awake (poll PC during a context create, STOP when PC is in 0x2771..0x2836, then STEP to 0xdf3).

## 29p ROOT CAUSE of the FECS hang: wrong GR netlist (2026-12-04 evening)
- Stock FECS IMEM dumped read-only in a stock guest (target/fecsimem-imem1.bin) shares no code with handoff/fecs.txt.
  Scan of all 1687 RM descriptors: stock FECS code = region 1 of netlist desc 0x1147e08 (byte-identical).
  Our driver loaded 0x11482b8 (picked earlier by a SW_NON_CTX_LOAD match heuristic); nearly every GR region differs
  (FECS/GPCCS code+data, bundle/method/ctx reg lists). Region 0x12 = 0x15 (0x1147e08) vs 0xc (0x11482b8).
- Fix: extractor LEGACY_FAMILY_DIRECT gm20x += 0x1147e08; GM10X_NETLIST = 0x114_7e08. gm20x.fw rebuilt (18 records,
  205535 B) and installed to /usr/lib/firmware/nvidia-rs/580.178.04/; old pack backed up to fw-backup/gm20x.fw.pre-1147e08.
- Result (29p, PMU boot still on): FECS idle at stock idle PC 0x3ee4, golden image size 0x1a900, GOLDEN SAVE COMPLETES
  (0x4747000c=0, mailbox0=1). cuCtxCreate still times out later: after golden, RM_CONTROL 0x2080012f -> 0x56, then
  nothing; channel 2 GP_PUT=1, GP_GET=0 (PBDMA never fetches); PBDMA0 regs read 0xbad00200.
- Breakpoint notes: falcon IBRKPT 0x098/0x09c need ICD EMASK (cmd 0x7, bit 23 EXC_IBREAK) - not used in the end.
- To revisit: is the PMU boot still needed (0x122230 theory was netlist-specific)? 29o PMC_ENABLE block likely unneeded.

## 29q-29ar: cuprobe PASSES on GM107 (2026-12-04 night)
All tests on die 06:00.0, one guest per test, die left on vfio-pci; grader :8097 200 throughout.
- 29q-29ad: matched stock FIFO init (17 writes), GR hw-init (289 writes, trace l.303291-303603, minus 0x400080-0x400090),
  BLCG/SLCG gating (119 writes, l.304010-304128), FECS methods 0x16/0x25. No change on their own (kept: they match stock).
  0x400080/88/8c/90 written before the falcons load stalls the golden replay ICMD at op 0x295 (bisected 29ac/29ad).
- 29ae/29af FIX 1: per-channel GR ctx had no golden image. CE scrub copy reported Done without copying and
  gr_ctx_vram is not the golden buffer, so FECS's load check (ctx +0xfc == 0x600dc0de) failed and GPCCS never got
  method 2. Now golden_ctx_copy(): page-walk GOLDEN_CTX_VA in the golden PDB, PRAMIN-copy main_sz bytes.
  Result: GPCCS loads the ctx, FE gets 0xb0c0, PBDMA drains, no faults; cuCtxCreate still hangs.
- 29ag/29ah: dumped CUDA channel 0 pushbuffer at GET and the SET_REPORT_SEMAPHORE target (sysmem): never released.
- 29ai FIX 2: GR debug words 0x400080=0x3003c2 / 0x400088=0x1bfe7 (stock values) written AFTER the golden save.
  GR now executes CUDA's methods; next stop: GR intr bit 19 (FIRMWARE_METHOD), trap 0x400704=0x10510 (subch 1,
  B0C0 SET_FALCON04), data 0x419e10 (SM_DBGR_CONTROL0).
- FECS ucode: handler 0x1e37 dispatches by class/method; 0x510 -> 0x1934 -> priv check 0x17cb. Check reads the ctx
  header copy at DMEM 0x5a0 (+0xa0 config: 2 = use map) and DMAs 256 B of the map from VA(+0xa4/+0xa8) into DMEM
  0x400; bit clear -> deny -> iowr 0x30700 (host sees FIRMWARE_METHOD). Stock never raises a GR intr (trace).
- 29aj FIX 3a: priv access map filled with nvgpu gm20b wl_addr_gm20b (30 regs) + gr_gk20a_init_access_map rule.
  Still trapped: FECS DMEM 0x400.. read all zero (29ak).
- 29al/29am FIX 3b: patch buf VA 0x4_004d_e000 and priv map VA 0x4_003a_0000 (stock's) are taken by CUDA's own
  allocations in our VA spaces; the globals mapper keeps existing PTEs, so FECS read CUDA memory (phys 0x580000).
  Moved to 0x1_00c0_0000 / 0x1_0100_0000 (after the attrib CB, next to the CB VAs that CUDA leaves free).
- 29an: cuCtxCreate RETURNS. cuMemAlloc -> 208 CUDA_ERROR_ALREADY_MAPPED.
- 29ao-29aq: nvrec now also logs UVM ioctls (scripts/nvrec.c; old .so in fw-backup/) and class-0x40 alloc params.
  Alloc for 0x12c0000 came back PAGE_SIZE=HUGE, size 0x1400000; CUDA mapped 0x1400000 at 0x4_0092_0000 and put the
  next alloc at +0x12c0000 = inside it.
- 29ar FIX 4: rmapi/memory.rs page_size(): no 2 MiB pages on Maxwell (set_huge_pages_supported(false) at engine
  start for Maxwell): default -> 64 KiB big page, explicit HUGE refused (RM memmgrDeterminePageSize /
  _memmgrPickDefaultGpuPageSize). Tests 971 pass.
  RESULT PASS: all 17 cuprobe steps rc=0 (cuInit .. CtxCreate, MemAlloc, HtoD, DtoH, MemsetD32, ModuleLoadData,
  GetFunction, LaunchKernel, CtxSynchronize; kernel output + copy roundtrip checked). Full log:
  /data/nvdriver-m10/hw-29ar-PASS-guest-full.log.
- Debug notes still in: 29q GR intr notes, 29r snapshot (FECS DMEM 0x400-0x6c0, 22 reg ranges), 29ag/29ah/29al/29am
  pushbuffer/semaphore/priv-map walks, 0x4747_0e8c-e8f. To clean up once stable. Also to revisit: PMU boot and 29o
  PMC block likely unneeded; scrub CE copy on Maxwell is broken in general (reports Done without copying).
- 29as (repeat of 29ar, no changes): RESULT PASS again, 17/17 rc=0, grader 200.
- 29at: GM107_PMU_BOOT_ENABLED = false -> RESULT PASS 17/17. PMU boot is NOT needed (it was a netlist-era theory); left OFF.
- 29au: stripped the 29q/29r/29ag-29am hang instrumentation (service_interrupts snapshot + walk helpers; copy of the
  instrumented file in fw-backup/rmapi_engine.rs.29at-instrumented) -> RESULT PASS 17/17, 971 tests pass, grader 200.

## 29av-29bh: cold start, stress test, multi-process fix (2026-12-04 late night)
- 29av COLD START (hwtest-vfio-cold.sh, no stock POST in the guest): testhost froze at once (journal ends 21:58:28), back
  22:12. Parked until the driver has devinit. Do not rerun without Duncan.
- custress (scripts/custress.c, built to target/custress; harness hwtest-vfio-stress.sh + target/stress-run.sh):
  1000x 1 MiB alloc/free, 3x 256 MiB, HtoD ~1.6 GB/s, DtoH ~1.4 GB/s, 200 vadd launches over 64M floats in 14.9 s,
  full CPU verify. PASSES as the first CUDA process.
- A SECOND CUDA process in the same guest hung in cuCtxCreate. Snapshot lesson: the 29r snapshot fired only once
  per unchanged-PBDMA streak, so 29ba-29be captured process 1 mid-run, not the hang (now fires every 30 polls).
- Real cause (29bf): process 2 CE channels 8-11 PENDING (CCSR 0x11000001), PBDMA1 empty, CE0 engine status
  0x10013001 still holding process 1 TSG 1. preempt_group skipped HW TSG preempt for runlists 1..=5 (GV100 video);
  on GM107 runlist 4 is CE0. FIX 29bg: video skip limited to 1..=3 on Maxwell.
- 29bh (stripped build + fix): custress PASS, cuprobe PASS, custress PASS back to back. 971 tests, grader 200.
  Instrumented builds kept in fw-backup/ (rmapi_engine.rs.29bg-instrumented).

## 29bk/29bl: all four M10 dies (2026-12-04)
- Committed tree (51b94d5) via hwtest-vfio-die.sh LABEL DIE (copy of the stress harness, die as arg, no lint/test gate).
- Dies 03, 04, 05, 06: driver loads, custress PASS, cuprobe PASS, custress PASS (three processes per guest) on each.
- Grader container stopped for die 03 (Duncan: Brad stopped, grader not needed). All four dies left on vfio-pci.
- "guest rc=1" in the harness log is normal (runner exit; guest_run_rc 0, qemu_rc 0), same on passing 06 runs.

## 29bm-29bu: several dies in one guest (2026-12-04/05)
- Harness: hwtest-vfio-multi.sh LABEL DIE... (MULTI_SCRIPT=, DEV_A/DEV_B), guest target/multi-run.sh (each die
  stress+probe, then all dies stress in parallel; results in target/multi-LABEL.txt), multi-run2/3.sh = devmem
  register dumps (regs-LABEL.txt; /tmp/regtab.py tabulates).
- Runner fix: warm-stock created only /dev/nvidia0, so only die 0 got POSTed; now a node per die + abort unless
  stock nvidia-smi lists every die (NV_RS_VFIO_WARM_INCOMPLETE).
- 29bm/29bn/29bo: second die hung in every order; channels PENDING+BUSY, PBDMA no channel, GR idle. 29bp healthy
  single-die regs for diff. 29bq: die 04 channel inst blocks at 0xfc175.. = inside its own UVM root (0xfc174000,
  16 KiB). 29br: UVM retain_gpu UUID lookup missed for EVERY die -> fallback minor 0 -> page tree built on die 0.
- Cause: legacy activation never set facts.uuid (GID_INFO answered a synthetic UUID). Fix 6c87ac1: fuse-derived
  UUID (same regs stock reads); matches stock UUIDs (die 03 GPU-7fc4ba4f..., die 04 GPU-6e6d53c8...).
- 29bs: dev1 first PASS. 29bt 2 dies all PASS incl. parallel. 29bu 4 dies (03-06) in one guest: each die
  stress+probe PASS, all four stress in parallel PASS; ~1.6/1.4 GB/s per die; no AER/DMAR; all dies present.
- Commits c101388 (runner guard), 6c87ac1 (UUID). Not pushed.

## 29bv-29bx: die-to-die copies and PCIe Gen3 (2026-12-05)
- Topology: 4 dies behind on-card PLX PEX 8747 (02:08/09/10/11), uplink Gen3 x16 to root port 00:02.0 (X79/E5).
  ACS ReqRedir/CmpltRedir ON on the downstream ports -> P2P is routed up to the root complex (and in a VM the
  IOMMU must translate guest BAR addresses anyway). Changing that = host kernel ACS param, Duncan's call.
- p2pprobe (scripts/p2pprobe.c, guest target/p2p-run.sh, output target/p2p-LABEL.txt): canAccessPeer = 1 for all
  12 pairs; cuMemcpyPeer works and verifies.
- 29bv baseline: everything capped ~1.6 GB/s (pinned HtoD/DtoH, peer copy). Host lspci: dies at 2.5 GT/s x8
  while our driver runs (stock raises the link at init, drops it to 2.5 at unload; we never raised it).
- Fix e661e10: stock link-speed sequence (trace l.309542-309551): 0x8b8c0|=4, 0x8c040 bits 19:18=0, trigger bit 0,
  wait, restore 0x8b8c0. Notes 0x4c47_0020/21 = 0x88088 before/after (0x10810100 -> 0x10830100), 0022 polls.
- 29bw die 06: Gen3, pageable HtoD 1.6 -> 5.4 GB/s, stress/probe/stress PASS. 29bx 4 dies: pinned HtoD/DtoH
  ~5.7 GB/s each, peer copy die0 -> die1/2/3 ~5.4 GB/s (3.4x), 0 mismatches. No AER/DMAR.

## 29by-29cp: llama.cpp on the four dies under nvidia_rs (2026-12-05)

- 29by/29bz: llama-bench (tuned build, Qwen3.6-35B-A3B UD-Q4_K_XL, 4 dies, layer split) could
  not load: "cudaMalloc failed: invalid argument" for 5.5 GiB on device 0.
- 29ca/29cb: CUDA saw 3822 MiB per die, single allocations > 3 GiB failed. Root cause: GM107
  VRAM sized from 0x10f20c = one FBP (4096 MB). Stock reads FBP count 0x22438 = 2 and sums
  0x11020c/0x11120c (0x1000 MB each). Second bug: Maxwell1/2 split used hal_index <= 1 but
  GM107 hal_index = 0x18. Fixed in 2792749: die 06 now 7918 MiB, 7 GiB single alloc, 256 MiB
  chunks fill 7424 MiB, stress/probe pass (29ce/29cg).
- 9p reads the model at ~87 MB/s (29cg); GUEST_MODEL_DISK attaches it as read-only virtio
  /dev/vda (3 GB/s). Commit 46f03c6.
- 29ch, 29cn: stock 580.196 nvidia.ko oopsed in the warm step (NULL deref in _nv027716rm via
  rm_init_adapter, nv_open_q) and the guest hung to the host timeout; intermittent (29cj, 29ck,
  29cp warm fine). Runner now gives the warm step 90 s (NV_RS_VFIO_WARM_HUNG + poweroff) and
  hwtest-vfio-multi.sh retries up to 3 times.
- QEMU runs under sudo; the runner's subprocess timeout only killed sudo and the root QEMU
  survived (29cn). Runner now passes -pidfile and kills it with sudo on timeout.
- 29ck: 4 dies, GGML_CUDA_P2P=1: model loads (4 x 7918 MiB), then llama-bench hangs (killed
  at 2400 s).
- 29cl/29cm (die 06): test-backend-ops: all op types pass vs CPU (FLASH_ATTN_EXT 4040/4040,
  676 s); MUL_MAT aborts on a llama.cpp GGML_ASSERT(convert_func != nullptr) for a type pair
  on CC 5.0 (not the driver; all MUL_MAT cases before it pass). -ngl 8 bench: pp64 4.72,
  tg16 1.18 t/s (CPU-bound).
- 29cp: P2P OFF works: 4 dies -ngl 99: pp64 12.17, tg16 3.08 t/s; 2 dies -ngl 18 works.
  GGML_CUDA_P2P=1 hangs on 2 and 4 dies; at 420 s no interrupt pending anywhere (0x100,
  0x2100, PBDMA, GR all 0), no MMU fault: a wait that never completes (cross-die semaphore /
  peer-mapped write), not a fault. Sync cuMemcpyPeer (p2pprobe) works.
- 29cq: stock driver baseline in the same 4-die VM oopsed (same _nv027716rm NULL deref) ->
  compare against the repo bare-metal stock numbers (580.178, pp512 85.3 / tg128 15.60).
- 29cr: OURS, 4 dies, P2P off, pp512/tg128 r2: **pp512 25.40 +- 0.10, tg128 3.09 t/s**.
- 29ct/29cu clkprobe (die 06, FMA PTX kernel + 512 MiB DtoD): ours effective SM clock 365 MHz,
  DtoD 10.9 GB/s; stock 936 MHz, 70.9 GB/s. Dies stay at boot clocks under nvidia_rs: the
  whole llama gap. Raising clocks = PMU perf commands = needs Duncan's OK (freeze risk).
  Also reported attributes are V100 copies (clockRate 1530 MHz, memClock 877 MHz, bus 4096
  bit, HBM2, 8 FBPs); stock GM107: 1032.5 MHz, 2600 MHz, 128 bit. Cosmetic for llama; the
  2080 FB/perf controls need a per-chip profile (not done).
- 29cs: P2P_ENABLE p2pprobe: cuCtxEnablePeerAccess ok, first direct 4 KiB peer copy hangs
  (no intr/fault). README: stock reports M10 dies GNS (no P2P). Fix 406162c: GM10x reports no
  PCIe peer caps. 29cv: canAccessPeer 0, enablePeerAccess 217, staged copies 5.4 GB/s 0
  mismatches, llama with GGML_CUDA_P2P=1 runs (pp64 12.17 / tg16 3.08).
- Runner: 0149696 warm watchdog + sudo QEMU stop; 9392fd3 stream console, stop QEMU 5 s after
  NV_RS_VFIO_WARM_HUNG (29cv attempt 1 sat out 30 min before). 29cw smoke OK.

## 29cx-: nvidia_rs on the host (no VM) and in containers (2026-12-05 morning)

- Die 06 alone: stock warm on the host (vfio-pci -> nvidia, nvidia-smi saw Gen3 8192 MiB),
  stock stack unloaded, insmod nvidia_rs pci_target=0000:06:00.0: clean. In a mount namespace
  (nvrs-ns.sh): nvidia-smi -L, cuprobe PASS, custress PASS (HtoD 5.6 GB/s), allocprobe 7918 MiB,
  clkprobe 365 MHz / 10.9 GB/s (same as in the VM). iommu=pt -> identity domain, so the
  driver's page_to_phys DMA addresses work on the host as in the guest.
- Container (unprivileged, Ubuntu 22.04 CUDA image m10poc-build): cuInit NO_DEVICE until
  (1) /sys/module/nvidia/initstate exists (shim dir bind-mounted at /sys/module; our module is
  nvidia_rs) and (2) /dev/char/195:255 (+ 195:N) links exist (libcuda stats them, else looks
  for nvidia-modprobe and gives up before opening nodes). /proc/driver/nvidia is ours already
  (ModifyDeviceFiles 0). runc refuses mounts under /proc, but none are needed.
  -> cuprobe PASS, custress PASS in the container.
- All four dies on the host: tools/host/load-host.sh warms each die with stock ON ITS OWN
  (bind, nvidia-smi, unbind; the stock oops was only seen with several dies opened at once),
  then unloads stock and loads nvidia_rs on all four. Stock refuses to load with no free GPU,
  so it is modprobed after the first die is released. nvidia_modeset reappeared after the
  unload loop (likely the nvidia_gpu_exporter service polling nvidia-smi); removed by hand.
- 4 dies in an unprivileged container (tools/host/nvrs-docker.sh, p100-llamacpp-test image,
  --memory 4g): cuprobe PASS on every die; llama-bench Qwen3.6-35B-A3B Q4_K_XL -sm layer
  -fa 1: **pp512 25.40 +- 0.10, tg128 3.09 t/s** = identical to the VM -> the gap to stock
  (85.3 / 15.6) is GPU clocks, not VM or CPU. Commit 803af47.
- testhost state left: all 4 dies on nvidia_rs, stock nvidia modules not loaded. Back to the
  VM workflow: tools/host/unload-host.sh DIE for each (die -> vfio-pci). Back to stock for
  the grader: reboot (or unload-host + modprobe nvidia with the dies' override cleared).

## 29cy-29db: clocks to stock P0 (Duncan OK 2026-12-05)

- Stock trace: CPU-side P0 switch after the golden ctx (mmio-mmio2.txt l.309443-309485 PWM
  voltage 0x20344 0x2e -> 0x46, l.309605-309712 GPCPLL + 0x137040 PLL, l.310932-310972
  0x1370e0 PLL); stock reverts all of it at unload (l.823177-825583) -> boot clocks after warm.
- 29cy: devmem replay in a guest (target/clk-up.sh): SM 365 -> 936 MHz, stress/probe PASS.
  Commit 3fe16c1 puts it in the driver (gm107_clocks, default 1). 29cz 4 dies: 927-946 MHz,
  llama pp512 32.51 / tg128 3.27 (memory still 10.8 GB/s).
- Memory clock = PMU: stock cmd #27 (unit 0x02, 456-word register script at DMEM 0x5800,
  queue 0) between same-value and new FB writes 0x10f468/420/400/410/440/444; PMU rewrites
  the script header word 1 0x1b -> 6 when done. #21/#22 are the same kind of script with
  unchanged FB words (not replayed).
- Ported the GM107 PMU boot (stock surface, cmds #1-11) from fw-backup/pre-commit into
  rmapi_engine.rs, run at the END of run_gm107_golden, then gm107_mclk_p0 (#27 + FB words).
  Opt-in module parameter gm107_mclk=1 (default 0). UNCOMMITTED: the surface table holds
  InfoROM OBD board data (part numbers, no serial) -> Duncan's call. Pre-port copies:
  fw-backup/*.pre-mclk.
- 29da die 06: DtoD 10.8 -> 70.3 GB/s (stock 70.9), stress/probe PASS.
- 29db 4 dies VM: 927-946 MHz, 70.1-70.3 GB/s, stress/probe PASS; llama pp512 77.88 /
  tg128 14.52. Host-native, 4 dies, unprivileged container: pp512 77.97 / tg128 14.53
  (stock bare metal 85.3 / 15.6 = 91 % / 93 %).

## 2026-12-05: Inkling 2 Mini on all four M10 dies (Megla Scream-P100 ink2 @0bf52fd, ported to 4 cards)

- Port (scratch, Megla's tree untouched): /data/inkling2/m10-4x (src, build/ink2_v4 = -DINK2_NC=4 sm_50, ink2-4x.patch). FF split
  320/320/256/256 (64-col units, Megla poc-4x idea) zero-padded to 320; exchanges over all cards summed in card order; worker a card;
  4-way argmax / DSpark / DFlash2 merges; P.Wf >= N x N; vt[NC]. Sampling forced greedy with 4 cards. 200 greedy tokens identical to
  the 1-die engine (ink2_1c sm_50) on a fixed prompt.
- Settings: abliterated weights, ctx 40960, INK2_PF_CHUNK=1024 (frees VRAM: all experts 4.09 GiB/die in VRAM, 0 in RAM),
  INK2_1C_MARGIN_MB=512, DFlash 2 drafter on, probe.py fresh + read30k (as the P100 A/B), 2 rounds.
- Results (tok/s; write = fresh story; read = 35k-token prompt; after = writing after that read):
  | | write | read 35k | after |
  | our driver (core+mem clocks) | 16.1 / 16.5 | 117.1 / 118.0 | 14.9 / 15.3 |
  | stock 580.196 | 18.2 / 15.0 | 145.8 / 109.3 | 15.6 / 13.9 |
  | 2x P100 testhost (0bf52fd, 512k) | 73.8 / 70.5 | 808.8 / 806.1 | 71.2 / 67.8 |
  1 die (ink2_1c, our driver): 5.7 write, 54.6 read (experts 12.9 GB in RAM).
- Our driver found: free-VRAM over-report near the top (cudaMemGetInfo 269 MB free, 59 MB cudaMalloc -> invalid argument);
  nvidia-cdi-refresh.service loops modprobe nvidia while nvidia_rs owns the dies (stopped for the tests).
- testhost left on the STOCK driver (to-stock.sh) after the runs.

## 2026-12-05: die-to-die P2P (Duncan: "start working on the iommu optimization")

- Topology: 4 dies behind PEX 8747 downstream ports 02:08/09/10/11, all under root port 00:02.0; IOMMU groups 25-28 type
  identity (iommu=pt). Port ACSCtl 0x1d (SrcValid, ReqRedir, CmpltRedir, UpstreamFwd) -> peer traffic redirected upstream.
- Driver: force_p2p bit 0x1000 (FORCE_P2P_GM10X_BIT, modparam force_p2p=0x1011) reports PCIe P2P on GM10x (default stays off,
  as stock). Unit test gm10x_p2p_off_unless_opted_in. Uncommitted.
- ACS on, host, force_p2p=0x1011: canAccessPeer 1 for all 12 pairs, enablePeerAccess ok, first 4 KiB cuMemcpyPeer dev0->dev1
  hangs (no fault, no AER/DMAR) = same as 29cs in the VM. Killing it left die 03 wedged (CtxCreate fails; GPFIFO_SCHEDULE
  a06c0101 -> NV_ERR_TIMEOUT); dies 04/05/06 pass cuprobe.
- ACS ReqRedir/CmpltRedir cleared at runtime (setpci ECAP_ACS+6.w 0x1d -> 0x11 on 02:08-02:11; originals in acs-orig.txt).
  The probe could not test it: die 03 already wedged (ctx rc=999).
- Recovery attempt: unbind all + modprobe stock -> stock 580.196 OOPS (NULL deref _nv027716rm via rm_init_adapter on the
  wedged die); modprobe and nvidia-smi stuck in D. Reboot needed (allowed for die fall-offs).
- Side finding: nvidia-gpu-exporter.service runs nvidia-smi every scrape -> nvidia-modprobe -> modprobe nvidia every ~4 s
  while nvidia_rs owns the dies (WARN proc_register driver/nvidia already registered). Stopped for the test.
- Lesson: never start a peer copy without a pre-flight that cannot wedge (pushed stores probe), and keep the
  dies teardown bounded; next test must use a write-only probe like Megla's cuda_peer.hpp.
- After power cycle (Duncan): scripts/peerpush.cu (write-only, bounded; target/ctr/peerpush). Stock: canAccess 0, exits clean.
  OURS force_p2p=0x1011, ACS default: the first 4 KiB SM store kernel 0->1 never completes (PP HANG dev0 push 4K) and die 03 is
  wedged again (CtxCreate fails; 04 passes). So plain SM stores to a peer-aperture VA stall in the GPU: not CE, not ACS routing.
- Cause: Maxwell PCIe P2P ("mailbox" P2P) needs per-pair hub setup. Open RM kern_bus_gm200.c kbusSetupMailboxes_GM200 only
  allocates the BAR windows; the registers (NV_P2P_*, write mailbox) are set by the internal controls
  NV2080_CTRL_CMD_INTERNAL_BUS_SETUP_P2P_MAILBOX_LOCAL/REMOTE, implemented in closed physical RM only. Stock never runs them on
  GM10x (GNS), so there is nothing to trace. CUDA peer access on the M10 is blocked without guessing registers (AGENTS.md).
- gpu-fan-control.sh reads nvidia-smi; under nvidia_rs TEMP is empty, the script dies, start limit -> failed with pwm2 left in
  manual at its last value. P2P runs used pwm2=255 by hand.
- Do not load stock on a wedged die (580.196 oopses); reboot instead.
- Test 17 (exchange cost, OURS gm107_mclk=1, no P2P, INK2_PF_CHUNK=1024): build/ink2_v4x adds INK2_XCH_SKIP=1 (xch_pf/xch_pf2
  return without exchanging; timing only). read30k 35,178 tok: normal ttft 301.1 s (117.4 t/s), skip 259.9 s (136.0 t/s).
  Exchange = 41 s = 14% of reading; P2P upper bound +16% on reading, realistic ~half (die links 6.6 GB/s each way, the host
  path's extra cost is the shared x16 uplink). Writing in skip mode is not comparable (garbage text, drafts 991/992).
  Links: dies idle at 2.5 GT/s, 8 GT/s under load; pinned HtoD/DtoH 6.6 GB/s per die, staged die->die 6.25 GB/s.
  Decision input: BAR1 P2P not worth days for <= ~8%.
- XSPLIT sweep (ink2_v4x, XS_MAX raised to 8): read30k 2 / 4 / 6 / 8 slices = 117.3 / 117.4 / 116.9 / 118.2 t/s: flat, the
  exchange is not overlap-limited. Default 4 stays. testhost back on stock after this.

## 2026-12-05: free-VRAM over-report fixed (49c5b8a ... amended)
- vramfill (scripts/vramfill.c): ours before: 7918 MiB total, full at 7649 MiB with 240 MiB reported free, rc 1 (INVALID_VALUE).
  Stock: 8120 MiB total, full with 192 KiB free, rc 2. After: 7679 MiB total, full with 512 KiB free, rc 2.
- Causes: FB_GET_INFO_V2 heap = RAM - V100 reserve (not the client heap); noncontig retry checked alignment before pages.
- Inkling 4 dies loads with the default 150 MiB margin (run-4x.sh MARGIN_MB), text identical to 1 die.
- Open: 441 MiB less usable than stock (fixed 512 MiB engine reserve at the top); FB_GET_INFO_V2 other indices are V100
  constants (HBM2, 4096-bit bus, 6 MiB L2, 8 FBPs) on GM107 too.

## 2026-12-05: engine VRAM reserve leak fixed, FB info from stock, reserve 512 -> 256 MiB
- Leak: the engine VRAM window (bump allocator) never freed. Per-site tracking (temp build): the UVM
  Maxwell page-table tree (`uvm_tree_alloc_page`: 16 KiB root + 256 KiB small PTs) was ~145 MiB of
  it after one 4-die Inkling run; everything else was one-time bring-up (golden 38 MiB, PMU, etc.).
  Before: cursor -8 MiB per 5 cuprobes, -32..48 MiB a die per Inkling run (window gone after ~10 runs).
- Fix 5fb8b7b: PageTree::destroy hands its VRAM pages back; held until no bound channel's instance
  block points at that root (PCCSR bind + inst+0x200 PDB words), then freed after one TLB invalidate.
  After: 20 cuprobes + 3 Inkling runs, cursor stays at first-run level (8095 MiB); text identical.
- FB_GET_INFO_V2 612fa60: GM10x table from stock capture (scripts/fbinfo_probe.py, all 4 dies identical;
  fbinfo-stock*.json). 59/65 indices equal stock; the rest are heap (reserve) and BAR1 avail (ours).
- Reserve 9963c52: 256 MiB. Heap 8125440 KiB (was 7863296, stock 8315584 -> gap 441 -> 185 MiB).
  vramfill 7905 MiB (was 7649), rc 2 at 512 KiB free; cuprobe 20/20; 5 Inkling runs OK; no kernel errors.
- Testhost returned to stock, exporter + cdi-refresh restarted, fan still 100%.

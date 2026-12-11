# The open Rust driver (nvidia_rs) on the Tesla M10

[QuixiAI/nvdriver](https://github.com/QuixiAI/nvdriver) is a Rust replacement for NVIDIA's
`nvidia.ko` that works with the stock CUDA userspace. As shipped it does not bind the M10
(GM107). Between 2026-12-02 and 12-05 we brought it up on all four GM107 dies of one M10, first
in a throwaway VM with VFIO passthrough, then on the host itself.

## Status

- **CUDA works on all four dies**: context creation, kernel launches, copies, several processes
  at once, all four dies from one process, and llama.cpp. It runs on the host, and in
  unprivileged Docker containers.
- **Clocks are ours to set.** Each die has a sysfs knob for the core clock (GPCPLL NDIV,
  N 20..47). The memory clock is brought up through the PMU. Under this driver there is no power
  cap (stock caps each die at 53 W), so a temperature governor runs alongside it (see `tools/`).
- **Still needs the stock driver once per boot.** The driver has no devinit, so each die is
  started by the stock driver, which is then unloaded, before nvidia_rs takes over.
  A cold start without it is not done yet.
- **Peer-to-peer between the dies works, with limits.** Each die reaches a peer's VRAM through
  the peer's BAR1 window (`force_p2p=0x1011`, ACS redirect off on the switch ports). It needs the
  M10's BARs below 40 bits, which on our X79 board meant BIOS *Above 4G Decoding = Disabled*.
  Only the first 256 MiB of each die's VRAM is reachable, and reads of peer VRAM can be stale, so
  only push (write to the peer, poll locally) is safe. Measured: 6.7 GB/s copies, 1.5 µs ping-pong.
- **The driver changes are in [`patches/`](patches/)**, a `git am` series on upstream
  commit `f817744` (see *Using the patches* below). The memory-clock path carries a PMU table
  captured from a stock M10; it holds only the generic M10 part numbers, no serials.

## Results (all four dies)

llama.cpp, Qwen3.6-35B-A3B Q4_K_XL, `-sm layer`:

| driver | prefill (pp512) | decode (tg128) |
|---|---|---|
| stock 580.196, bare metal | 85.3 t/s | 15.6 t/s |
| nvidia_rs, boot clocks (SM 365 MHz, VRAM 11 GB/s) | 25.4 t/s | 3.09 t/s |
| nvidia_rs, stock P0 clocks (N 37) + memory clock | 78.0 t/s | 14.5 t/s |

Inkling 2 Mini (a MoE served by its own engine, split over the four dies; details in
[../inkling/README.md](../inkling/README.md)), before the engine tuning:

| driver | prefill (35k-token prompt) | decode |
|---|---|---|
| stock | 128 t/s | 16.6 t/s |
| nvidia_rs, N 47 (~1310 MHz) | 131 t/s | 18.4 t/s |

Higher core clocks are bit-exact (checked with a reduction kernel and with greedy text against
a one-die reference).

## What it took

Roughly in the order they were hit:

1. A product-table entry for `10de:13bd`, pre-Volta copy-engine caps (upstream PR #191), and
   the stock driver's answers for a handful of GM107 RM queries.
2. FIFO: USERD for channel 0, the BAR1 USERD base, the Kepler/Maxwell TSG runlist entry format,
   channel class `0xa16f`, and the GM107 engine-to-runlist table.
3. Graphics: FECS/GPCCS context-switch firmware from the GM10x netlist (the netlist the stock
   driver actually runs on GM107, not the first GM10x one found), the golden context, global
   context buffers mapped into each CUDA address space, and a privileged-register access map.
4. Memory: Maxwell (v1) page tables for CUDA address spaces, no 2 MiB pages, the real VRAM size,
   free-VRAM reporting, and freeing page-table memory when an address space goes away.
5. Multi-die: a per-die UUID (without it every die looked like die 0 to UVM).
6. PCIe: the stock Gen3 link retrain (host copies 1.6 -> 5.7 GB/s per die).
7. Clocks: the stock P0 core clock step, a live NDIV slide for higher clocks, and the memory
   clock through the PMU.

## Monitoring and the governor

Three per-die sysfs files under `/sys/bus/pci/devices/<die>/`:

- `gm107_temp`: temperature in °C.
- `gm107_gpc_n`: core clock step N, writable. MHz ≈ N × 1032 / 37 (N 37 = 1032 MHz, stock P0;
  N 45 = 1255 MHz).
- `gm107_busy`: cumulative busy samples of the graphics engine and the copy engines, from a
  kernel thread that reads the engine status registers every 2 ms. Busy % =
  Δbusy / Δsamples. It reads 100 % under an FMA stress test and ~80 % copy under a `cudaMemcpy`
  loop, and costs nothing measurable.

`tools/` has two small standard-library Python programs that use them:

- `nvrs_smi.py`: a table like `nvidia-smi`, JSON, or a Prometheus textfile for node_exporter.
- `nvrs_thermald.py`: keeps each die at a target N while cool, steps down when hot.

Temperature notes:

- The stock driver reports the M10's limits as slowdown 91 °C, shutdown 96 °C. The governor
  defaults sit under them: step back up at or below 78 °C, step down at 85 °C, floor at 89 °C.
- Step down one N at a time and wait about 8 s before the next step. A die's temperature lags a
  clock change by several seconds; stepping every 2 s drove one die from N 45 to N 30 in 16 s,
  a sawtooth that cost up to 12 % prefill (all dies wait for the slowest one).
- Lowering N alone (voltage unchanged) barely cools a die. On our board one die runs
  10-30 °C hotter than the other three and reaches 80-82 °C in a long prefill at any N; that is
  airflow, not clocks.

## Using the patches

```sh
git clone https://github.com/QuixiAI/nvdriver.git && cd nvdriver
git checkout -b gm107 f817744
git am /path/to/nvidia-tesla-m10-llm/nvidia-rs/patches/*.patch
```

The series rebuilds our working branch exactly (same git tree). It includes three upstream
commits and two upstream PRs (#270, #286) that we merged locally, so their authors appear on
those patches. Upstream has moved a long way since `f817744`; the series has not been rebased.

Bring-up on the host (stock driver loaded first, then swapped for nvidia_rs, one die at a time):
`tools/host/load-host.sh DIE...`, undo with `tools/host/unload-host.sh DIE` (both added by the
patches). Before unbinding a die from the stock driver, stop `nvidia-persistenced`, or the
unbind hangs. Options worth knowing (module parameters, all opt-in):
`gm107_mclk=1` (memory clock via the PMU), `force_p2p=0x1011` (peer access, see above).

**Do not** start a die without the stock warm-up first (no devinit yet): our one cold-start
attempt took the whole host off the network until a power cycle.

## What else is in this folder

- `notes/`: the write-ups. `RESULTS-vm-bringup.md` is the VM bring-up log, `hwtests/results-*.md`
  are the per-test notes from the hardware debugging (FECS hang, PMU boot, netlist, golden
  context), `pmu-plan.md` the PMU boot plan.
- `traces/`: register write sequences captured from the stock driver with mmiotrace (golden
  context, PMU boot, privileged-register map) and ours for comparison.
- `scripts/`: the test harness (VFIO guest runners `hwtest-vfio*.sh`, host reloads
  `rsreload.sh`/`restore.sh`, Docker helpers `nvrs-docker.sh`/`nvrs-ns.sh`), probes
  (`cuprobe.c`, `custress.c`, `clkcheck.c`, `p2pv1.cu`, ...) and register readers. Paths in them
  point at our own work directories; adjust before use.
- `data/`, `logs/`: raw dmesg, register dumps and build logs from the early VM runs.
- `upstream/`: the two small PRs prepared for upstream (`gm107-fifo`, `gm107-ctxsw-netlist`) and
  a comment for upstream issue #245.

Not included: NVIDIA firmware or driver binaries, and our disassembly of the FECS/GPCCS
firmware. The patches extract what they need from NVIDIA's own driver package at build time.

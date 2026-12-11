# Inkling 2 Mini on the four M10 dies

Inkling 2 Mini runs on its own CUDA engine, Megla's Inkling 2 engine for Pascal/Maxwell cards.
We split it over the four GM107 dies of one M10 (each die holds a quarter of every layer; the
dies exchange activations twice a layer through host memory by default; push-mode peer-to-peer is an option, see below)
and then tuned the writing path for these small dies. All runs use the open Rust driver ([../nvidia-rs/](../nvidia-rs/README.md)) at core
clock N 45 (1255 MHz). Megla's engine itself is not included; our changes to it are in
[`patches/`](patches/), and this page records what they measured.

## Result

| | prefill (30k-token prompt) | decode, after the 30k prompt | decode, fresh short prompt |
|---|---|---|---|
| start (4-die port, DFlash2 drafter) | 128.6 t/s | 15.4 t/s | 17.8 t/s |
| tuned | **128.9 t/s** | **17.4 t/s** | **22.6-22.8 t/s** (+28 %) |

Time per verify step went from 99.9 to 62.7 ms. Prefill did not move: every change is on the
writing path. Every change keeps the greedy text identical to a one-die reference (200 tokens),
and each new kernel was checked bit for bit against the one it replaces.

## Steps (decode, fresh prompt, 2 runs each)

| change | decode t/s |
|---|---|
| start | 17.7 |
| DSpark drafter instead of DFlash2 | 18.4 |
| dense GEMV split sized for 5-SM dies (10 blocks, the P100 setting is 112) | 19.2 |
| draft-window expert `down` by expert, input in shared memory | 19.5 |
| controller kernels: T-first grid; router input through the read-only cache | ~+0.2 |
| CUDA graphs for single-token steps | 19.5 / 19.8 |
| CUDA graphs for draft windows (keyed by parts, window size, rows) | 20.0 / 20.4 |
| window GEMV with the input staged in shared memory, 4+ tokens | 20.4 / 20.7 |
| drafter FFN split over the four dies instead of a copy on each | 21.8 / 22.1 (70 -> 65 ms a step) |
| controllers: weights kept in registers across tokens; gain/forget with 8 lanes a column | 69 -> 65 ms a step |
| window GEMV with fewer registers for 2-3 tokens | 22.6 / 22.9 |
| router matrix two rows a block | bench: 38 -> 26 µs |

## What did not help

- A lower drafter confidence cutoff: more drafts, slower overall (0.5: 20.0-20.4, 0.3: 17.4-18.1).
- DFlash2 with the same FFN split: faster steps (100 -> 80 ms) and more tokens drafted (44 %),
  but 21.1-21.7 t/s, below DSpark.
- Doing a repeated expert once per draft window: 34 % of expert picks in a window repeat, but
  pairing them costs about as much as two single jobs. The NVFP4 expert kernels are limited by
  instruction issue on GM107 (~5 instructions a weight), not by memory bandwidth.
- A 256-entry nibble lookup table (shared-memory bank conflicts, 2x slower); 16-byte input loads
  (~1 %); staging the input for 2-token windows; 4-warp blocks for the window GEMV; an unrolled
  gain/forget kernel.

## Measured facts

- Draft windows are mostly 2-4 tokens.
- The DSpark drafter block takes 11.0 ms replicated, 5.4 ms split over the four dies.
- Per window step before the kernel work: expert gate_up 20.5 ms, expert down 12, qkv 8.4,
  mixers and controllers 7.7, exchanges between dies 7.7, attention out 4.4, head 2.7.
- With the clock governor running and its thresholds set from the stock limits (see
  `../nvidia-rs/`), the same build measures prefill 128.9 | decode after 30k 17.3 | fresh decode
  22.8 t/s.

## Using the patches

The patches apply to Megla's Inkling 2 engine at commit `0bf52fd` (directory
`engine-inkling2/`):

```sh
cd <megla-repo>                     # checked out at 0bf52fd
git apply --directory=engine-inkling2 /path/to/inkling/patches/0000-ink2-four-M10-dies.patch
git commit -am "four M10 dies"
git am --directory=engine-inkling2/src $(ls /path/to/inkling/patches/*.patch | grep -v /0000-)
```

`0000` is the four-die port (`INK2_NC=4`); `0001`-`0020` are the tuning steps in the table above,
plus push-mode peer exchanges between the dies (`INK2_XP2P=1`, needs the peer-to-peer setup in
`../nvidia-rs/`). Checked: applied to a clean `0bf52fd`, the result matches our tree file for file.

Best settings: `INK2_DRAFTER=dspark INK2_SPLIT_BLOCKS=10 INK2_GRAF=1 INK2_GRAF_WIN=1
INK2_T1TTS=4 INK2_DS_SPLIT=1 INK2_PF_CHUNK=1024` (the other new switches default on).
`INK2_PF_CHUNK=1024` is needed for the experts to fit in the dies' VRAM.

- `NOTES-m10-opt.md`: the full working notes.
- `scripts/`: `serve-m10.sh` (serve on the four dies), `seq.sh`/`ab.sh` (A/B then smoke test),
  `mps.py` (ms per verify step: use it, raw t/s is noisy from draft acceptance), `smoke.py`,
  `probe-long.py` (long-prompt read/decode probe). Paths point at our work directories.
- `results/`: raw results (`results.jsonl`, `smoke.jsonl`) and the A/B summaries.

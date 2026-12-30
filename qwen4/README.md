# Qwen4 35B-A3B on the four M10 dies

![Result card](card.png)

Qwen4-35B-A3B (UD-Q4_K_XL) split over the four GM107 dies of one M10 with llama.cpp's tensor split: every layer runs on all four dies at once, and the dies push their partial results straight into each other's VRAM. The patches are on llama.cpp `98c03e1`, and all runs use the open Rust driver ([../nvidia-rs/](../nvidia-rs/README.md)) at 1255 MHz.

## Latest: 47 t/s on code (30 Dec 2026, work in progress)

`patches-2/` adds eight patches on top of this series and the one in [../dory2/](../dory2/README.md). Same tests before and after, MTP with 2 drafts, one user, greedy, 32K context:

| | 29 Dec | now | now, single runs |
|---|---|---|---|
| decode, 12 coding tasks | 34.9 t/s | **47.1 t/s** | 47.35 46.85 47.31 46.93 |
| decode, prose | 21.9 t/s | **25.0 t/s** | 26.64 23.43 26.55 21.81 |
| decode, six questions after a 19K prompt | 23.2 t/s | **28.6 t/s** | 25.83 29.45 27.87 29.24 |
| prefill, 19K prompt | 189.6 t/s | 184.9 t/s | 178.5 187.9 191.7 181.8 |
| prefill, 28.5K prompt | 179.1 t/s | 182.1 t/s | 181.8 182.4 182.3 170.9 |

"Now" is the median of four full runs at 1310 MHz, "29 Dec" one or two runs at 1255 MHz (the clock accounts for about 1.5 % of decode). The machine sometimes runs 10-18 % slower for a minute or two, with any build. The cause is unknown, and those periods are included, so quiet runs are a little faster. All 12 coding answers passed the example tests in their prompts, the three codes hidden in the 28.5K prompt were found every time, and the greedy text was the same in all four runs.

| change | effect when added | switch |
|---|---|---|
| Expert weights reordered at load, each read once for up to 4 tokens | 3-token step 65.6 -> 57.7 ms | `M10_PACK_AUTO=1` |
| F32/BF16 matrices read once for up to 4 tokens | 57.7 -> 55.1 ms | on, `M10_FMV=0` turns it off |
| Q6_K: the offset taken off the weights once, not with a second dot product | 54.3 -> 53.4 ms, bit-identical | on with `M10_PACK_AUTO=1` |
| One compute plan and set of CUDA graphs kept per batch size, target and draft in one pass, drafts looked up when text repeats | code 33.0 -> 34.8 t/s | `M10_PLANS=8 M10_SPEC_ONEPASS=1 M10_SPEC_LOOKUP=2` |
| The K/V view grows in steps of 512 cells, so plans are rebuilt less often | code 45.1 -> 46.9, after 19K 26.5 -> 29.0 t/s | `M10_KV_PAD=512` |
| Scratch memory of a long prompt freed before the answer, so its CUDA graphs fit | 27.8 -> 29.6 t/s when the server starts with a 19K prompt | `M10_RELEASE_AFTER=1 M10_GRAPH_MIN_FREE=50` |
| One 64 MiB buffer kept for long prompts | no more out of memory at 28.5K | `M10_POOL_RESERVE=64` |

The first two rows were measured at 1255 MHz. Perplexity stayed at 3.3693 (16 x 512 tokens) up to the `M10_KV_PAD` patch. The last patch only changes when memory is freed and graphs are recorded, and was checked by its identical text.

To run it, use the command under [Running it](#running-it) with `M10_POOL_LEG=1 M10_GRAPH_KEEP_S=600` and the switches above, plus `--spec-type draft-mtp --spec-draft-n-max 2`. The first request takes about 9 s, because the weights are reordered then. `M10_GRAPH_MIN_FREE=50` crashed on long prompts without the last patch.

Patch order on llama.cpp `98c03e148c97f481373e906b16e7d29e02933613`:

```
git am ../qwen4/patches/*.patch
git am ../dory2/patches/*.patch
git am ../qwen4/patches-2/*.patch
```

The drafting ideas (one pass, a plan per size, lookup, the rate rule) come from the [404 Engine](https://github.com/junkgpulab/404-engine) by Junk GPU Lab (MIT), built on Megla123's Q4E.

Not tested: more than 32K context, temperature above 0, saving and restoring a context, and this version on NVIDIA's own driver.

## Result of 27 Dec 2026

One user, greedy, 32K context, K/V cache in q8_0. The long prompt is 18,899 tokens of llama.cpp source.

| | prefill, 19K prompt | decode, code | decode, prose | decode, after the 19K prompt |
|---|---|---|---|---|
| first run with die-to-die links, no drafts | 120.8 t/s | 21.4 t/s | 21.3 t/s | 18.3 t/s |
| now, no drafts | **192.5 t/s** | 21.4 t/s | **21.5 t/s** | 19.2 t/s |
| now, MTP with 2 drafts | 177.4 t/s | **27.2 t/s** | 20.2 t/s | **24.9 t/s** |

The "now" rows are means of two runs that agree within 2 %. The first row is one run. Prompts of 36-54 tokens read at 50-59 t/s without drafts and 30-50 t/s with them. Stock llama.cpp was not measured on this four-die setup.

## Steps (19K prompt, no drafts)

| change | prefill t/s | output |
|---|---|---|
| own four-GPU AllReduce, push only, through peer VRAM | 120.8 | same text as llama.cpp's butterfly |
| scatter in 1 KiB runs instead of 16 B (PCIe is slow with scattered small writes) | 149.4 | same text |
| whole experts on each die instead of a slice of every expert (`M10_SPLIT_EXPERTS=1`) | 172.2 | rounding changes |
| 16 query heads split 4 ways, the 2 K/V heads mirrored (`M10_SPLIT_HEADS=1`) | 179.8 | rounding changes |
| 16-bit exchange for tensors from 64 KiB (`GGML_CUDA_AR_BF16_THRESHOLD=65536`) | 187.2 | rounding changes |
| residual stream update without 64-bit divisions | 192.5 | same text |

Earlier patches in the series (short-row mat-vec kernel, one-pass MoE batches on Maxwell, sparse attention without tensor cores) were tuned on two dies with a smaller quant.

## Accuracy

Perplexity against the version just before, same text, lower is better:

| change | before | after | text |
|---|---|---|---|
| whole experts per die | 2.8623 | 2.8649 (± 0.035) | 14 x 4096 tokens |
| attention heads over four dies | 3.2477 | 3.2507 (± 0.041) | 7 x 8192 tokens |
| 16-bit exchange | 3.2507 | 3.2511 (± 0.041) | 7 x 8192 tokens |

Each difference is below the noise between text chunks. Greedy text differs after these three, because rounding sometimes tips a word choice.

## Running it

```
M10_AR=1 M10_P2P=1 M10_GRAPHS=1 GGML_CUDA_AR_BF16_THRESHOLD=65536 LLAMA_SHARE_COMPUTE_BUFFERS=0 \
M10_SPLIT_EXPERTS=1 M10_SPLIT_HEADS=1 \
llama-server -m Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf -ngl 99 -sm tensor -ts 1/1/1/1 -ub 1024 \
  -fa on -ctk q8_0 -ctv q8_0 -c 32768 -np 1 -lm mmap -lzm on -ot per_layer_token_embd=CPU -t 4
```

For drafts add `M10_POOL_LEG=1` and `--spec-type draft-mtp --spec-draft-n-max 2`. Without `M10_POOL_LEG=1` the second context fails with out of memory.

Build with CUDA 12.x (`-DCMAKE_CUDA_ARCHITECTURES=50`). Apply the series with `git am patches/*.patch` on llama.cpp `98c03e148c97f481373e906b16e7d29e02933613`.

Peer access needs `force_p2p=0x1011` on the driver, and on this machine the kernel argument `intel_iommu=on`. Without `M10_P2P=1` the dies exchange through host memory, which was slower (early build, 2048-token prompt: 123.8 against 150.6 t/s).

## What did not help

- MTP with 1 draft: 22.3-22.8 t/s on code, below 2 drafts.
- Giving a matrix row four warps, 16 rows a block, 16-bit `XMAD` dot products, stored block sums.

## Measured facts

- One pair of dies: 5.7 GB/s. All four sending at once: 9.85 GB/s in total, because the traffic shares the card's upstream link.
- Expert load is still uneven: in a profile of 1024-token batches the slowest die took 67 ms per MoE layer, the mean was 57 ms.
- An 8 MiB exchange takes 5.5 ms, about 8 % of prefill time before the 16-bit step. Before the experts and attention were spread evenly, waiting for the slowest die cost more than the transfer.
- An out-of-range read under the open driver left a die at 99 % with no log message. Only a reboot cleared it.

## Files

- `patches/`: the first 16 patches, a `git am` series. Some are diagnostics or are off by default.
- `patches-2/`: the eight newer patches, applied after the ones in `../dory2/patches/`.
- `scripts/`: the server benchmark (`srv.sh`, `bench-srv.py`), the runner, and the link probe (`p2p-probe.cu`). The newer numbers come from `p2p.sh`, `bench-p2p.py` and `bench-404.py`; their task file (HumanEval prompts, one JSON per line) and the small `smi.sh` helper are not included. Paths assume `~/opt`. `srv.sh` stops every running `llama-server` when it finishes.
- `results/`: raw output of the runs above (`tuning-runs.txt` for the newest), and `summary.json`, which `card.py` turns into the card.

Test system: one Tesla M10, Xeon W-2102 (4 cores), 31 GB of RAM. One machine only.

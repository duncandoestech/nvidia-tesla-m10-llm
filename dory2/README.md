# Dory 2.0 4B on one M10 die

![Result card](card.png)

NVIDIA-Nemotron-Labs-Dory2.0-4B on a single GM107 die (8 GB, a quarter of the card), with patched llama.cpp and the open Rust driver ([../nvidia-rs/](../nvidia-rs/README.md)) at 1255 MHz. Dory runs its middle 24 layers several times. The file ships set to 4 loops; **everything here uses 2 loops** unless noted (see [Loops](#loops)).

## Result

One user, greedy, 32K context, K/V cache in q8_0. The long prompt is 19,796 tokens of llama.cpp source.

| | file | prefill, 19K prompt | decode, code | decode, prose | decode, after the 19K prompt |
|---|---|---|---|---|---|
| stock (llama.cpp PR #32766, unpatched) | SB-Q4_K_XL | 52.8 t/s | 7.9 t/s | 7.9 t/s | 6.7 t/s |
| stock | mixB | 52.7 t/s | 8.0 t/s | 8.0 t/s | 6.8 t/s |
| this engine | SB-Q4_K_XL | 101.2 t/s | 18.0 t/s | 17.9 t/s | 15.0 t/s |
| this engine | mixB | **100.8 t/s** | **19.8 t/s** | **19.6 t/s** | **16.1 t/s** |

On the same file that is **2.5x** the stock decode speed and **1.9x** the prefill speed. Stock on SB-Q4_K_XL and this engine on mixB are means of two runs that agree within 1 %; the other rows are one run. Stock ran at `-ub 512`, its better setting (47.2 t/s prefill at 2048); this engine at `-ub 2048`. Prompts of 35-53 tokens read at 26-29 t/s on stock and 34-37 t/s here (one of the runs here: 17 t/s).

## What made the difference

| change | effect when added | switch |
|---|---|---|
| Loop conditioning computed once per model, not per token | decode 11.1 -> 11.9 | `M10_LOOP_CONST=0` |
| Wide matrices unpacked in compact panels of 4096 columns; cuBLAS is 3x slower on the 12288-wide ones | pp1024 66 -> 93 | `M10_GEMM_PANELS=0` |
| Skip the zeros: about 89 % of the values going into `ffn_down` are zero | decode 12.6 -> 15.2, later pp2048 105 -> 114 | `M10_SPARSE_FFN=0`, `M10_SPARSE_MM=0` |
| Long-prompt attention as 32-bit matrix products | 19K read 76.7 -> 92.9 | `M10_ATTN_GEMM=0` |
| Weights reordered in place at load, 32 rows side by side in 16-byte pieces. The die then reads 74 GB/s instead of 50-55 | decode 16.5 -> 19.1 | `M10_PACK=0` |
| Attention kernel for 3 query heads per K/V head | decode after 19K 14.6 -> 15.6 | `M10_ATTN_G3=0` |
| `ffn_down` kept in host memory, only its transposed copy on the die | -680 MiB of VRAM | `M10_FFN_HOST=0` |
| v, k and q of a layer as one matrix; multiply + add in one kernel | decode 19.1 -> 19.9 | `M10_MERGE_VKQ=0`, `M10_MULADD=0` |

These were measured one at a time while the work went on, partly on different files and batch sizes, so they do not add up to the table above. The engine also contains the 16 patches from [../qwen4/](../qwen4/README.md).

## Accuracy

KL divergence from the BF16 model at 2 loops, 10 x 512 tokens, lower is better:

| | KLD |
|---|---|
| SB-Q4_K_XL, all speed changes off / on (early version, sparse path only) | 0.01026 / 0.01026 |
| mixB, before the later patches / now | 0.01225 / 0.01228 |
| Q4_K_M, for comparison | 0.0244 |

So the engine changes cost nothing measurable, and mixB is slightly less exact than SB-Q4_K_XL in exchange for about 10 % more decode speed. Perplexity at 8192 tokens is 4.3709 with the long-prompt attention and 4.3710 without it.

## Loops

Two loops instead of the default four is a real trade. Same file (mixB), same text, 10 x 4096 tokens:

| loops | perplexity | prefill, 19K prompt | decode, code |
|---|---|---|---|
| 4 (default) | 4.6435 | 61.3 t/s | 12.4 t/s |
| 2 | 4.7625 (+2.6 %) | 100.8 t/s | 19.8 t/s |

Two loops scored worse on every one of the 10 chunks. No task benchmark was run at either setting. For the default, use `num_loops=int:4`.

## Context on one die

mixB, q8_0 K/V cache, 2 loops, each tested with the 19,796-token prompt, not with a full window:

| context | `-ub` | prefill | decode after it |
|---|---|---|---|
| 32K | 2048 | 100.8 t/s | 16.1 t/s |
| 224K | 1024 | 94.9 t/s | 15.6 t/s |
| 240K | 512 | 89.9 t/s | 14.7 t/s |
| 256K | 256 | 84.5 t/s | 15.6 t/s |

A batch that is too large starts fine and runs out of memory at the first long prompt (192K with `-ub 2048` did). Under the open driver such a crash can leave the die stuck at 99 % until a reboot.

## Running it

```
M10_GRAPHS=1 llama-server -m Dory2-mixB.gguf -ngl 99 -fa on -c 32768 -np 1 -t 2 \
  -b 2048 -ub 2048 -ctk q8_0 -ctv q8_0 --override-kv dory2.num_loops=int:2
```

mixB is made from the BF16 file with an importance matrix:

```
llama-quantize --imatrix Dory2-imatrix.gguf --override-kv dory2.num_loops=int:2 \
  --tensor-type loop_=q8_0 --tensor-type ssm_alpha=q8_0 --tensor-type ssm_beta=q8_0 --tensor-type state_update=q8_0 \
  --tensor-type ffn_down=q6_k --token-embedding-type q6_k --output-tensor-type q5_k \
  --tensor-type "\.(5|13|19|26|33|42)\.attn_=q6_k" --tensor-type ssm_out=q5_k \
  Dory2-BF16.gguf Dory2-mixB.gguf Q4_K_S
```

Files: BF16 from `nvidia/NVIDIA-Nemotron-Labs-Dory2.0-4B-GGUF`, SB-Q4_K_XL from `superbolt-labs`, the importance matrix and Q4_K_M from `niruai`, all on Hugging Face.

Build with CUDA 12.x (`-DCMAKE_CUDA_ARCHITECTURES=50`). On llama.cpp `98c03e148c97f481373e906b16e7d29e02933613`, apply both series in this order:

```
git am ../qwen4/patches/*.patch
git am ../dory2/patches/*.patch
```

## Qwen4 on four dies gets faster too

The same engine, with the settings from [../qwen4/](../qwen4/README.md):

| | prefill, 19K prompt | decode, code | decode, prose | decode, after the 19K prompt |
|---|---|---|---|---|
| no drafts, 16 patches | 192.5 t/s | 21.4 t/s | 21.5 t/s | 19.2 t/s |
| no drafts, this engine | **202.1 t/s** | 21.6 t/s | 21.6 t/s | 19.3 t/s |
| MTP 2, 16 patches | 177.4 t/s | 27.2 t/s | 20.2 t/s | 24.9 t/s |
| MTP 2, this engine | **188.4 t/s** | 27.3 t/s | 20.4 t/s | 24.2 t/s |

The last row is one run, two others gave 180.1 and 187.7 t/s prefill and 26.1-26.8 t/s on code. After the long prompt the two engines write different text, so those decode numbers are not a clean comparison. Perplexity 3.2478 against 3.2511 (± 0.041), 7 x 8192 tokens.

## What did not help

- Reordered weights on Qwen4 with four dies: 214.8 / 214.9 t/s prefill and 22.3 / 22.4 t/s decode, off / on. Off by default (`M10_PACK_AUTO=1`).
- `-ub 4096` (108.9 against 110.8 t/s at 2048), and `M10_FUSION=1` (decode 15.1 -> 14.3).
- 1310 MHz instead of 1255: +2.5 to 3 % prefill, about 1 % decode. Not used here.

## Files

- `patches/`: 13 patches on top of the Qwen4 series. The first is llama.cpp PR #32766 (Dory support, by its authors) merged onto that tree; the rest is this work.
- `scripts/`: the server benchmark (`d1.sh`, `bench-dory.py`) and the runner. Paths assume `~/opt`.
- `results/`: raw output, and `summary.json`, which `card.py` turns into the card.

Test system: one Tesla M10, Xeon W-2102 (4 cores), 31 GB of RAM. One machine only.

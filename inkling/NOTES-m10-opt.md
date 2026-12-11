# m10-opt: Inkling 2 Mini on 4 Tesla M10 dies (nvidia_rs, N45 / 1125 MHz)

Starting point: m10-4x engine (0bf52fd + ink2-4x.patch), DFlash2 drafter, 17.7 t/s fresh write, 128.6 t/s read30k.
Every change below keeps the greedy text identical to the 1-die reference (smoke.py, 200 tokens). Bench kernels were checked
bit for bit against the kernel they replace.

## Best settings (env, with build ink2_v4x)

    INK2_DRAFTER=dspark INK2_SPLIT_BLOCKS=10 INK2_GRAF=1 INK2_GRAF_WIN=1 INK2_T1TTS=4 INK2_DS_SPLIT=1
    (on by default in this build: INK2_MTS, INK2_CTL_TF, INK2_R32LDG, INK2_CTL_TW, INK2_CTL_GF8, INK2_T1TTR, INK2_R32R)

## Steps (fresh write t/s, 2 reps; ms/step = write time / verify steps, removes draft-acceptance noise)

| change | switch | result |
|---|---|---|
| DSpark drafter instead of DFlash2 | INK2_DRAFTER=dspark | 17.7 -> 18.4 |
| dense GEMV split for 4 small dies (P100 used 112 blocks) | INK2_SPLIT_BLOCKS=10 | -> 19.2 |
| window down by expert once, x in shared memory (k_fp4_mts) | INK2_MTS (on) | -> 19.5 |
| controllers T-first grid, router x by __ldg | INK2_CTL_TF, INK2_R32LDG (on) | ~+0.2 |
| CUDA graphs for T = 1 | INK2_GRAF=1 | 19.5/19.8 |
| CUDA graphs for draft windows (keyed by parts, T, all_rows) | INK2_GRAF_WIN=1 | 20.0/20.4 |
| window GEMV with x staged in shared memory, T >= 4 | INK2_T1TTS=4 | 20.4/20.7 |
| DSpark FFN split over the 4 dies (gate/up rows, down columns, xch at exchange 120..) | INK2_DS_SPLIT=1 | 21.8/22.1 (65 ms/step vs 70) |
| controllers: weights in registers across T (k_ctrl_downTW<4>), gain/forget 8 lanes a column (k_ctrl_gf8) | INK2_CTL_TW, INK2_CTL_GF8 (on) | ~65 vs 69 ms/step |
| window GEMV, fewer registers, T = 2-3 (k_gemv8_t1TTr) | INK2_T1TTR (on) | 63.2 vs 63.7 ms/step, 22.6/22.9 |
| router matrix 2 rows a block (k_gemv32_rowsR<2>) | INK2_R32R (on) | bench: T=3 38 -> 26 us |

Final check (build ink2_v4x, best settings): fresh 22.6 / 22.8 t/s (start 17.8), 62.7 ms a verify step (start 99.9), read30k 128.9 / 127.8 (start 128.6),
writing after the 30k read 17.4 / 15.2 (start 15.4), smoke same text as 1-die.

Reading (read30k) is unchanged (~126-129 t/s): these are writing-path changes.

## What did not help
- Lower DSpark cutoff with the cheaper drafter: INK2_DS_PMIN 0.5 = 20.0-20.4 t/s, 0.3 = 17.4-18.1 (0.7 stays).
- DFlash 2 with its FFN split the same way (INK2_D2_SPLIT=1, kept as a switch): 100 -> 80 ms a step and 44 % of tokens drafted,
  but 21.1-21.7 t/s fresh write against DSpark at 22.6-22.8 (DSpark stays).
- k_fp4_mts for gate_up (slower than rows7 per pick).
- Pairs of picks of one expert for gate_up (k_fp4_rows7p, bench only): same bits, but a paired job costs ~2 single jobs.
  The expert kernels are instruction bound on the M10 (~5 instructions a weight, near the die's issue rate), not memory bound.
- 256-entry float2 nibble table (bank conflicts, 2x slower); float4 x in rows7 (~1 %).
- Staged x GEMV for T = 2 (slower), 4-warp blocks for the window GEMV (same).
- Unrolled gain/forget (slower).

## Measured facts
- Draft windows: 66 % of expert picks are distinct (34 % repeats within a window); window sizes mostly 2-4.
- DSpark: block 11.0 ms replicated -> 5.4 ms split; ~1.7 Markov steps a call at ~1.4 ms.
- Profile per window step before tonight's kernels: gate_up 20.5, down 12, qkv 8.4, mix+ctl 7.7, xchg 7.7, wo 4.4, head 2.7 ms.

## Tools
- INK2_PROF=1: per-step GPU time by phase (graphs off for the steps it times), drafter split, expert overlap.
- m10-4x/ab.sh TAG "LABEL|ENV"..., m10-4x/seq.sh (A/B then smoke, sequential), m10-4x/mps.py (ms per verify step).
- Benches (src): m10bench.cu, gemvbench.cu, ctlbench.cu, g7pbench.cu, g32bench.cu; binaries in m10-opt/bin.

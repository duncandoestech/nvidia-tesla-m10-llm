# Can a local model play Tetris on screen?

![The best game: 8,164 points, 27 lines, one screenshot per second played fast](best-game.gif)

An experiment from 2026-12-28. Qwen4 had written a Tetris game. The question was whether [Hermes](https://github.com/NousResearch/hermes-agent), an AI agent driven by a local Qwen4-35B-A3B, could play it live, by looking at the screen and pressing keys.

**Short answer:** not by itself. Alone it never cleared more than 2 lines in a live game. When code listed every possible landing and Hermes only had to choose, its best game reached 8,164 points, 27 lines and level 3. The games varied a lot, and we stopped there.

## What ran where

- **The desktop:** a Linux desktop in a container on the Tesla M10 machine, with Firefox and Hermes in it. This is the M10 link: the card was built for virtual desktops, and this is an agent using one. The game itself hardly needs the GPU.
- **The player:** Qwen4-35B-A3B on **two Tesla P100s in another machine**, about 140 t/s decode for one user. It did not run on the M10.
- **The picture test:** three small vision models ran on one M10 die (below).

## Live results

Hermes chose every move and sent every key press. From the second row on, the game was never paused.

| Setup | Time per turn | Scores | Lines |
|---|---|---|---|
| Reads the board as text, game paused while it thinks | 35 s and more | 546 (stopped by us) | 1 |
| Live, no plan | 2 s | 148 | 0 |
| Live, three-line plan for one piece | 7 s | 352, 330, 678 | 0, 0, 2 |
| Live, plans the four visible pieces | 3 s | 370, 428, 348, 186, 158 | 0 in all five |
| **Live, with the landing list** | 3-4 s | 1,802, 1,334, 5,214, about 1,136, 1,242, 4,134 | 7, 5, 21, 3, 4, 14 |
| **Landing list and "height and holes are equally bad"** | 3-4 s | 434, **8,164**, 546, 3,652, 1,660 | 0, **27**, 0, 15, 6 |

Before these, two games were played from screenshots, pausing for each move: 522 and 486 points, no lines. The last two rows average about 2,480 and 2,890 points. With games this uneven, that difference may be luck.

In the landing-list run, 1,136 and 1,242 are one session: the space bar also starts a new game on the GAME OVER screen, and Hermes hit it by accident. `run-9.txt` only shows the second score. The tool has a guard against this since the last run. Two false starts, caused by our own tooling, are left out.

## What we learned

**It knows the rules but cannot see how a piece lands.** It explained the rules, holes and HOLD correctly. Asked whether a piece dropped on given column heights would cover empty cells, with quick yes/no answers, it got 14 of 24 right, and 15 of 24 in a repeat ([results/quiz.txt](results/quiz.txt)). Guessing gives 12.

**Pictures did not work.** We showed 32 board pictures to MiniCPM-V 4.7 1B, LFM2.5-VL 3B and Qwen3.5 4B (on one M10 die) and to Qwen4-35B. None of them read a single board fully right. A plain pixel reader in Python did: every cell, number and next piece on 114 random test boards, in about 50 ms.

**Planning ahead did not help.** Each step rested on a guess about the landing, so the errors added up. In simulation the full plan was worse than no plan ahead, and the best of three variants still cleared no line live.

**Facts helped most.** The landing list gives, for each possible place, how many cells it covers, how many rows it completes, its height and its keys. It is not ranked. Rows cleared per 10 pieces in simulation went from 0.4 to 2.5.

**Our own strategy advice was wrong first.** "Never cover a cell" made it build towers. A check without any model ([sim/rule.py](sim/rule.py)) showed that height and covered cells should count about the same.

**What still ended games:** wrong keys for the right choice (it wrote "column 10" and sent the keys for column 9, three times in one game), and misreading its own list (calling height 15 "low").

**Is it still the model playing?** Less and less. In the last run, code read the screen, worked out every landing and its keys, and the advice held a simple sum for comparing places. Simple code using such a sum alone survives 150 pieces every time in simulation, so this says more about the model's limits than about good Tetris.

## Simulated results

Same model, no falling pieces, no real key presses.

| Prompt | Pieces | Rows | Holes left |
|---|---|---|---|
| One piece at a time | 84 | 3 | 114 |
| Four pieces, tracking heights (stopped early) | 39 | 0 | 81 |
| Four pieces, looking ahead | 84 | 7 | 111 |
| Four pieces, spread over the board | 84 | 1 | 83 |
| Landing list | 180 | 45 | 41 |
| Landing list, balanced advice (4 games of 45) | 180 | 37 | 44 |

The last two rows used different piece sequences and game lengths, so do not compare them directly. These are small tests: 3 to 6 games each.

## Files

- `game.html`: the game, unchanged, as Qwen4 wrote it. Open it in a browser.
- `best-game.gif`: the 8,164-point game, about 14 times real speed
- `reader/`: `reader.py` (screen reader), `spots.py` (landing list), `server.py` (gives both to the agent as one MCP tool, `look`), `clock.py` (relay that limits thinking time), and their tests
- `prompts/`: every prompt, in the order we tried them
- `run/play-games.sh`: plays several games in a row and hands Hermes its own lessons from the earlier ones
- `sim/`: the simulations. Run them inside `sim/`; `MODEL_URL` and `MODEL` set the server and model name.
- `results/`: scores, the lessons Hermes wrote, and simulation output

The reader only fits one window: 545x540 with the page at 70 % zoom. The scripts show how it was done and are not a ready-made package; paths and the container name need adjusting.

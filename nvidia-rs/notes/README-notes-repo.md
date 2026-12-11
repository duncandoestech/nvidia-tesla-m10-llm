# nvdriver on the Tesla M10 (GM107): exploration log

Local-only notes repo. Goal: find out how far QuixiAI/nvdriver (`nvidia_rs.ko`,
the Rust replacement for NVIDIA's kernel driver) gets on testhost's Tesla M10
(4x GM107GL dies, `10de:13bd`). As of 2026-12-02 nobody has reported running it
on an M10 or any GM107.

- `RESULTS.md`: what happened, newest first (start here).
- `notes/`: code reading, plan, background.
- `data/`: captures (stock-driver baseline, guest serial logs, reports).
- `scripts/`: everything that was run on testhost, in order.

Work dir on testhost: `/data/nvdriver-m10` (upstream clone, NVIDIA 580.178.04
package, logs). Upstream clone on workstation: `~/src/nvdriver`.

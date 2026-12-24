# The TestChambers Benchmark

<p class="bp-lead">A 3D spatial reasoning benchmark built on Portal 2.</p>

When an AI agent fails a 3D game puzzle, it is hard to tell whether it misread the screen, fumbled real-time controls, or failed to solve the puzzle itself.

**TestChambers** isolates the puzzle. Agents play community Portal 2 chambers through the [TestChamber](https://testchambers.github.io/TestChamber/) harness, which hands them perception and dexterity for free: exact 3D geometry, structured puzzle state, high-level movement and portal commands, and a paused world while they think.

<div class="bp-actions">
  <a class="bp-button" href="https://testchambers.github.io/leaderboard/">View Leaderboard</a>
  <a class="bp-button bp-button--secondary" href="suite/">Inspect Suite v1</a>
</div>

## What the harness gives the agent

Because pixel vision and keyboard reflexes are taken off the table, failures point directly to spatial planning and multi-step reasoning. When an agent solves a chamber, individual capabilities can be dialed back via ablations to see what it relied on.

| Capability | Default setup ([TestChamber](https://testchambers.github.io/TestChamber/)) | Ablation |
| --- | --- | --- |
| **Geometry** | Exact 3D positions, `4×4` portal matrices (`M`), structured beams/funnels/bridges, NumPy | Strip `Portal.M` and geometry helpers |
| **Visibility** | `egocentric` camera exploration with 0-tick transparent raycasts through glass and grates | Compare against `global` room view or disable transparent raycasts |
| **Time & search** | Engine pauses between turns and on portal exit; optional `.p2sav` rollbacks | Ironman mode (`max_rollbacks=0`) |
| **Game rules** | Frozen `SKILL.md` Portal 2 physics reference | Fixed across all models; no map-specific hints |

## Evaluation tracks

- **Core suite (`suite_v1`):** 13 verified single-player chambers (1 warmup gate, 11 scored puzzles, 1 optional bonus).
- **Scaled sweeps:** Larger sets of community Workshop chambers filtered offline with `bsp_recon/sieve.py` for broader model-vs-model comparisons.

## Human baseline

To ground how hard the core suite is in practice, we also record human playthroughs on the same 13 chambers with [Observation Room](https://testchambers.github.io/ObservationRoom/). Human solve rates and solve times appear on the Leaderboard alongside AI runs as a reference baseline.

## Read next

- **[Suite v1](suite.md):** The 13 chambers, difficulty tiers, block splits, and blinding rules.
- **[Metrics & Ablations](metrics.md):** How solve rates, confidence intervals, ablations, and human reference stats are computed.

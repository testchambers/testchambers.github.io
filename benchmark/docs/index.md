# The TestChambers Benchmark

<p class="bp-lead">A 3D spatial reasoning benchmark framework built on Portal 2.</p>

When an AI agent fails a 3D game puzzle, it is hard to tell whether it misread the screen, fumbled real-time controls, or failed to solve the puzzle itself.

**TestChambers** isolates the puzzle. Agents play community Portal 2 chambers through the [TestChamber](https://testchambers.github.io/TestChamber/) harness, which hands them perception and dexterity for free: exact 3D geometry, structured puzzle state, high-level movement and portal commands, and a paused world while they think.

<div class="bp-actions">
  <a class="bp-button" href="https://testchambers.github.io/leaderboard/">View Leaderboard</a>
  <a class="bp-button bp-button--secondary" href="suite/">Inspect Suite v1</a>
</div>

## Bring your own maps and metrics

The TestChambers benchmark is **not locked to a single map list or scoring recipe**. Technically, you can bring **any set of Portal 2 Workshop or custom maps** as a benchmark suite and pair it with **your own evaluation metrics** on top of the [TestChamber](https://testchambers.github.io/TestChamber/) harness.

What you see on this site and the [Leaderboard](https://testchambers.github.io/leaderboard/) is **Suite v1** (`suite_v1`), a reference suite curated by [@ashutoshbsathe](https://github.com/ashutoshbsathe) according to human perception of difficulty to serve as a **common ground for both human studies and AI agent testing**.

## Scope of v1

Suite v1 is explicitly scoped around two questions:

1. **Harness expressiveness:** Is the [TestChamber](https://testchambers.github.io/TestChamber/) harness expressive enough for AI agents to solve real, difficult 3D Portal 2 puzzles?
2. **Human-calibrated comparison:** How do AI agents compare against humans on a curated set of puzzles calibrated to human perception of difficulty?

## What the harness gives the agent

Because pixel vision and keyboard reflexes are taken off the table, failures point directly to spatial planning and multi-step reasoning. When an agent solves a chamber, individual capabilities can be dialed back via ablations to see what it relied on.

| Capability | Default setup ([TestChamber](https://testchambers.github.io/TestChamber/)) | Ablation |
| --- | --- | --- |
| **Geometry** | Exact 3D positions, $4 \times 4$ portal matrices ($M$), structured beams/funnels/bridges, NumPy | Strip `Portal.M` and geometry helpers |
| **Visibility** | `egocentric` camera exploration with $0$-tick transparent raycasts through glass and grates | Compare against `global` room view or disable transparent raycasts |
| **Time & search** | Engine pauses between turns and on portal exit; optional `.p2sav` rollbacks | Ironman mode (`max_rollbacks=0`) |
| **Game rules** | Frozen `SKILL.md` Portal 2 physics reference | Fixed across all models; no map-specific hints |

## Evaluation tracks

- **Curated reference suite (`suite_v1`):** $13$ verified single-player chambers ($1$ warmup gate, $11$ scored puzzles, $1$ unscored bonus) curated for human-vs-agent parity.
- **Custom suites & scaled sweeps:** Bring your own Portal 2 maps and custom metrics, or filter larger sets of community Workshop chambers offline with `bsp_recon/sieve.py` for broader model-vs-model comparisons.

## Human baseline

!!! note "Human studies are still ongoing"
    Human baseline data collection on `suite_v1` is **actively underway** via [Observation Room](https://testchambers.github.io/ObservationRoom/). The [Leaderboard](https://testchambers.github.io/leaderboard/) currently publishes our $k = 1$ AI results; human reference cohorts will be added as studies complete. Have Portal 2 on Steam? [Join the human study](https://testchambers.github.io/ObservationRoom/).

To ground how hard the curated v1 suite is in practice, we record human playthroughs on the exact same $13$ chambers with [Observation Room](https://testchambers.github.io/ObservationRoom/).

## Read next

- **[Suite v1](suite.md):** The $13$ curated chambers, human-calibrated difficulty tiers, block splits, and blinding rules.
- **[Metrics & Ablations](metrics.md):** Protocol details for the v1 pilot, formal multi-trial statistics, human survival metrics, and ablations.

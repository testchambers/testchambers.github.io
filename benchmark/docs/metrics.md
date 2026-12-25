# Metrics & Ablations*

<p class="bp-lead">How Suite v1 AI runs, multi-trial sweeps, and ongoing human baselines are scored.</p>

*\* TestChambers is metric-agnostic: if you bring your own map suite, you can define whatever scoring rules fit your task. The v1 reference metrics below are still evolving. If you have ideas or suggestions, please reach out to [@ashutoshbsathe](https://github.com/ashutoshbsathe).*

## Current Suite v1 AI protocol ($k = 1$)

The results currently published on the [Leaderboard](https://testchambers.github.io/leaderboard/) use a single-trial ($k = 1$) protocol across all $13$ chambers of Suite v1:

- **Fixed protocol:** Egocentric observation (`--obs-mode egocentric`), `medium` thinking/effort, $\text{max\_turns} = 1024$, **$600\,\text{s}$ ($10\,\text{min}$) active inference cap** (`active_llm_s`), $1200\,\text{s}$ hard wall cap, up to $5$ save-state rollbacks, `--allow-give-up` disabled, and a frozen `SKILL.md` across all runs.
- **System attribution:** Every row is labeled honestly as **System (Model + Harness)** since agent SDKs and tool loops differ across providers.
- **Gate & bonus exclusion:** Warmup c00 (*Dual-Role Laser*) and unscored bonus c12 (*Reliquiae #11*) are reported in dedicated columns and excluded from headline scored solve rates ($11$ maps), solved medians, and scored token totals.
- **Active inference cap vs. wall clock:** Capping on active inference time (`active_llm_s`) avoids penalizing providers for pre-stream API queue delays. Medians for turns and active inference time are computed over **solved scored chambers only**.
- **Per-turn API timeout classification:** Episodes that hit the harness's $450\,\text{s}$ per-turn API safety interrupt while already deep into their $600\,\text{s}$ active inference budget (cumulative active time exceeding $600\,\text{s}$) are conservatively scored as `TIME_LIMIT` ($0/1$ solved) rather than dropped.

## Multi-trial AI metrics ($k \ge 2$)

For multi-trial sweeps:

- **Warmup (c00):** Shown in its own column and never averaged into the $11$ scored chambers.
- **$\text{pass@}1$ and $\text{pass@}2$:** Computed per chamber using the unbiased HumanEval estimator over independent trials, then averaged across the $11$ scored maps.
- **Map-cluster bootstrap $95\%$ CIs:** Resamples **chambers** (not individual episodes) with replacement ($B = 2{,}000$), accounting for correlated retries on the same map.
- **Solved-only median turns:** Failed runs hit the turn or time cap, so turn medians are computed over solved episodes only.
- **Crashes (`infra_errors`):** Engine crashes, gRPC drops, and unrecovered API failures are counted explicitly instead of being dropped from the denominator.

## Human metrics (studies ongoing)

!!! note "Human studies are still ongoing"
    Volunteer playthroughs on Suite v1 are still being collected via [Observation Room](https://testchambers.github.io/ObservationRoom/). The statistical definitions below govern the human baseline tables once cohorts are ready for publication.

- **Replay-verified active play time:** Outcomes and solve times come from parsed Source `.dem` ticks (the replay file overrides self-report).
- **Solve rates at $20\,\text{m}$ and $30\,\text{m}$:** $\text{solve@}20\text{m}$ ($\le 1200\,\text{s}$) and $\text{solve@}30\text{m}$ ($\le 1800\,\text{s}$), with participant-clustered bootstrap $95\%$ CIs.
- **Right-censored survival times:** We report both the **Kaplan-Meier median** and **Restricted Mean Survival Time** ($\text{RMST}(30\,\text{m})$). Give-ups are right-censored at the full $30$-minute mark ($1800\,\text{s}$) rather than at quit time so quitting early cannot make average solve times look faster. $\text{RMST}(30\,\text{m})$ stays well-defined even on hard maps solved by fewer than half of players.
- **Cohorts & prior familiarity:** Main tables report `casual` and `veteran` Portal 2 players (`novice` players and anyone who misses c00 sit behind the appendix toggle). Any map a player marks as previously seen (`seen_before == "yes"`) is excluded from blind totals and counted separately.

## Ablations

Full model sweeps pair the default `egocentric` run with four ablations:

1. **Visibility:** `egocentric` (camera exploration) vs. `global` (full chamber visible from turn $0$).
2. **Rollbacks:** `max_rollbacks=0` (Ironman, single attempt) vs. `max_rollbacks=5`.
3. **Geometry helpers:** Full `bendy` API vs. removing `Portal.M` and transparent raycasts.
4. **Reasoning budget:** `thinking=low` vs. `thinking=high`.

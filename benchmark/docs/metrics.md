# Metrics & Ablations*

<p class="bp-lead">How solve rates, confidence intervals, and solve times are computed.</p>

*\* These metrics and ablations are still being discussed. If you have ideas or suggestions, please reach out at [github.com/ashutoshbsathe](https://github.com/ashutoshbsathe).*

Every table on the [Leaderboard](https://testchambers.github.io/leaderboard/) is generated offline by `scripts/build_leaderboard.py`.

## AI model metrics

- **Warmup (`c00`):** Shown in its own column and never averaged into the 11 scored chambers.
- **`pass@1` and `pass@2`:** Computed per chamber using the unbiased HumanEval estimator over independent trials, then averaged across the 11 scored maps.
- **Map-cluster bootstrap 95% CIs:** Resamples **chambers** (not individual episodes) with replacement (`B = 2,000`), accounting for correlated retries on the same map.
- **Solved-only median turns:** Failed runs hit the turn cap, so turn medians are computed over `SOLVED` episodes only.
- **Crashes (`infra_errors`):** Engine crashes, gRPC drops, and API timeouts are counted explicitly instead of being dropped from the denominator.

## Human metrics

- **Replay-verified active play time:** Outcomes and solve times come from parsed Source `.dem` ticks (the replay file overrides self-report).
- **Solve rates at 20m and 30m:** `solve@20m` (`<= 1200s`) and `solve@30m` (`<= 1800s`), with participant-clustered bootstrap 95% CIs.
- **Right-censored survival times:** We report both the **Kaplan-Meier median** and **Restricted Mean Survival Time (`RMST(30m)`)**. Give-ups are right-censored at the full 30-minute mark (`1800s`) rather than at quit time so quitting early cannot make average solve times look faster. `RMST(30m)` stays well-defined even on hard maps solved by fewer than half of players.
- **Cohorts & prior familiarity:** Main tables report `casual` and `veteran` Portal 2 players (`novice` players and anyone who misses `c00` sit behind the appendix toggle). Any map a player marks as previously seen (`seen_before == "yes"`) is excluded from blind totals and counted separately.

## Ablations

Full model sweeps pair the default `egocentric` run with four ablations:

1. **Visibility:** `egocentric` (camera exploration) vs. `global` (full chamber visible from turn 0).
2. **Rollbacks:** `max_rollbacks=0` (Ironman, single attempt) vs. `max_rollbacks=5`.
3. **Geometry helpers:** Full `bendy` API vs. removing `Portal.M` and transparent raycasts.
4. **Reasoning budget:** `thinking=low` vs. `thinking=high`.

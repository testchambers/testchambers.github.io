# Contributing to TestChambers

<p class="bp-lead">How the project is split across repos and how to contribute.</p>

TestChambers is split into three code repos plus this website so C++ engine code, the Portal 2 mod, and the Python harness can change independently.

## Repositories

| Repository | Scope | Stack | Guide |
| --- | --- | --- | --- |
| [`SourceAutoRecord`](https://github.com/testchambers/SourceAutoRecord) | 32-bit C++ Portal 2 plugins (`observation_room.{dll,so}` for human playtesting and `sar.so` for AI runs) | C++17 (GCC `-m32` & Win x86 MSBuild) | [C++ Guide](sourceautorecord.md) |
| [`ObservationRoom`](https://github.com/testchambers/ObservationRoom) | Steam sourcemod for human volunteers, upload Worker, and offline `.dem` parser & PII scrubber | Source VDF, JS Worker, stdlib Python 3 | [Mod Guide](observationroom.md) |
| [`TestChamber`](https://github.com/testchambers/TestChamber) | Python `p2harness` client, `bendycode` DSL, parallel eval runner, trajectory viewer, and map tools | Pure Python (`uv`, NumPy, gRPC) | [Python Guide](testchamber.md) |
| [`testchambers.github.io`](https://github.com/testchambers/testchambers.github.io) | Landing page, static leaderboard, offline leaderboard builder, and these docs | HTML/CSS/JS, Python, Zensical | *(this site)* |

## Ground rules

- **Keep PRs small and focused.**
- **Respect repo boundaries:** C++ plugins stay in `SourceAutoRecord`, mod packaging and replay analysis stay in `ObservationRoom`, and Python harness/eval code stays in `TestChamber`.
- **Never commit third-party Workshop maps or raw human replays:** Only our original warmup map (`c00.bsp`) belongs in git. Third-party maps are referenced by Workshop ID and SHA-256 hash, and raw `.dem` files contain Steam names and local file paths.
- **Questions or ideas:** Open an issue in the relevant repo or reach out at [github.com/ashutoshbsathe](https://github.com/ashutoshbsathe).

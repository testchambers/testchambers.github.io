# TestChamber (Python Harness & DSL)

<p class="bp-lead">The core p2harness client, bendycode DSL, and map tooling.</p>

[`testchambers/TestChamber`](https://github.com/testchambers/TestChamber) is pure Python, with no C++ build toolchain needed.

## Project layout

- **`p2harness/` & `game_launcher.py`:** Core gRPC client (`P2Harness`), protobuf bindings, shared-memory framebuffer reader, and isolated Portal 2 + `gamescope` launcher (`GameInstance`).
- **`testchamber/`:** The `bendycode` DSL built on `p2harness`, including the `Bendy` actor handle (`bendy.py`), NumPy world model (`world.py`), sandboxed runner (`runner.py`), episode driver (`driver.py`), parallel batch runner (`batch.py`), scorecard (`scorecard.py`), boot verifier (`probe.py`), and HTML trajectory viewer (`vis.py`).
- **`bsp_recon/`:** Steam Workshop downloader (`workshop.py`), offline BSP filter (`sieve.py`), and local playtest tool (`playtest.py`).
- **`benchmarks/`:** Locked `suite_v1.json` and playtest review logs.
- **`.agents/skills/bendy/SKILL.md`:** Frozen model-facing prompt and API reference.

## Running checks locally

```bash
uv sync
uv run pytest -v
uv run ruff check bsp_recon p2harness testchamber tests game_launcher.py
uv run ruff format --check bsp_recon p2harness testchamber tests game_launcher.py

# Local preview of the TestChamber docs
uvx zensical serve
```

## Evaluation rules

- **Keep `SKILL.md` symmetric:** Do not add map-specific hints mid-evaluation. Any mechanics edit must be frozen before sweeps and mirrored in Observation Room's Mechanics Refresher.
- **Audit `0/k` failures:** Check trajectories in `vis.py` so actuator or panel-detection bugs are not miscounted as model failures.
- **Report full numbers:** Keep `c00` out of scored `pass@k`, bootstrap over maps rather than episodes, report solved-only turn medians, and always report `infra_errors`.

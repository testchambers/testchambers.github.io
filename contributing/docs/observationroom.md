# ObservationRoom (Mod, Uploader & Replay Analysis)

<p class="bp-lead">Mod packaging, upload Worker, and offline .dem analysis.</p>

[`testchambers/ObservationRoom`](https://github.com/testchambers/ObservationRoom) contains the Portal 2 mod files, the upload Worker, and the offline replay analysis scripts.

## Project layout

- **Mod files & packager (`gameinfo.txt`, `addons/`, `cfg/`, `resource/`, `scripts/package_mod.py`):** Downloads pinned `observation_room.{so,dll}` binaries from `SourceAutoRecord` GitHub Releases (verifying SHA-256 against `plugin_release.json`) and packs `ObservationRoom-*.zip`.
- **Upload endpoint (`worker/`):** Cloudflare Worker that checks headers, verifies `HL2DEMO\0` / JSON payloads and SHA-256 digests, and writes submissions to Cloudflare R2.
- **Offline replay analysis (`analysis/`):** Stdlib-only Python modules:
  - `dem_parser.py`: crash-safe Source Protocol 4 `.dem` parser.
  - `scrubber.py`: 5-vector binary PII scrubber with raw-byte verification (`assert_no_pii`).
  - `reconcile.py`: merges `.dem` solve proofs with check-in JSON to compute `solved_at_20m`, `solved_at_30m`, KM/RMST censoring, and pause flags.
  - `r2_sync.py`: pulls submissions from R2 into gitignored `r2_submissions/`.

## Running checks locally

```bash
# Offline .dem parser, PII scrubber, and reconciliation tests
pytest -v analysis/tests/test_observation_room.py

# Local preview of the ObservationRoom docs
uvx zensical serve
```

## Before cutting a release

- Public zips (`--mode public`) must bundle only `maps/c00.bsp` and reject `cohort_token` or Valve soundcache files.
- Private study zips (`--mode private-beta`) must never include Workshop IDs or titles in `manifest.json`.
- Walk through `ObservationRoom/RELEASE_CHECKLIST.md` (verbatim zip test on Windows + split-drive Linux, 13-map soak, and Microsoft Defender WDSI submission).

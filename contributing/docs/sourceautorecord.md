# SourceAutoRecord (C++ Engine Plugins)

<p class="bp-lead">Building the 32-bit C++ Portal 2 plugins from source.</p>

[`testchambers/SourceAutoRecord`](https://github.com/testchambers/SourceAutoRecord) is a fork of [`p2sr/SourceAutoRecord`](https://github.com/p2sr/SourceAutoRecord). It compiles two separate Portal 2 plugins from one tree using compile-time flags:

| Build target | Compile flag | Output | Notes |
| --- | --- | --- | --- |
| `make observation-room` | `-DOR_BUILD_OBSERVATION_ROOM` | `observation_room.so` (Linux) / `observation_room.dll` (Win x86) | Human study plugin (no gRPC or protobuf dependencies). |
| `make harness` | `-DOR_BUILD_HARNESS` | `sar.so` (Linux 32-bit) | AI gRPC harness (needs 32-bit gRPC under `/opt/p2-grpc32`). |

## Building on Linux

### Human study plugin (`observation_room.so`)

Only 32-bit GCC multilib is needed:

```bash
sudo apt-get install -y g++-multilib
make observation-room -j$(nproc)
ldd observation_room.so   # confirm no grpc / protobuf / absl linkage
```

### AI gRPC harness (`sar.so`)

Building the AI harness requires a 32-bit (`-m32`) static gRPC + protobuf build at `/opt/p2-grpc32` (not vendored in the repo):

```bash
# Regenerate C++ and Python stubs whenever harness.proto changes
make proto

# Build 32-bit Linux sar.so
make harness -j$(nproc)
```

!!! note "About GitHub Actions releases"
    Because 32-bit static gRPC is not vendored in `lib/`, `.github/workflows/CI.yml` currently builds and releases `observation_room.so`, `observation_room.dll`, `observation_room.pdb`, and `SHA256SUMS.txt` on `plugin-v*` tags.

## Building on Windows (x86)

`observation_room.dll` builds as 32-bit Windows (`Release|x86`) with Visual Studio / MSBuild:

```powershell
msbuild -m -t:SourceAutoRecord -p:"Configuration=Release;Platform=x86" SourceAutoRecord.sln
```

Artifacts land in `bin\observation_room.dll` and `bin\observation_room.pdb`.

## Pulling upstream SAR updates

Custom code lives in `src/Features/ObservationRoom/` and `src/Features/Harness/`, with small `#ifdef`-guarded hooks in `SAR.cpp`, `Server.cpp`, `SteamAPI.cpp`, and `Game.cpp`.

```bash
git remote add upstream https://github.com/p2sr/SourceAutoRecord.git
git fetch upstream
git merge upstream/master
```

After merging upstream, rebuild both targets without new warnings, verify `observation_room.so` has no gRPC linkage, and smoke-test in live Portal 2 before tagging a release. Leave upstream's `.github/workflows/Pages.yml` and `docs/web/` untouched to avoid merge conflicts.

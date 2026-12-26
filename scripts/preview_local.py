#!/usr/bin/env python3
"""Build and assemble all TestChambers sites into _site/ for local preview.

Mirrors the exact production GitHub Pages routing:
  /                   -> testchambers.github.io/index.html
  /leaderboard/       -> testchambers.github.io/leaderboard/
  /contributing/      -> testchambers.github.io/contributing/ (Zensical)
  /ObservationRoom/   -> ../ObservationRoom/ (Zensical)
  /TestChamber/       -> ../TestChamber/ (Zensical)
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

HUB_ROOT = Path(__file__).resolve().parents[1]
ORG_ROOT = HUB_ROOT.parent
OUT_DIR = HUB_ROOT / "_site"


def build_zensical(project_dir: Path) -> Path:
    print(f"==> Building Zensical docs in {project_dir}")
    subprocess.run(
        ["uvx", "--python", "python3", "zensical", "build", "--clean", "--strict"],
        cwd=project_dir,
        check=True,
    )
    return project_dir / "site"


def main() -> int:
    bench_site = build_zensical(HUB_ROOT / "benchmark")
    contrib_site = build_zensical(HUB_ROOT / "contributing")
    or_site = build_zensical(ORG_ROOT / "ObservationRoom")
    tc_site = build_zensical(ORG_ROOT / "TestChamber")

    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True)
    (OUT_DIR / ".nojekyll").write_text("", encoding="utf-8")

    for fname in (
        "index.html",
        "robots.txt",
        "sitemap_index.xml",
        "sitemap-root.xml",
        "google05318c8e76078484.html",
    ):
        shutil.copy2(HUB_ROOT / fname, OUT_DIR / fname)
    for name in ("assets", "leaderboard"):
        shutil.copytree(HUB_ROOT / name, OUT_DIR / name)
    if (HUB_ROOT / "data").exists():
        shutil.copytree(HUB_ROOT / "data", OUT_DIR / "data")
    else:
        (OUT_DIR / "data").mkdir(parents=True, exist_ok=True)

    shutil.copytree(bench_site, OUT_DIR / "benchmark")
    shutil.copytree(contrib_site, OUT_DIR / "contributing")
    shutil.copytree(or_site, OUT_DIR / "ObservationRoom")
    shutil.copytree(tc_site, OUT_DIR / "TestChamber")

    # Generate gitignored sample preview fixture strictly inside _site/data/ for local UI testing.
    subprocess.run(
        [
            "python3",
            str(HUB_ROOT / "scripts" / "build_leaderboard.py"),
            "--sample",
            "--out",
            str(OUT_DIR / "data" / "sample_preview.json"),
        ],
        check=True,
    )

    print(f"==> Local preview assembled at {OUT_DIR}")
    print("    Serve with: python3 -m http.server 8787 -d _site")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

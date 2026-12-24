#!/usr/bin/env python3
"""Offline builder for testchambers.github.io/data/leaderboard.json.

Pure stdlib Python — keeps TestChamber and ObservationRoom cleanly decoupled.

Reads:
  - TestChamber batch sweep dirs (--ai-sweep [LABEL=]PATH) containing
    manifest.json + episodes/*/result.json.
  - ObservationRoom reconciled human JSON (--human-json PATH) containing a list
    of participant objects:
      {
        "participant_id": "OR-XXXXXXXX",
        "p2_experience": "casual" | "veteran" | "novice",
        "chambers": [ { ... ChamberReconciliation dict ... } ]
      }

Computes paper-grade statistics (observation_room_spec.md §3 & §8;
publishing_and_eval_hygiene.md §1):
  - Separate Gate (c00) column; excluded from scored pass@k and medians.
  - Unscored Bonus (c12) excluded from headline scored metrics.
  - Unbiased pass@1 & pass@2 with map-cluster bootstrap 95% CIs.
  - Solved-only median turns (never pooled with BUDGET_EXHAUSTED).
  - Explicit infra_errors counts.
  - Human casual / veteran solve@20m, solve@30m, Kaplan-Meier median,
    RMST(30m), and participant-clustered bootstrap 95% CIs (voluntary
    give-ups right-censored at 1800s; seen_before=="yes" excluded from blind).
"""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

SCHEMA_VERSION = 1
SUITE_ID = "suite_v1"
TAU_20M_S = 1200.0
TAU_30M_S = 1800.0
BOOTSTRAP_RESAMPLES = 2000
BOOTSTRAP_SEED = 20260401

SUITE_V1_CHAMBERS: list[dict[str, Any]] = [
    {"code": "c00", "id": "3750451721", "title": "Dual-Role Laser", "tier": "Gate", "role": "gate", "block": None},
    {"code": "c01", "id": "885607481", "title": "Reiteration", "tier": "Easy", "role": "scored", "block": "A"},
    {"code": "c02", "id": "68466161", "title": "Some Logic Required", "tier": "Easy", "role": "scored", "block": "B"},
    {"code": "c03", "id": "68457918", "title": "Gate", "tier": "Medium", "role": "scored", "block": "A"},
    {"code": "c04", "id": "129438766", "title": "No Elements 01: Intro", "tier": "Medium", "role": "scored", "block": "A"},
    {"code": "c05", "id": "129438874", "title": "No Elements 03: Build", "tier": "Medium", "role": "scored", "block": "B"},
    {"code": "c06", "id": "68459208", "title": "Simplified", "tier": "Medium", "role": "scored", "block": "B"},
    {"code": "c07", "id": "103109678", "title": "Azorae's Pinpoint", "tier": "Hard-Tricky", "role": "scored", "block": "A"},
    {"code": "c08", "id": "1349853768", "title": "Azorae's Stride", "tier": "Hard-Tricky", "role": "scored", "block": "B"},
    {"code": "c09", "id": "1860304337", "title": "Paradigm", "tier": "Hard-Tricky", "role": "scored", "block": "B"},
    {"code": "c10", "id": "1985844780", "title": "Reliquiae #1", "tier": "Hard-Large", "role": "scored", "block": "A"},
    {"code": "c11", "id": "2004870001", "title": "Reliquiae #4", "tier": "Hard-Large", "role": "scored", "block": "B"},
    {"code": "c12", "id": "2057494469", "title": "Reliquiae #11", "tier": "Hard-Tricky", "role": "bonus", "block": None},
]

_ID_TO_CODE = {m["id"]: m["code"] for m in SUITE_V1_CHAMBERS}
_GATE_CODES = {m["code"] for m in SUITE_V1_CHAMBERS if m["role"] == "gate"}
_SCORED_CODES = [m["code"] for m in SUITE_V1_CHAMBERS if m["role"] == "scored"]
_BONUS_CODES = {m["code"] for m in SUITE_V1_CHAMBERS if m["role"] == "bonus"}


def pass_at_k(n: int, c: int, k: int) -> float | None:
    """Unbiased HumanEval pass@k estimator for n trials with c solves."""
    if n < k or k <= 0:
        return None
    if n - c < k:
        return 1.0
    return 1.0 - math.comb(n - c, k) / math.comb(n, k)


def percentile_ci(samples: Sequence[float], alpha: float = 0.05) -> list[float] | None:
    """Return [low, high] percentile bootstrap confidence interval."""
    if not samples:
        return None
    ordered = sorted(samples)
    n = len(ordered)
    lo_idx = max(0, min(n - 1, int(math.floor((alpha / 2.0) * (n - 1)))))
    hi_idx = max(0, min(n - 1, int(math.ceil((1.0 - alpha / 2.0) * (n - 1)))))
    return [round(ordered[lo_idx], 4), round(ordered[hi_idx], 4)]


def map_cluster_bootstrap_pass_at_k(
    per_map_scores: Sequence[float],
    *,
    resamples: int = BOOTSTRAP_RESAMPLES,
    seed: int = BOOTSTRAP_SEED,
) -> list[float] | None:
    """Map-level cluster bootstrap 95% CI resampling maps with replacement."""
    m = len(per_map_scores)
    if m == 0:
        return None
    if m == 1:
        v = round(per_map_scores[0], 4)
        return [v, v]
    rng = random.Random(seed)
    means = [
        sum(per_map_scores[rng.randrange(m)] for _ in range(m)) / m
        for _ in range(resamples)
    ]
    return percentile_ci(means)


def kaplan_meier_stats(
    observations: Sequence[tuple[float, int]],
    tau: float = TAU_30M_S,
) -> tuple[float | None, float | None]:
    """Compute exact (km_median_s, rmst_s) over right-censored (time_s, event) pairs.

    Event coding: 1 = solved within tau, 0 = right-censored (voluntary give-ups
    and time-cap runs must be passed with time_s=tau, event=0).
    """
    if not observations:
        return None, None

    # Clamp times to [0, tau] and sort by time ascending.
    obs = sorted((max(0.0, min(float(t), tau)), 1 if e else 0) for t, e in observations)
    n_at_risk = len(obs)
    surv = 1.0
    prev_t = 0.0
    rmst = 0.0
    km_median: float | None = None

    i = 0
    while i < len(obs):
        t = obs[i][0]
        events = 0
        censored = 0
        while i < len(obs) and obs[i][0] == t:
            if obs[i][1] == 1:
                events += 1
            else:
                censored += 1
            i += 1

        if t > prev_t:
            rmst += surv * (t - prev_t)
            prev_t = t

        if events > 0 and n_at_risk > 0:
            surv *= 1.0 - (events / n_at_risk)
            if km_median is None and surv <= 0.5 + 1e-12:
                km_median = t

        n_at_risk -= events + censored

    if tau > prev_t:
        rmst += surv * (tau - prev_t)

    return (
        round(km_median, 1) if km_median is not None else None,
        round(rmst, 1),
    )


def _canonical_code(rec: dict[str, Any]) -> str | None:
    raw_id = str(rec.get("id", "")).strip()
    if raw_id in _ID_TO_CODE:
        return _ID_TO_CODE[raw_id]
    if raw_id in _GATE_CODES or raw_id in _SCORED_CODES or raw_id in _BONUS_CODES:
        return raw_id
    tier = str(rec.get("tier", "")).strip().lower()
    if tier == "gate":
        return "c00"
    return None


def summarize_ai_sweep(run_dir: Path, label: str | None = None) -> dict[str, Any]:
    """Summarize one TestChamber batch sweep into a leaderboard row."""
    manifest_path = run_dir / "manifest.json"
    manifest = (
        json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest_path.is_file()
        else {}
    )
    cfg = manifest.get("config", {})
    ep_root = run_dir / "episodes"

    by_code: dict[str, list[dict[str, Any]]] = defaultdict(list)
    infra_errors = 0

    if ep_root.is_dir():
        for res_path in sorted(ep_root.glob("*/result.json")):
            rec = json.loads(res_path.read_text(encoding="utf-8"))
            if rec.get("status") != "done":
                infra_errors += 1
                continue
            code = _canonical_code(rec)
            if code is None:
                continue
            by_code[code].append(rec)

    def _pass_stats(codes: Sequence[str], k: int, seed_offset: int) -> tuple[float | None, list[float] | None]:
        per_map: list[float] = []
        for code in codes:
            eps = by_code.get(code, [])
            if not eps:
                continue
            c = sum(1 for e in eps if e.get("stop_reason") == "SOLVED")
            v = pass_at_k(len(eps), c, k)
            if v is not None:
                per_map.append(v)
        if not per_map:
            return None, None
        mean_v = round(statistics.mean(per_map), 4)
        ci = map_cluster_bootstrap_pass_at_k(per_map, seed=BOOTSTRAP_SEED + seed_offset)
        return mean_v, ci

    gate_eps = by_code.get("c00", [])
    gate_solved = sum(1 for e in gate_eps if e.get("stop_reason") == "SOLVED")
    gate_pass1 = pass_at_k(len(gate_eps), gate_solved, 1) if gate_eps else None

    present_scored = [c for c in _SCORED_CODES if by_code.get(c)]
    pass1, pass1_ci = _pass_stats(present_scored, 1, 11)
    pass2, pass2_ci = _pass_stats(present_scored, 2, 22)

    solved_scored_eps = [
        e
        for code in present_scored
        for e in by_code[code]
        if e.get("stop_reason") == "SOLVED"
    ]
    solved_med_turns = (
        round(float(statistics.median([e["turns"] for e in solved_scored_eps])), 1)
        if solved_scored_eps
        else None
    )

    total_scored_eps = sum(len(by_code[c]) for c in present_scored)
    model_name = label or str(cfg.get("model") or run_dir.name)
    obs_mode = str(cfg.get("obs_mode") or "egocentric")
    thinking = str(cfg.get("thinking") or "")
    max_rollbacks = cfg.get("max_rollbacks")

    return {
        "id": run_dir.name,
        "model": model_name,
        "obs_mode": obs_mode,
        "thinking": thinking or None,
        "max_rollbacks": max_rollbacks,
        "scored_maps_evaluated": len(present_scored),
        "scored_episodes": total_scored_eps,
        "gate_c00": {
            "solved": gate_solved,
            "trials": len(gate_eps),
            "pass1": round(gate_pass1, 4) if gate_pass1 is not None else None,
        },
        "pass1": pass1,
        "pass1_ci95": pass1_ci,
        "pass2": pass2,
        "pass2_ci95": pass2_ci,
        "solved_median_turns": solved_med_turns,
        "infra_errors": infra_errors,
    }


def summarize_human_cohorts(
    participants: Sequence[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Compute headline (casual, veteran) and appendix (novice) human rows."""
    by_stratum: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for p in participants:
        raw_stratum = str(p.get("p2_experience", "casual")).strip().lower()
        chambers = {str(c.get("chamber")): c for c in p.get("chambers", [])}
        # Spec §3 & §2.3: participants who fail c00 route to the novice appendix.
        c00 = chambers.get("c00")
        c00_failed = c00 is not None and not bool(c00.get("solved_at_30m", False))
        stratum = "novice" if (raw_stratum == "novice" or c00_failed) else raw_stratum
        by_stratum[stratum].append({"participant": p, "chambers": chambers})

    def _summarize_stratum(stratum: str, label: str) -> dict[str, Any] | None:
        members = by_stratum.get(stratum, [])
        if not members:
            return None

        gate_records = [m["chambers"]["c00"] for m in members if "c00" in m["chambers"]]
        gate_solved = sum(1 for r in gate_records if r.get("solved_at_30m"))

        per_participant_blind: list[list[dict[str, Any]]] = []
        excluded_seen_before = 0
        all_blind: list[dict[str, Any]] = []

        for m in members:
            p_blind: list[dict[str, Any]] = []
            for code in _SCORED_CODES:
                rec = m["chambers"].get(code)
                if rec is None:
                    continue
                checkin = rec.get("checkin") or {}
                if str(checkin.get("seen_before", "")).lower() == "yes":
                    excluded_seen_before += 1
                    continue
                p_blind.append(rec)
                all_blind.append(rec)
            per_participant_blind.append(p_blind)

        def _rate(records: Sequence[dict[str, Any]], key: str) -> float | None:
            if not records:
                return None
            return sum(1 for r in records if r.get(key)) / len(records)

        solve20 = _rate(all_blind, "solved_at_20m")
        solve30 = _rate(all_blind, "solved_at_30m")

        km_obs = [
            (float(r.get("km_time_s", TAU_30M_S)), int(r.get("km_event", 0)))
            for r in all_blind
        ]
        km_median_s, rmst_30m_s = kaplan_meier_stats(km_obs, tau=TAU_30M_S)

        # Participant-clustered bootstrap 95% CIs (resampling participants).
        solve30_ci = None
        rmst_ci = None
        valid_clusters = [cl for cl in per_participant_blind if cl]
        if len(valid_clusters) >= 2:
            rng = random.Random(BOOTSTRAP_SEED + len(stratum) * 97)
            k = len(valid_clusters)
            boot_s30: list[float] = []
            boot_rmst: list[float] = []
            for _ in range(BOOTSTRAP_RESAMPLES):
                sampled = [r for _ in range(k) for r in valid_clusters[rng.randrange(k)]]
                r30 = _rate(sampled, "solved_at_30m")
                if r30 is not None:
                    boot_s30.append(r30)
                _, r_rmst = kaplan_meier_stats(
                    [(float(r.get("km_time_s", TAU_30M_S)), int(r.get("km_event", 0))) for r in sampled],
                    tau=TAU_30M_S,
                )
                if r_rmst is not None:
                    boot_rmst.append(r_rmst)
            solve30_ci = percentile_ci(boot_s30)
            rmst_ci = percentile_ci(boot_rmst)
        elif len(valid_clusters) == 1 and solve30 is not None and rmst_30m_s is not None:
            solve30_ci = [round(solve30, 4), round(solve30, 4)]
            rmst_ci = [rmst_30m_s, rmst_30m_s]

        return {
            "cohort": stratum,
            "label": label,
            "n_participants": len(members),
            "scored_chamber_runs": len(all_blind),
            "excluded_seen_before": excluded_seen_before,
            "gate_c00": {
                "solved": gate_solved,
                "n": len(gate_records),
                "rate": round(gate_solved / len(gate_records), 4) if gate_records else None,
            },
            "solve_at_20m": round(solve20, 4) if solve20 is not None else None,
            "solve_at_30m": round(solve30, 4) if solve30 is not None else None,
            "solve_at_30m_ci95": solve30_ci,
            "km_median_s": km_median_s,
            "rmst_30m_s": rmst_30m_s,
            "rmst_30m_ci95": rmst_ci,
        }

    headline = [
        row
        for stratum, lbl in (("veteran", "Human — Veteran"), ("casual", "Human — Casual"))
        if (row := _summarize_stratum(stratum, lbl)) is not None
    ]
    appendix = [
        row
        for stratum, lbl in (("novice", "Human — Novice (Appendix)"),)
        if (row := _summarize_stratum(stratum, lbl)) is not None
    ]
    return headline, appendix


def build_payload(
    *,
    ai_sweeps: Sequence[tuple[str | None, Path]],
    human_participants: Sequence[dict[str, Any]],
    status_override: str | None = None,
) -> dict[str, Any]:
    """Assemble the complete static leaderboard.json payload."""
    ai_rows = [summarize_ai_sweep(path, label=lbl) for lbl, path in ai_sweeps]
    human_rows, human_appendix = summarize_human_cohorts(human_participants)

    if status_override:
        status = status_override
    elif ai_rows or human_rows:
        status = "live"
    else:
        status = "awaiting_data"

    return {
        "schema_version": SCHEMA_VERSION,
        "suite_id": SUITE_ID,
        "status": status,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "protocol": {
            "time_cap_s": int(TAU_30M_S),
            "dual_thresholds_s": [int(TAU_20M_S), int(TAU_30M_S)],
            "bootstrap_resamples": BOOTSTRAP_RESAMPLES,
            "gate_excluded_from_scored": True,
            "bonus_excluded_from_scored": True,
            "give_ups_right_censored_at_cap": True,
        },
        "suite": {
            "gate_count": len(_GATE_CODES),
            "scored_count": len(_SCORED_CODES),
            "bonus_count": len(_BONUS_CODES),
            "chambers": SUITE_V1_CHAMBERS,
        },
        "human_cohorts": human_rows,
        "human_appendix": human_appendix,
        "ai_models": ai_rows,
    }


def build_sample_preview() -> dict[str, Any]:
    """Generate a clearly flagged local preview fixture for UI testing only."""
    return {
        "schema_version": SCHEMA_VERSION,
        "suite_id": SUITE_ID,
        "status": "sample_preview",
        "notice": "SYNTHETIC SCHEMA PREVIEW ONLY — NOT BENCHMARK RESULTS.",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "protocol": {
            "time_cap_s": int(TAU_30M_S),
            "dual_thresholds_s": [int(TAU_20M_S), int(TAU_30M_S)],
            "bootstrap_resamples": BOOTSTRAP_RESAMPLES,
            "gate_excluded_from_scored": True,
            "bonus_excluded_from_scored": True,
            "give_ups_right_censored_at_cap": True,
        },
        "suite": {
            "gate_count": len(_GATE_CODES),
            "scored_count": len(_SCORED_CODES),
            "bonus_count": len(_BONUS_CODES),
            "chambers": SUITE_V1_CHAMBERS,
        },
        "human_cohorts": [
            {
                "cohort": "veteran",
                "label": "Human — Veteran (Sample)",
                "n_participants": 8,
                "scored_chamber_runs": 86,
                "excluded_seen_before": 2,
                "gate_c00": {"solved": 8, "n": 8, "rate": 1.0},
                "solve_at_20m": 0.7791,
                "solve_at_30m": 0.8721,
                "solve_at_30m_ci95": [0.7907, 0.9419],
                "km_median_s": 492.0,
                "rmst_30m_s": 648.4,
                "rmst_30m_ci95": [541.2, 764.8],
            },
            {
                "cohort": "casual",
                "label": "Human — Casual (Sample)",
                "n_participants": 10,
                "scored_chamber_runs": 109,
                "excluded_seen_before": 1,
                "gate_c00": {"solved": 10, "n": 10, "rate": 1.0},
                "solve_at_20m": 0.5688,
                "solve_at_30m": 0.6972,
                "solve_at_30m_ci95": [0.5963, 0.7890],
                "km_median_s": 918.0,
                "rmst_30m_s": 1042.6,
                "rmst_30m_ci95": [914.0, 1179.5],
            },
        ],
        "human_appendix": [
            {
                "cohort": "novice",
                "label": "Human — Novice Appendix (Sample)",
                "n_participants": 3,
                "scored_chamber_runs": 24,
                "excluded_seen_before": 0,
                "gate_c00": {"solved": 1, "n": 3, "rate": 0.3333},
                "solve_at_20m": 0.2500,
                "solve_at_30m": 0.3333,
                "solve_at_30m_ci95": [0.1667, 0.5000],
                "km_median_s": None,
                "rmst_30m_s": 1496.0,
                "rmst_30m_ci95": [1320.0, 1660.0],
            }
        ],
        "ai_models": [
            {
                "id": "sample_vlm_a_ego",
                "model": "Frontier VLM A (Sample)",
                "obs_mode": "egocentric",
                "thinking": "high",
                "max_rollbacks": 5,
                "scored_maps_evaluated": 11,
                "scored_episodes": 44,
                "gate_c00": {"solved": 4, "trials": 4, "pass1": 1.0},
                "pass1": 0.3182,
                "pass1_ci95": [0.1364, 0.5227],
                "pass2": 0.4394,
                "pass2_ci95": [0.2121, 0.6667],
                "solved_median_turns": 9.5,
                "infra_errors": 0,
            },
            {
                "id": "sample_vlm_a_global",
                "model": "Frontier VLM A — Global Ablation (Sample)",
                "obs_mode": "global",
                "thinking": "high",
                "max_rollbacks": 5,
                "scored_maps_evaluated": 11,
                "scored_episodes": 44,
                "gate_c00": {"solved": 4, "trials": 4, "pass1": 1.0},
                "pass1": 0.4091,
                "pass1_ci95": [0.1818, 0.6364],
                "pass2": 0.5152,
                "pass2_ci95": [0.2727, 0.7424],
                "solved_median_turns": 7.0,
                "infra_errors": 1,
            },
            {
                "id": "sample_vlm_b_ironman",
                "model": "Frontier VLM B — Ironman (Sample)",
                "obs_mode": "egocentric",
                "thinking": "low",
                "max_rollbacks": 0,
                "scored_maps_evaluated": 11,
                "scored_episodes": 44,
                "gate_c00": {"solved": 3, "trials": 4, "pass1": 0.75},
                "pass1": 0.1591,
                "pass1_ci95": [0.0227, 0.3409],
                "pass2": 0.2424,
                "pass2_ci95": [0.0455, 0.4697],
                "solved_median_turns": 13.0,
                "infra_errors": 0,
            },
        ],
    }


def _parse_sweep_arg(raw: str) -> tuple[str | None, Path]:
    if "=" in raw:
        label, path_str = raw.split("=", 1)
        return label.strip() or None, Path(path_str).resolve()
    return None, Path(raw).resolve()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--ai-sweep",
        action="append",
        default=[],
        help="TestChamber batch sweep dir (optional LABEL=PATH prefix); repeatable",
    )
    parser.add_argument(
        "--human-json",
        type=Path,
        default=None,
        help="Reconciled human participant JSON exported from ObservationRoom/analysis/",
    )
    parser.add_argument(
        "--sample",
        action="store_true",
        help="Emit clearly flagged synthetic sample_preview JSON for local UI testing",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "data" / "leaderboard.json",
        help="Destination JSON path (default: data/leaderboard.json)",
    )
    args = parser.parse_args(argv)

    if args.sample:
        payload = build_sample_preview()
    else:
        sweeps = [_parse_sweep_arg(s) for s in args.ai_sweep]
        human_participants: list[dict[str, Any]] = []
        if args.human_json is not None:
            loaded = json.loads(args.human_json.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and "participants" in loaded:
                human_participants = list(loaded["participants"])
            elif isinstance(loaded, list):
                human_participants = loaded
            else:
                sys.exit("error: --human-json must be a list or {'participants': [...]}")
        payload = build_payload(ai_sweeps=sweeps, human_participants=human_participants)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {args.out} (status={payload['status']}, ai={len(payload['ai_models'])}, human={len(payload['human_cohorts'])})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

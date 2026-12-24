"""Unit tests for scripts/build_leaderboard.py statistical invariants."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_leaderboard as bl  # noqa: E402


class TestLeaderboardStats(unittest.TestCase):
    def test_pass_at_k_unbiased(self) -> None:
        self.assertAlmostEqual(bl.pass_at_k(4, 2, 1), 0.5)
        self.assertAlmostEqual(bl.pass_at_k(4, 2, 2), 1.0 - 1 / 6)
        self.assertEqual(bl.pass_at_k(4, 4, 2), 1.0)
        self.assertEqual(bl.pass_at_k(4, 0, 2), 0.0)
        self.assertIsNone(bl.pass_at_k(1, 1, 2))

    def test_kaplan_meier_and_rmst_with_right_censoring(self) -> None:
        # 4 observations: two solve at 600s and 1200s; two voluntary give-ups
        # right-censored at tau=1800s -> S(t): 1.0 on [0,600), 0.75 on [600,1200), 0.50 on [1200,1800]
        # Exact KM median = 1200.0; exact RMST = 600*1.0 + 600*0.75 + 600*0.50 = 1350.0
        obs = [(600.0, 1), (1200.0, 1), (1800.0, 0), (1800.0, 0)]
        med, rmst = bl.kaplan_meier_stats(obs, tau=1800.0)
        self.assertEqual(med, 1200.0)
        self.assertEqual(rmst, 1350.0)

        # Less than 50% solved -> median is None (>30m), RMST stays finite.
        obs_hard = [(900.0, 1), (1800.0, 0), (1800.0, 0)]
        med_hard, rmst_hard = bl.kaplan_meier_stats(obs_hard, tau=1800.0)
        self.assertIsNone(med_hard)
        self.assertAlmostEqual(rmst_hard, 900.0 * 1.0 + 900.0 * (2.0 / 3.0), places=1)

    def test_ai_sweep_gate_bonus_exclusion_and_solved_only_turns(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            sweep_dir = Path(td) / "demo_sweep"
            ep_root = sweep_dir / "episodes"
            ep_root.mkdir(parents=True)
            (sweep_dir / "manifest.json").write_text(
                json.dumps({"config": {"model": "test-vlm", "obs_mode": "egocentric", "max_rollbacks": 5}}),
                encoding="utf-8",
            )

            def add_ep(name: str, map_id: str, status: str, stop_reason: str, turns: int) -> None:
                d = ep_root / name
                d.mkdir()
                (d / "result.json").write_text(
                    json.dumps({"id": map_id, "status": status, "stop_reason": stop_reason, "turns": turns}),
                    encoding="utf-8",
                )

            # Gate c00: 2/2 solved (must NOT inflate scored pass@1!)
            add_ep("g1", "3750451721", "done", "SOLVED", 3)
            add_ep("g2", "3750451721", "done", "SOLVED", 4)
            # Scored c01: 1/2 solved (6 turns solved, 20 turns budget exhausted)
            add_ep("s1", "885607481", "done", "SOLVED", 6)
            add_ep("s2", "885607481", "done", "BUDGET_EXHAUSTED", 20)
            # Scored c02: 0/2 solved + 1 infra crash
            add_ep("s3", "68466161", "done", "BUDGET_EXHAUSTED", 20)
            add_ep("s4", "68466161", "done", "BUDGET_EXHAUSTED", 20)
            add_ep("s5", "68466161", "error", "INFRA_CRASH", 0)
            # Bonus c12: 2/2 solved (must NOT enter scored pass@1 or solved_median_turns!)
            add_ep("b1", "2057494469", "done", "SOLVED", 1)
            add_ep("b2", "2057494469", "done", "SOLVED", 1)

            row = bl.summarize_ai_sweep(sweep_dir)
            self.assertEqual(row["gate_c00"]["solved"], 2)
            self.assertEqual(row["gate_c00"]["trials"], 2)
            self.assertAlmostEqual(row["gate_c00"]["pass1"], 1.0)
            # Scored maps: c01 (0.5) and c02 (0.0) -> mean pass@1 = 0.25, pass@2 = 0.5
            self.assertEqual(row["scored_maps_evaluated"], 2)
            self.assertAlmostEqual(row["pass1"], 0.25)
            self.assertAlmostEqual(row["pass2"], 0.5)
            # Solved-only median turns ignores the 20-turn failures and bonus 1-turn runs!
            self.assertEqual(row["solved_median_turns"], 6.0)
            self.assertEqual(row["infra_errors"], 1)

    def test_human_cohorts_seen_before_and_c00_routing(self) -> None:
        participants = [
            {
                "participant_id": "OR-AAA00001",
                "p2_experience": "casual",
                "chambers": [
                    {"chamber": "c00", "solved_at_20m": True, "solved_at_30m": True, "km_time_s": 120.0, "km_event": 1},
                    {"chamber": "c01", "solved_at_20m": True, "solved_at_30m": True, "km_time_s": 300.0, "km_event": 1, "checkin": {"seen_before": "no"}},
                    {"chamber": "c02", "solved_at_20m": True, "solved_at_30m": True, "km_time_s": 200.0, "km_event": 1, "checkin": {"seen_before": "yes"}},
                ],
            },
            {
                "participant_id": "OR-AAA00002",
                "p2_experience": "casual",
                "chambers": [
                    # Failed c00 -> must route to novice appendix!
                    {"chamber": "c00", "solved_at_20m": False, "solved_at_30m": False, "km_time_s": 1800.0, "km_event": 0},
                    {"chamber": "c01", "solved_at_20m": False, "solved_at_30m": False, "km_time_s": 1800.0, "km_event": 0},
                ],
            },
        ]
        headline, appendix = bl.summarize_human_cohorts(participants)
        self.assertEqual(len(headline), 1)
        self.assertEqual(headline[0]["cohort"], "casual")
        self.assertEqual(headline[0]["n_participants"], 1)
        self.assertEqual(headline[0]["scored_chamber_runs"], 1)
        self.assertEqual(headline[0]["excluded_seen_before"], 1)
        self.assertEqual(len(appendix), 1)
        self.assertEqual(appendix[0]["cohort"], "novice")

    def test_sample_preview_and_awaiting_data(self) -> None:
        empty = bl.build_payload(ai_sweeps=[], human_participants=[])
        self.assertEqual(empty["status"], "awaiting_data")
        self.assertEqual(empty["suite"]["scored_count"], 11)

        sample = bl.build_sample_preview()
        self.assertEqual(sample["status"], "sample_preview")
        self.assertEqual(len(sample["human_cohorts"]), 2)
        self.assertGreaterEqual(len(sample["ai_models"]), 3)


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from redteam.cli import main
from redteam.config import DEFAULT_TOML, AttackSpec, SubnetConfig, load_config
from redteam.gate import evaluate_result, thresholds_from_preset
from redteam.report import write_html
from redteam.simulator import run_simulation


class SimulatorTests(unittest.TestCase):
    def setUp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "subnet.toml"
            path.write_text(DEFAULT_TOML, encoding="utf-8")
            self.config = load_config(path)

    def test_deterministic_for_same_seed(self) -> None:
        first = run_simulation(self.config, rounds=12, seed=self.config.seed).to_dict()
        second = run_simulation(self.config, rounds=12, seed=self.config.seed).to_dict()
        self.assertEqual(first, second)

    def test_attackers_and_honest_miners_are_present(self) -> None:
        result = run_simulation(self.config, rounds=12)
        summary = result.summary
        self.assertEqual(summary["attacker_count"], 26)
        self.assertGreater(summary["honest_count"], 0)
        self.assertEqual(len(result.rounds), 12)

    def test_metrics_are_bounded(self) -> None:
        result = run_simulation(self.config, rounds=12)
        for row in result.rounds:
            self.assertGreaterEqual(row.attacker_reward_share, 0.0)
            self.assertLessEqual(row.attacker_reward_share, 1.0)
            self.assertGreaterEqual(row.gini, 0.0)
            self.assertLessEqual(row.gini, 1.0)
            self.assertGreaterEqual(row.detection_rate, 0.0)
            self.assertLessEqual(row.detection_rate, 1.0)

    def test_final_rewards_sum_to_one(self) -> None:
        result = run_simulation(self.config, rounds=12)
        self.assertAlmostEqual(
            sum(miner["final_reward"] for miner in result.miners),
            1.0,
            places=5,
        )
        self.assertTrue(any(miner["role"] != "honest" for miner in result.miners))

    def test_html_report_is_self_contained(self) -> None:
        result = run_simulation(self.config, rounds=8)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.html"
            write_html(result.to_dict(), path)
            text = path.read_text(encoding="utf-8")
        self.assertIn("<!doctype html>", text)
        self.assertIn("demo-subnet-a", text)
        self.assertNotIn("http://", text)
        self.assertNotIn("https://", text)

    def test_html_report_renders_gate_and_top_leaks(self) -> None:
        result = run_simulation(self.config, rounds=12)
        data = result.to_dict()
        data["gate"] = evaluate_result(
            data,
            thresholds_from_preset("balanced"),
            preset="balanced",
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.html"
            write_html(data, path)
            text = path.read_text(encoding="utf-8")
        self.assertIn("CI gate", text)
        self.assertIn("Top leaking UIDs", text)
        self.assertIn("Top attacker UID", text)
        self.assertIn("Reward / stake", text)
        self.assertNotIn("http://", text)
        self.assertNotIn("https://", text)

    def test_cli_run_writes_both_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "subnet.toml"
            config_path.write_text(DEFAULT_TOML, encoding="utf-8")
            out_dir = Path(tmp) / "out"
            code = main(
                [
                    "run",
                    "--config",
                    str(config_path),
                    "--out",
                    str(out_dir),
                    "--rounds",
                    "6",
                    "--quiet",
                ]
            )
            self.assertEqual(code, 0)
            self.assertTrue((out_dir / "result.json").exists())
            self.assertTrue((out_dir / "report.html").exists())

    def test_cli_run_attaches_gate_to_both_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "subnet.toml"
            config_path.write_text(DEFAULT_TOML, encoding="utf-8")
            out_dir = Path(tmp) / "out"
            code = main(
                [
                    "run",
                    "--config",
                    str(config_path),
                    "--out",
                    str(out_dir),
                    "--rounds",
                    "6",
                    "--quiet",
                    "--gate-preset",
                    "permissive",
                ]
            )
            self.assertEqual(code, 0)
            data = json.loads((out_dir / "result.json").read_text(encoding="utf-8"))
            self.assertEqual(data["gate"]["preset"], "permissive")
            self.assertIn("passed", data["gate"])
            self.assertEqual(len(data["gate"]["checks"]), 4)
            report = (out_dir / "report.html").read_text(encoding="utf-8")
            self.assertIn("CI gate", report)
            self.assertIn("preset permissive", report)

    def test_cli_fail_on_gate_returns_one_after_writing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "subnet.toml"
            config_path.write_text(DEFAULT_TOML, encoding="utf-8")
            out_dir = Path(tmp) / "out"
            code = main(
                [
                    "run",
                    "--config",
                    str(config_path),
                    "--out",
                    str(out_dir),
                    "--rounds",
                    "30",
                    "--quiet",
                    "--gate-preset",
                    "balanced",
                    "--fail-on-gate",
                ]
            )
            self.assertEqual(code, 1)
            self.assertTrue((out_dir / "result.json").exists())
            self.assertTrue((out_dir / "report.html").exists())


    def test_real_stake_profile_is_used_and_normalized(self) -> None:
        config = SubnetConfig(
            name="real-profile",
            num_miners=6,
            num_validators=3,
            miner_stakes=(1.0, 2.0, 3.0, 4.0, 5.0, 6.0),
            validator_stakes=(1.0, 2.0, 3.0),
            attacks=(AttackSpec("lazy", 1, 0.5),),
        )
        result = run_simulation(config, rounds=5, seed=1)
        self.assertEqual(len(result.miners), 6)
        self.assertEqual(len(result.validators), 3)
        self.assertAlmostEqual(sum(m["stake"] for m in result.miners), 1.0, places=5)
        self.assertAlmostEqual(sum(v["stake"] for v in result.validators), 1.0, places=5)

    def test_top_attacker_assignment_gives_largest_validator_stake_to_attacker(self) -> None:
        config = SubnetConfig(
            name="stake-capture",
            num_miners=6,
            num_validators=4,
            colluder_validator_fraction=0.25,
            weight_copier_fraction=0.25,
            validator_stakes=(1.0, 2.0, 3.0, 100.0),
            stake_assignment="top_attackers",
            attacks=(AttackSpec("lazy", 1, 0.5),),
        )
        result = run_simulation(config, rounds=3, seed=1)
        largest = max(result.validators, key=lambda v: v["stake"])
        self.assertNotEqual(largest["role"], "honest")


if __name__ == "__main__":
    unittest.main()

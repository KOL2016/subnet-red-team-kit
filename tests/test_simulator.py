from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from redteam.cli import main
from redteam.config import DEFAULT_TOML, load_config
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


if __name__ == "__main__":
    unittest.main()

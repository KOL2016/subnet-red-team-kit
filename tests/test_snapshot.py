from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from redteam.snapshot import (
    SnapshotError,
    calibrate_config,
    load_snapshot,
    normalize_snapshot,
    summarize_snapshot,
)


class SnapshotTests(unittest.TestCase):
    def test_summary_shape(self) -> None:
        raw = {
            "netuid": 7,
            "block": 100,
            "neurons": [
                {"uid": 0, "stake": 90.0, "incentive": 0.5},
                {"uid": 1, "stake": 10.0, "incentive": 0.5},
            ],
        }
        summary = summarize_snapshot(raw)
        self.assertEqual(summary["netuid"], 7)
        self.assertEqual(summary["neuron_count"], 2)
        self.assertGreater(summary["stake_gini"], 0.0)

    def test_missing_neurons_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "snapshot.json"
            path.write_text(json.dumps({"netuid": 1}), encoding="utf-8")
            with self.assertRaises(SnapshotError):
                load_snapshot(path)

    def test_sample_snapshot_loads(self) -> None:
        sample = Path(__file__).resolve().parents[1] / "examples" / "snapshot_sample.json"
        snapshot = load_snapshot(sample)
        summary = summarize_snapshot(snapshot)
        self.assertEqual(summary["neuron_count"], 8)
        self.assertIn("stake_gini", summary)

    def test_parallel_array_snapshot_is_normalized(self) -> None:
        snapshot = normalize_snapshot(
            {
                "netuid": 8,
                "block": 10,
                "uids": [0, 1, 2],
                "stake": ["100.0α", "25.0α", "1.0α"],
                "incentive": [0.1, 0.2, 0.3],
                "validator_permit": [True, False, False],
            }
        )
        self.assertEqual(len(snapshot["neurons"]), 3)
        self.assertEqual(snapshot["neurons"][0]["stake"], 100.0)
        self.assertTrue(snapshot["neurons"][0]["validator_permit"])

    def test_calibration_builds_runnable_config(self) -> None:
        snapshot = normalize_snapshot(
            {
                "netuid": 8,
                "block": 10,
                "tempo": 360,
                "source": "unit-test",
                "neurons": [
                    {"uid": 0, "stake": 100.0, "incentive": 0.0, "validator_permit": True},
                    {"uid": 1, "stake": 50.0, "incentive": 0.0, "validator_permit": True},
                    {"uid": 2, "stake": 25.0, "incentive": 0.0, "validator_permit": True},
                    {"uid": 3, "stake": 10.0, "incentive": 0.1, "validator_permit": False},
                    {"uid": 4, "stake": 5.0, "incentive": 0.1, "validator_permit": False},
                    {"uid": 5, "stake": 2.0, "incentive": 0.1, "validator_permit": False},
                    {"uid": 6, "stake": 1.0, "incentive": 0.1, "validator_permit": False},
                    {"uid": 7, "stake": 0.5, "incentive": 0.1, "validator_permit": False},
                ],
            }
        )
        config = calibrate_config(snapshot, rounds=10, seed=7)
        self.assertEqual(config["num_miners"], 5)
        self.assertEqual(config["num_validators"], 3)
        self.assertEqual(len(config["miner_stakes"]), 5)
        self.assertEqual(len(config["validator_stakes"]), 3)
        self.assertGreaterEqual(sum(a["count"] for a in config["attacks"]), 1)
        self.assertLess(sum(a["count"] for a in config["attacks"]), 5)


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from redteam.snapshot import SnapshotError, load_snapshot, summarize_snapshot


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


if __name__ == "__main__":
    unittest.main()

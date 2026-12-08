from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class GateTests(unittest.TestCase):
    def _run(self, summary: dict, *extra: str) -> subprocess.CompletedProcess:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "result.json"
            path.write_text(json.dumps({"summary": summary}), encoding="utf-8")
            script = Path(__file__).resolve().parents[1] / "scripts" / "check_gate.py"
            return subprocess.run(
                [sys.executable, str(script), str(path), *extra],
                capture_output=True,
                text=True,
                check=False,
            )

    def test_passing_gate(self) -> None:
        proc = self._run(
            {
                "attacker_reward_share": {"mean": 0.05},
                "capture_ratio": {"mean": 0.5},
                "detection_rate": {"mean": 0.9},
                "attack_roi": {"mean": 0.2},
            }
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_failing_gate(self) -> None:
        proc = self._run(
            {
                "attacker_reward_share": {"mean": 0.40},
                "capture_ratio": {"mean": 2.5},
                "detection_rate": {"mean": 0.10},
                "attack_roi": {"mean": 4.0},
            }
        )
        self.assertEqual(proc.returncode, 1)
        self.assertIn("FAIL", proc.stdout)


if __name__ == "__main__":
    unittest.main()

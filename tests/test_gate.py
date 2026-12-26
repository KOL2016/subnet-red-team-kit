from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class GateTests(unittest.TestCase):
    def _run(
        self,
        summary: dict,
        *extra: str,
        config: dict | None = None,
    ) -> subprocess.CompletedProcess:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "result.json"
            payload = {"summary": summary}
            if config is not None:
                payload["config"] = config
            path.write_text(json.dumps(payload), encoding="utf-8")
            script = Path(__file__).resolve().parents[1] / "scripts" / "check_gate.py"
            return subprocess.run(
                [sys.executable, str(script), str(path), *extra],
                capture_output=True,
                text=True,
                check=False,
            )

    @staticmethod
    def _summary(
        attacker_share: float = 0.05,
        capture: float = 0.5,
        detection: float = 0.9,
        roi: float = 0.2,
    ) -> dict:
        return {
            "attacker_reward_share": {"mean": attacker_share},
            "capture_ratio": {"mean": capture},
            "detection_rate": {"mean": detection},
            "attack_roi": {"mean": roi},
        }

    def test_passing_gate(self) -> None:
        proc = self._run(self._summary())
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_failing_gate(self) -> None:
        proc = self._run(
            self._summary(
                attacker_share=0.40,
                capture=2.5,
                detection=0.10,
                roi=4.0,
            )
        )
        self.assertEqual(proc.returncode, 1)
        self.assertIn("FAIL", proc.stdout)

    def test_preset_boundary_passes_at_exact_threshold(self) -> None:
        proc = self._run(
            self._summary(
                attacker_share=0.10,
                capture=0.80,
                detection=0.60,
                roi=1.00,
            ),
            "--preset",
            "strict",
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("PASS", proc.stdout)

    def test_preset_boundary_fails_just_outside(self) -> None:
        proc = self._run(
            self._summary(
                attacker_share=0.1001,
                capture=0.8001,
                detection=0.5999,
                roi=1.0001,
            ),
            "--preset",
            "strict",
        )
        self.assertEqual(proc.returncode, 1)
        self.assertIn("4 gate(s) failed", proc.stderr)

    def test_preset_can_be_overridden(self) -> None:
        summary = self._summary(
            attacker_share=0.05,
            capture=0.5,
            detection=0.9,
            roi=1.20,
        )
        strict = self._run(summary, "--preset", "strict")
        self.assertEqual(strict.returncode, 1, strict.stdout)
        override = self._run(
            summary,
            "--preset",
            "strict",
            "--max-attack-roi",
            "1.50",
        )
        self.assertEqual(override.returncode, 0, override.stdout + override.stderr)

    def test_json_output_is_machine_readable(self) -> None:
        proc = self._run(self._summary(), "--preset", "balanced", "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertTrue(payload["passed"])
        self.assertEqual(payload["preset"], "balanced")
        self.assertEqual(len(payload["checks"]), 4)

    def test_zero_attackers_skips_detection_check(self) -> None:
        summary = self._summary(detection=0.0)
        summary["attacker_count"] = 0
        proc = self._run(summary, "--preset", "strict", "--json")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertTrue(payload["passed"])
        self.assertEqual(payload["failed"], 0)
        detection = next(
            check for check in payload["checks"] if check["metric"] == "detection_rate"
        )
        self.assertTrue(detection["skipped"])
        self.assertTrue(detection["passed"])

    def test_zero_attacker_reward_share_skips_detection_check(self) -> None:
        summary = self._summary(
            attacker_share=0.0,
            capture=0.0,
            detection=0.0,
            roi=-1.0,
        )
        summary["attacker_count"] = 3
        proc = self._run(summary, "--preset", "strict", "--json")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertTrue(payload["passed"])
        self.assertEqual(payload["failed"], 0)
        detection = next(
            check for check in payload["checks"] if check["metric"] == "detection_rate"
        )
        self.assertTrue(detection["skipped"])
        self.assertIn("zero reward share", detection["reason"])

    def test_zero_registration_cost_skips_roi_check(self) -> None:
        summary = self._summary(
            attacker_share=0.05,
            capture=0.5,
            detection=0.9,
            roi=999.0,
        )
        summary["attacker_count"] = 3
        proc = self._run(
            summary,
            "--preset",
            "strict",
            "--json",
            config={"registration_cost": 0.0},
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertTrue(payload["passed"])
        roi_check = next(
            check for check in payload["checks"] if check["metric"] == "attack_roi"
        )
        self.assertTrue(roi_check["skipped"])
        self.assertIn("registration_cost is zero", roi_check["reason"])

    def test_positive_registration_cost_still_checks_roi(self) -> None:
        summary = self._summary(
            attacker_share=0.05,
            capture=0.5,
            detection=0.9,
            roi=5.0,
        )
        summary["attacker_count"] = 3
        proc = self._run(
            summary,
            "--preset",
            "strict",
            "--json",
            config={"registration_cost": 0.002},
        )
        self.assertEqual(proc.returncode, 1, proc.stdout)
        payload = json.loads(proc.stdout)
        roi_check = next(
            check for check in payload["checks"] if check["metric"] == "attack_roi"
        )
        self.assertFalse(roi_check["skipped"])
        self.assertFalse(roi_check["passed"])

    def test_list_presets(self) -> None:
        script = Path(__file__).resolve().parents[1] / "scripts" / "check_gate.py"
        proc = subprocess.run(
            [sys.executable, str(script), "--list-presets"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for name in ("permissive", "balanced", "strict"):
            self.assertIn(name, proc.stdout)


if __name__ == "__main__":
    unittest.main()

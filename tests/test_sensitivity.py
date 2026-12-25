from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from redteam.cli import main
from redteam.config import DEFAULT_TOML, AttackSpec, SubnetConfig
from redteam.sensitivity import render_markdown, run_sensitivity


class SensitivityTests(unittest.TestCase):
    def _config(self) -> SubnetConfig:
        return SubnetConfig(
            name="sensitivity-demo",
            rounds=6,
            num_miners=12,
            num_validators=5,
            colluder_validator_fraction=0.2,
            weight_copier_fraction=0.2,
            registration_cost=0.01,
            attacks=(
                AttackSpec("lazy", 2, 0.6),
                AttackSpec("sybil", 2, 0.7),
            ),
        )

    def test_sweep_has_all_axes_and_base(self) -> None:
        result = run_sensitivity(self._config(), rounds=4, seeds=1)
        self.assertEqual(
            [axis["parameter"] for axis in result["axes"]],
            [
                "registration_cost",
                "detector_sensitivity",
                "attacker_share",
                "colluder_validator_fraction",
            ],
        )
        for axis in result["axes"]:
            self.assertGreaterEqual(len(axis["points"]), 4)
            for point in axis["points"]:
                if "error" in point:
                    continue
                self.assertIn("attacker_reward_share", point["metrics"])
                self.assertIn("attack_roi", point["metrics"])
        self.assertIn("attacker_reward_share", result["base"]["metrics"])
        markdown = render_markdown(result)
        self.assertIn("## registration_cost", markdown)
        self.assertIn("## colluder_validator_fraction", markdown)
        self.assertIn("| Value | Attacker share |", markdown)

    def test_sweep_shows_negative_roi_at_high_registration_cost(self) -> None:
        result = run_sensitivity(self._config(), rounds=4, seeds=1)
        points = result["axes"][0]["points"]
        roi_values = [p["metrics"]["attack_roi"] for p in points if "metrics" in p]
        self.assertTrue(any(value < 0 for value in roi_values), roi_values)

    def test_cli_sensitivity_writes_json_and_markdown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "subnet.toml"
            config_path.write_text(DEFAULT_TOML, encoding="utf-8")
            out_dir = Path(tmp) / "sensitivity"
            code = main(
                [
                    "sensitivity",
                    "--config",
                    str(config_path),
                    "--out",
                    str(out_dir),
                    "--rounds",
                    "2",
                    "--seeds",
                    "1",
                ]
            )
            self.assertEqual(code, 0)
            data = json.loads((out_dir / "sensitivity.json").read_text(encoding="utf-8"))
            self.assertEqual(data["config_name"], "demo-subnet-a")
            self.assertTrue((out_dir / "sensitivity.md").exists())

    def test_calibrate_measured_overrides_are_applied_and_validated(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            measured = Path(tmp) / "measured.json"
            measured.write_text(
                json.dumps(
                    {
                        "lazy": {
                            "quality_multiplier": 0.41,
                            "detectability": 0.62,
                        }
                    }
                ),
                encoding="utf-8",
            )
            out = Path(tmp) / "calibrated.json"
            root = Path(__file__).resolve().parents[1]
            code = main(
                [
                    "calibrate",
                    "--snapshot",
                    str(root / "examples" / "snapshot_subnet8.json"),
                    "--out",
                    str(out),
                    "--rounds",
                    "10",
                    "--measured",
                    str(measured),
                ]
            )
            self.assertEqual(code, 0)
            config = json.loads(out.read_text(encoding="utf-8"))
            lazy = next(a for a in config["attacks"] if a["type"] == "lazy")
            self.assertEqual(lazy["quality_multiplier"], 0.41)
            self.assertEqual(lazy["detectability"], 0.62)

            bad = Path(tmp) / "bad.json"
            bad.write_text(json.dumps({"no_such_attack": {}}), encoding="utf-8")
            code = main(
                [
                    "calibrate",
                    "--snapshot",
                    str(root / "examples" / "snapshot_subnet8.json"),
                    "--out",
                    str(Path(tmp) / "bad-out.json"),
                    "--rounds",
                    "10",
                    "--measured",
                    str(bad),
                ]
            )
            self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from redteam import cli
from redteam.incentive_ci import (
    IncentiveCIError,
    derive_measured_overrides,
    is_incentive_ci_payload,
)


class IncentiveCIAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        fixture = Path(__file__).parent / "fixtures" / "incentive_ci_sn13.json"
        cls.rows = json.loads(fixture.read_text(encoding="utf-8"))

    def test_fixture_is_a_plain_list(self) -> None:
        self.assertIsInstance(self.rows, list)
        self.assertTrue(is_incentive_ci_payload(self.rows))

    def test_accepts_plain_list_and_schema_wrapped_object(self) -> None:
        plain = derive_measured_overrides(self.rows)
        wrapped = derive_measured_overrides(
            {"schema": "incentive-ci/run-v1", "rows": self.rows}
        )
        self.assertEqual(plain.overrides, wrapped.overrides)
        self.assertEqual(wrapped.schema, "incentive-ci/run-v1")
        self.assertTrue(is_incentive_ci_payload({"rows": self.rows}))

    def test_worst_case_ratios_for_copier_and_splitter(self) -> None:
        result = derive_measured_overrides(self.rows)
        self.assertEqual(
            result.overrides,
            {
                "plagiarist": {"quality_multiplier": 0.625027295},
                "sybil": {"quality_multiplier": 0.5},
            },
        )
        selected = {item.attack: item for item in result.selected}
        self.assertEqual(selected["plagiarist"].case, "copier x3 + equal service")
        self.assertEqual(selected["sybil"].case, "sybil split x2")
        self.assertIn("inflater", result.unmapped_strategies)
        self.assertNotIn("field", result.unmapped_strategies)

    def test_splitter_quality_is_scaled_by_target_sybil_count(self) -> None:
        result = derive_measured_overrides(self.rows, attack_counts={"sybil": 8})
        self.assertEqual(result.overrides["plagiarist"], {"quality_multiplier": 0.625027295})
        self.assertEqual(result.overrides["sybil"], {"quality_multiplier": 0.125})
        selected = {item.attack: item for item in result.selected}
        sybil = selected["sybil"]
        self.assertEqual(sybil.case, "sybil split x2")
        self.assertEqual(sybil.hotkeys, 2)
        self.assertAlmostEqual(sybil.total_ratio, 1.0, places=9)
        self.assertEqual(sybil.target_count, 8)
        self.assertEqual(sybil.quality_multiplier, 0.125)

        twelve = derive_measured_overrides(self.rows, attack_counts={"sybil": 12})
        self.assertEqual(twelve.overrides["sybil"], {"quality_multiplier": 0.083333333})

    def test_unmapped_details_report_highest_ratio_and_case(self) -> None:
        result = derive_measured_overrides(self.rows)
        details = {item.strategy: item for item in result.unmapped_details}
        self.assertEqual(tuple(details), result.unmapped_strategies)
        inflater = details["inflater"]
        self.assertEqual(inflater.case, "inflater 4x, first 3 rounds")
        self.assertAlmostEqual(inflater.max_ratio, 0.925919255, places=9)
        self.assertEqual(inflater.hotkeys, 1)

    def test_invalid_rows_are_rejected(self) -> None:
        with self.assertRaises(IncentiveCIError):
            derive_measured_overrides({"rows": []})
        with self.assertRaises(IncentiveCIError):
            derive_measured_overrides([{"case": "x", "strategy": "copier"}])
        with self.assertRaises(IncentiveCIError):
            derive_measured_overrides(
                [
                    {"case": "x", "strategy": "copier", "per_hotkey": 1.0},
                    {"case": "x", "strategy": "field", "per_hotkey": 0.0},
                ]
            )
        with self.assertRaises(IncentiveCIError):
            derive_measured_overrides(
                self.rows,
                strategy_map={"copier": "not_an_attack"},
            )
        with self.assertRaises(IncentiveCIError):
            derive_measured_overrides(self.rows, attack_counts={"sybil": 0})
        with self.assertRaises(IncentiveCIError):
            derive_measured_overrides(self.rows, attack_counts={"sybil": True})

    def test_measured_loader_auto_detects_incentive_ci(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sn13-run.json"
            path.write_text(json.dumps(self.rows), encoding="utf-8")
            measured = cli._load_measured_overrides(path)
        self.assertEqual(
            measured,
            {
                "plagiarist": {"quality_multiplier": 0.625027295},
                "sybil": {"quality_multiplier": 0.5},
            },
        )

    def test_convert_cli_writes_measured_overrides(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "wrapped.json"
            out = Path(tmp) / "measured.json"
            source.write_text(
                json.dumps({"schema": "incentive-ci/run-v1", "rows": self.rows}),
                encoding="utf-8",
            )
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = cli.main(
                    ["convert-incentive-ci", "--input", str(source), "--out", str(out)]
                )
            self.assertEqual(code, 0)
            self.assertEqual(
                json.loads(out.read_text(encoding="utf-8")),
                {
                    "plagiarist": {"quality_multiplier": 0.625027295},
                    "sybil": {"quality_multiplier": 0.5},
                },
            )
            summary = json.loads(buffer.getvalue())
            self.assertEqual(summary["schema"], "incentive-ci/run-v1")
            self.assertIn("inflater", summary["unmapped_strategies"])
            unmapped = {item["strategy"]: item for item in summary["unmapped"]}
            self.assertEqual(unmapped["inflater"]["case"], "inflater 4x, first 3 rounds")
            self.assertAlmostEqual(unmapped["inflater"]["max_ratio"], 0.925919255, places=9)

    def test_convert_cli_sybil_count_scales_splitter(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "run.json"
            out = Path(tmp) / "measured.json"
            source.write_text(json.dumps(self.rows), encoding="utf-8")
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = cli.main(
                    [
                        "convert-incentive-ci",
                        "--input",
                        str(source),
                        "--out",
                        str(out),
                        "--sybil-count",
                        "8",
                    ]
                )
            self.assertEqual(code, 0)
            overrides = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(overrides["sybil"], {"quality_multiplier": 0.125})
            summary = json.loads(buffer.getvalue())
            selected = {item["attack"]: item for item in summary["selected"]}
            self.assertEqual(selected["sybil"]["target_count"], 8)
            self.assertEqual(selected["sybil"]["hotkeys"], 2)
            self.assertEqual(selected["sybil"]["quality_multiplier"], 0.125)

    def test_calibrate_auto_scales_sybil_to_configured_attack_count(self) -> None:
        neurons = [
            {"uid": uid, "stake": 100.0, "incentive": 0.0, "validator_permit": True}
            for uid in range(3)
        ] + [
            {"uid": uid, "stake": 1.0, "incentive": 0.1, "validator_permit": False}
            for uid in range(3, 23)
        ]
        fixture = Path(__file__).parent / "fixtures" / "incentive_ci_sn13.json"
        with tempfile.TemporaryDirectory() as tmp:
            snapshot_path = Path(tmp) / "snapshot.json"
            out_path = Path(tmp) / "calibrated.json"
            snapshot_path.write_text(
                json.dumps({"netuid": 88, "block": 1, "neurons": neurons}),
                encoding="utf-8",
            )
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = cli.main(
                    [
                        "calibrate",
                        "--snapshot",
                        str(snapshot_path),
                        "--out",
                        str(out_path),
                        "--measured",
                        str(fixture),
                    ]
                )
            self.assertEqual(code, 0, buffer.getvalue())
            config = json.loads(out_path.read_text(encoding="utf-8"))
        sybil = next(a for a in config["attacks"] if a["type"] == "sybil")
        self.assertEqual(sybil["count"], 1)
        self.assertEqual(sybil["quality_multiplier"], 1.0)
        plagiarist = next(a for a in config["attacks"] if a["type"] == "plagiarist")
        self.assertEqual(plagiarist["quality_multiplier"], 0.625027295)


if __name__ == "__main__":
    unittest.main()
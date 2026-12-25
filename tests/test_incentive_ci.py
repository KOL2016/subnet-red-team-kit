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


if __name__ == "__main__":
    unittest.main()
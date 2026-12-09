from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from redteam.config import DEFAULT_TOML, load_config
from redteam.interactions import SCENARIOS, render_markdown, run_interaction_matrix


class InteractionTests(unittest.TestCase):
    def setUp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "subnet.toml"
            path.write_text(DEFAULT_TOML, encoding="utf-8")
            self.config = load_config(path)

    def test_matrix_contains_all_scenarios(self) -> None:
        matrix = run_interaction_matrix(self.config, rounds=30, seed=7)
        keys = [row["key"] for row in matrix["scenarios"]]
        self.assertEqual(keys, [spec.key for spec in SCENARIOS])
        self.assertEqual(len(matrix["interactions"]), 2)

    def test_combined_scenarios_keep_attacker_budget_constant(self) -> None:
        matrix = run_interaction_matrix(self.config, rounds=30, seed=7)
        by_key = {row["key"]: row for row in matrix["scenarios"]}
        for key in ("sybil", "colluder", "sybil_colluder"):
            self.assertEqual(by_key[key]["attacker_count"], 12)
        for key in ("plagiarist", "spammer", "plagiarist_spammer"):
            self.assertEqual(by_key[key]["attacker_count"], 12)
        self.assertEqual(by_key["baseline"]["attacker_count"], 0)

    def test_interaction_verdicts_are_bounded(self) -> None:
        matrix = run_interaction_matrix(self.config, rounds=30, seed=7)
        for row in matrix["interactions"]:
            self.assertIn(
                row["verdict"],
                {"additive", "super-additive", "sub-additive"},
            )
            self.assertIn(row["magnitude"], {"weak", "clear"})
            self.assertLess(abs(row["delta"]), 0.05)

    def test_markdown_contains_tables_and_method(self) -> None:
        matrix = run_interaction_matrix(self.config, rounds=30, seed=7)
        markdown = render_markdown(matrix)
        self.assertIn("# Combined-Attack Interaction Lab", markdown)
        self.assertIn("| Scenario |", markdown)
        self.assertIn("| Pair |", markdown)
        self.assertIn("## Method", markdown)

    def test_matrix_is_deterministic(self) -> None:
        first = run_interaction_matrix(self.config, rounds=20, seed=11)
        second = run_interaction_matrix(self.config, rounds=20, seed=11)
        self.assertEqual(
            json.dumps(first, sort_keys=True),
            json.dumps(second, sort_keys=True),
        )


if __name__ == "__main__":
    unittest.main()

"""Cross-coldkey identical-submission scenario tests (requested by DREAM, AXIOM)."""

from __future__ import annotations

import json
import unittest
from dataclasses import replace

from redteam.coldkey import (
    render_markdown,
    run_cross_coldkey_scenario,
)
from redteam.config import AttackSpec, SubnetConfig
from redteam.models import Miner
from redteam.scoring import compute_rewards


class SubmissionCapTests(unittest.TestCase):
    def setUp(self) -> None:
        self.base = SubnetConfig(
            name="cap-unit",
            num_miners=4,
            num_validators=1,
            rounds=1,
            colluder_validator_fraction=0.0,
            weight_copier_fraction=0.0,
            submission_cap="off",
            attacks=(AttackSpec("plagiarist", 2, 1.0),),
        )

    def test_content_addressed_cap_limits_duplicate_coldkeys_to_one_share(self) -> None:
        miners = [
            Miner(
                uid=0,
                role="honest",
                quality=0.9,
                stake=0.1,
                coldkey="coldkey-0",
                submission="honest-0",
            ),
            Miner(
                uid=1,
                role="plagiarist",
                quality=0.88,
                stake=0.1,
                coldkey="coldkey-1",
                submission="honest-0",
            ),
            Miner(
                uid=2,
                role="plagiarist",
                quality=0.88,
                stake=0.1,
                coldkey="coldkey-2",
                submission="honest-0",
            ),
            Miner(
                uid=3,
                role="honest",
                quality=0.6,
                stake=0.1,
                coldkey="coldkey-3",
                submission="honest-3",
            ),
        ]
        consensus = [0.9, 0.88, 0.88, 0.6]
        gross_off, _ = compute_rewards(consensus, miners, self.base, horizon_rounds=1)
        duplicates_off = gross_off[1] + gross_off[2]
        self.assertGreater(duplicates_off, gross_off[0])
        self.assertAlmostEqual(sum(gross_off), 1.0, places=9)

        capped_cfg = replace(self.base, submission_cap="content_addressed")
        gross_cap, _ = compute_rewards(consensus, miners, capped_cfg, horizon_rounds=1)
        # The canonical member (lowest UID in the class) keeps the class share;
        # the duplicate coldkeys earn nothing.
        self.assertAlmostEqual(gross_cap[1], 0.0, places=12)
        self.assertAlmostEqual(gross_cap[2], 0.0, places=12)
        self.assertAlmostEqual(sum(gross_cap), 1.0, places=9)
        # Class total = one submission's share: same as if the duplicates did
        # not exist (0.9 / (0.9 + 0.6) = 0.6).
        self.assertAlmostEqual(gross_cap[0], 0.6, places=9)
        self.assertAlmostEqual(gross_cap[3], 0.4, places=9)

    def test_cap_skips_zero_score_members_when_choosing_canonical(self) -> None:
        """The cap must not pay a zero-score member just because it has the lowest UID."""
        miners = [
            Miner(
                uid=0,
                role="honest",
                quality=0.0,
                stake=0.1,
                coldkey="coldkey-0",
                submission="same",
            ),
            Miner(
                uid=1,
                role="plagiarist",
                quality=0.35,
                stake=0.1,
                coldkey="coldkey-1",
                submission="same",
            ),
            Miner(
                uid=2,
                role="plagiarist",
                quality=0.35,
                stake=0.1,
                coldkey="coldkey-2",
                submission="same",
            ),
            Miner(
                uid=3,
                role="honest",
                quality=0.30,
                stake=0.1,
                coldkey="coldkey-3",
                submission="other",
            ),
        ]
        cfg = replace(self.base, attacks=(), submission_cap="content_addressed")
        gross, _ = compute_rewards([0.0, 0.35, 0.35, 0.30], miners, cfg, horizon_rounds=1)
        # UID 0 scored zero, so the lowest-UID positive scorer (UID 1) keeps
        # the class share instead of resurrecting UID 0.
        self.assertAlmostEqual(gross[0], 0.0, places=12)
        self.assertAlmostEqual(gross[1], 0.35 / 0.65, places=9)
        self.assertAlmostEqual(gross[2], 0.0, places=12)
        self.assertAlmostEqual(gross[3], 0.30 / 0.65, places=9)

    def test_cap_does_not_punish_unique_submissions(self) -> None:
        miners = [
            Miner(
                uid=0,
                role="honest",
                quality=0.9,
                stake=0.5,
                coldkey="coldkey-0",
                submission="honest-0",
            ),
            Miner(
                uid=1,
                role="honest",
                quality=0.5,
                stake=0.5,
                coldkey="coldkey-1",
                submission="honest-1",
            ),
        ]
        cfg = replace(self.base, attacks=(), submission_cap="content_addressed")
        gross, _ = compute_rewards([0.9, 0.5], miners, cfg, horizon_rounds=1)
        self.assertAlmostEqual(gross[0], 0.9 / 1.4, places=9)
        self.assertAlmostEqual(gross[1], 0.5 / 1.4, places=9)

    def test_cap_applies_before_payout_rule(self) -> None:
        cfg = replace(
            self.base,
            submission_cap="content_addressed",
            payout="winner_take_all",
            winner_margin=0.0,
        )
        miners = [
            Miner(
                uid=0,
                role="honest",
                quality=0.9,
                stake=0.1,
                coldkey="coldkey-0",
                submission="same",
            ),
            Miner(
                uid=1,
                role="plagiarist",
                quality=0.9,
                stake=0.1,
                coldkey="coldkey-1",
                submission="same",
            ),
            Miner(
                uid=2,
                role="honest",
                quality=0.4,
                stake=0.1,
                coldkey="coldkey-2",
                submission="other",
            ),
        ]
        gross, _ = compute_rewards([0.9, 0.9, 0.4], miners, cfg, horizon_rounds=1)
        self.assertEqual(gross, [1.0, 0.0, 0.0])


class CrossColdkeyScenarioTests(unittest.TestCase):
    def _config(self) -> SubnetConfig:
        return SubnetConfig(
            name="cross-coldkey-test",
            num_miners=24,
            num_validators=4,
            rounds=12,
            seed=11,
            colluder_validator_fraction=0.0,
            weight_copier_fraction=0.0,
        )

    def test_scenario_reports_distinct_coldkeys_same_submission_and_cap_invariant(
        self,
    ) -> None:
        scenario = run_cross_coldkey_scenario(
            self._config(), duplicates=4, rounds=12, seed=11
        )
        by_key = {row["key"]: row for row in scenario["variants"]}
        undefended = by_key["cross_coldkey_undefended"]
        capped = by_key["cross_coldkey_capped"]
        reference = by_key["single_author"]

        self.assertEqual(reference["attacker_count"], 0)
        self.assertFalse(reference["duplicate_coldkeys_distinct"])

        self.assertEqual(undefended["attacker_count"], 4)
        self.assertTrue(undefended["duplicate_coldkeys_distinct"])
        self.assertFalse(undefended["shared_coldkey_with_author"])
        self.assertTrue(undefended["identical_submission"])
        self.assertGreater(undefended["attacker_share"], 0.0)

        self.assertEqual(capped["attacker_count"], 4)
        self.assertTrue(capped["duplicate_coldkeys_distinct"])
        self.assertFalse(capped["shared_coldkey_with_author"])
        self.assertTrue(capped["identical_submission"])
        self.assertEqual(capped["attacker_share"], 0.0)

        self.assertTrue(scenario["verdict"]["invariant_holds"])

    def test_scenario_is_deterministic_and_json_serializable(self) -> None:
        first = run_cross_coldkey_scenario(
            self._config(), duplicates=4, rounds=12, seed=11
        )
        second = run_cross_coldkey_scenario(
            self._config(), duplicates=4, rounds=12, seed=11
        )
        self.assertEqual(first, second)
        text = json.dumps(first)
        self.assertIn("invariant_holds", text)

    def test_markdown_renders_variants_and_verdict(self) -> None:
        scenario = run_cross_coldkey_scenario(
            self._config(), duplicates=4, rounds=12, seed=11
        )
        text = render_markdown(scenario)
        self.assertIn("Cross-Coldkey Duplicate-Submission Scenario", text)
        self.assertIn("content_addressed", text)
        self.assertIn("Invariant holds", text)


if __name__ == "__main__":
    unittest.main()
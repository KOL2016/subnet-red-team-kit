"""Regression tests for v0.5.0 model semantics (Issue #2 gaps and Issue #4)."""

from __future__ import annotations

import random
import unittest
from dataclasses import replace

from redteam.attacks import build_miners
from redteam.config import AttackSpec, ConfigError, SubnetConfig, from_dict
from redteam.models import Miner
from redteam.scoring import (
    FlawLedger,
    compute_rewards,
    update_activity,
    update_detection,
)
from redteam.simulator import run_simulation


class PlagiaristCopyTests(unittest.TestCase):
    def test_plagiarist_copies_best_honest_quality_and_submission(self) -> None:
        config = SubnetConfig(
            name="copy-best",
            num_miners=40,
            num_validators=4,
            colluder_validator_fraction=0.0,
            weight_copier_fraction=0.0,
            attacks=(AttackSpec("plagiarist", 4, 1.0),),
        )
        miners = build_miners(config, random.Random(5))
        honest = [m for m in miners if m.role == "honest"]
        best = max(honest, key=lambda m: (m.quality, -m.uid))
        plagiarists = [m for m in miners if m.role == "plagiarist"]
        self.assertEqual(len(plagiarists), 4)
        expected = min(1.0, best.quality * 0.98 * 1.0)
        for miner in plagiarists:
            self.assertAlmostEqual(miner.quality, expected, places=9)
            self.assertEqual(miner.submission, best.submission)
            self.assertNotEqual(miner.coldkey, best.coldkey)

    def test_plagiarist_quality_is_worst_case_not_an_own_sample(self) -> None:
        # With one clearly dominant honest miner, every plagiarist must match it
        # (times the multiplier), not draw an independent average sample.
        low = SubnetConfig(
            name="copy-best-2",
            num_miners=30,
            num_validators=4,
            colluder_validator_fraction=0.0,
            weight_copier_fraction=0.0,
            quality_mean=0.5,
            quality_std=0.01,
            attacks=(AttackSpec("plagiarist", 6, 1.0),),
        )
        miners = build_miners(low, random.Random(11))
        best = max((m for m in miners if m.role == "honest"), key=lambda m: m.quality)
        for miner in (m for m in miners if m.role == "plagiarist"):
            self.assertAlmostEqual(
                miner.quality, min(1.0, best.quality * 0.98), places=9
            )


class ImmunitySemanticsTests(unittest.TestCase):
    def test_immunity_rounds_do_not_change_results(self) -> None:
        base = SubnetConfig(
            name="imm",
            num_miners=16,
            num_validators=2,
            rounds=30,
            seed=5,
            immunity_rounds=10,
            attacks=(AttackSpec("lazy", 4, 0.7),),
        )
        zero = replace(base, immunity_rounds=0)
        first = run_simulation(base, seed=5)
        second = run_simulation(zero, seed=5)
        self.assertEqual(
            [row.to_dict() for row in first.rounds],
            [row.to_dict() for row in second.rounds],
        )
        self.assertEqual(first.summary, second.summary)

    def test_immunity_does_not_suppress_detection(self) -> None:
        config = SubnetConfig(
            name="imm-det",
            num_miners=4,
            num_validators=1,
            immunity_rounds=50,
            detector_sensitivity=1.0,
            colluder_validator_fraction=0.0,
            weight_copier_fraction=0.0,
        )
        miner = Miner(uid=1, role="lazy", quality=0.5, stake=0.1, detectability=1.0)
        update_detection([miner], config, random.Random(0), 0)
        self.assertTrue(miner.detected)


class StrengthSemanticsTests(unittest.TestCase):
    def test_strength_raises_quality_not_detection(self) -> None:
        weak = SubnetConfig(
            name="strength",
            num_miners=32,
            num_validators=8,
            rounds=40,
            seed=3,
            attacks=(AttackSpec("lazy", 8, 0.0),),
        )
        strong = replace(weak, attacks=(AttackSpec("lazy", 8, 1.0),))
        weak_run = run_simulation(weak, seed=3)
        strong_run = run_simulation(strong, seed=3)
        self.assertGreater(
            strong_run.summary["attacker_reward_share"]["mean"],
            weak_run.summary["attacker_reward_share"]["mean"],
        )
        # Detection probability depends only on detector_sensitivity * detectability.
        self.assertEqual(
            weak_run.summary["detection_rate"]["mean"],
            strong_run.summary["detection_rate"]["mean"],
        )

    def test_strength_scales_quality_multiplier(self) -> None:
        config = SubnetConfig(
            name="strength-q",
            num_miners=20,
            num_validators=4,
            colluder_validator_fraction=0.0,
            weight_copier_fraction=0.0,
            attacks=(AttackSpec("sybil", 3, 0.0),),
        )
        miners = build_miners(config, random.Random(2))
        attackers = [m for m in miners if m.role == "sybil"]
        for miner in attackers:
            self.assertTrue(miner.detectability is not None)
        no_power = replace(config, attacks=(AttackSpec("sybil", 3, 1.0),))
        other = build_miners(no_power, random.Random(2))
        full = [m for m in other if m.role == "sybil"]
        # Strength 0 halves the attack's quality; strength 1 keeps it whole.
        for low, high in zip(attackers, full):
            self.assertAlmostEqual(high.quality, low.quality * 2.0, places=6)


class LifecycleTests(unittest.TestCase):
    def test_late_entry_attacker_earns_nothing_before_entry_round(self) -> None:
        config = SubnetConfig(
            name="late",
            num_miners=16,
            num_validators=2,
            colluder_validator_fraction=0.0,
            weight_copier_fraction=0.0,
            rounds=12,
            seed=1,
            attacks=(AttackSpec("lazy", 4, 0.7, entry_round=6),),
        )
        result = run_simulation(config, seed=1)
        for row in result.rounds[:6]:
            self.assertEqual(row.attacker_reward_share, 0.0)
        self.assertGreater(
            sum(row.attacker_reward_share for row in result.rounds[6:]), 0.0
        )

    def test_exit_round_is_an_inclusive_deadline(self) -> None:
        config = SubnetConfig(
            name="deadline",
            num_miners=16,
            num_validators=2,
            colluder_validator_fraction=0.0,
            weight_copier_fraction=0.0,
            rounds=12,
            seed=1,
            attacks=(AttackSpec("lazy", 4, 0.7, exit_round=5),),
        )
        result = run_simulation(config, seed=1)
        for row in result.rounds[6:]:
            self.assertEqual(row.attacker_reward_share, 0.0)
        self.assertTrue(
            all(m["active"] is False for m in result.miners if m["role"] == "lazy")
        )

    def test_pause_after_detection_state_machine(self) -> None:
        config = SubnetConfig(
            name="pause",
            num_miners=2,
            num_validators=1,
            colluder_validator_fraction=0.0,
            weight_copier_fraction=0.0,
            immunity_rounds=0,
            detector_sensitivity=1.0,
        )
        attackers = [
            Miner(
                uid=1,
                role="lazy",
                quality=0.5,
                stake=0.5,
                detectability=1.0,
                pause_after_detection=3,
            )
        ]
        rng = random.Random(0)
        pattern: list[tuple[bool, bool]] = []
        for round_index in range(7):
            update_activity(attackers, round_index)
            update_detection(attackers, config, rng, round_index)
            pattern.append((attackers[0].active, attackers[0].detected))
        # Detected at round 0, paused for rounds 1-3, back at round 4, detected
        # again, paused for rounds 5-6.
        self.assertEqual(
            pattern,
            [
                (True, True),
                (False, False),
                (False, False),
                (False, False),
                (True, True),
                (False, False),
                (False, False),
            ],
        )
        self.assertEqual(attackers[0].paused_until, 4 + 1 + 3)

    def test_lifecycle_config_round_trip_and_validation(self) -> None:
        raw = {
            "name": "lifecycle-roundtrip",
            "num_miners": 8,
            "num_validators": 2,
            "rounds": 10,
            "attacks": [
                {
                    "type": "lazy",
                    "count": 2,
                    "strength": 0.6,
                    "entry_round": 2,
                    "exit_round": 8,
                    "pause_after_detection": 1,
                }
            ],
        }
        config = from_dict(raw)
        attack = config.attacks[0]
        self.assertEqual(attack.entry_round, 2)
        self.assertEqual(attack.exit_round, 8)
        self.assertEqual(attack.pause_after_detection, 1)
        self.assertTrue(attack.is_stateful)
        data = config.to_dict()
        self.assertEqual(data["attacks"][0]["entry_round"], 2)
        self.assertEqual(data["attacks"][0]["exit_round"], 8)
        self.assertEqual(data["attacks"][0]["pause_after_detection"], 1)
        self.assertEqual(from_dict(data).attacks[0], attack)

        for bad in (
            {"entry_round": -1},
            {"exit_round": 1.5},
            {"pause_after_detection": True},
            {"entry_round": 5, "exit_round": 4},
        ):
            broken = {
                **raw,
                "attacks": [{**raw["attacks"][0], **bad}],
            }
            with self.subTest(bad=bad):
                with self.assertRaises(ConfigError):
                    from_dict(broken)


class PerFlawOnceTests(unittest.TestCase):
    def test_new_flaw_pays_one_winner_and_other_rounds_burn(self) -> None:
        config = SubnetConfig(
            name="flaw-once",
            num_miners=8,
            num_validators=2,
            colluder_validator_fraction=0.0,
            weight_copier_fraction=0.0,
            rounds=10,
            seed=2,
            payout="per_flaw_once",
            flaw_pool=3,
            flaw_discovery_rate=1.0,
            attacks=(AttackSpec("lazy", 1, 0.5),),
        )
        result = run_simulation(config, seed=2)
        self.assertEqual(result.summary["flaws_claimed"], 3)
        self.assertEqual(result.summary["nobody_paid_rounds"], 7)
        paid = [row for row in result.rounds if not row.nobody_paid]
        self.assertEqual(len(paid), 3)
        for row in paid:
            self.assertAlmostEqual(row.attacker_reward_share + row.honest_reward_share, 1.0)
        for row in result.rounds[3:]:
            self.assertTrue(row.nobody_paid)
            self.assertEqual(row.attacker_reward_share, 0.0)
            self.assertEqual(row.honest_reward_share, 0.0)

    def test_zero_discovery_rate_burns_every_round(self) -> None:
        config = SubnetConfig(
            name="flaw-never",
            num_miners=8,
            num_validators=2,
            colluder_validator_fraction=0.0,
            weight_copier_fraction=0.0,
            rounds=6,
            seed=4,
            payout="per_flaw_once",
            flaw_pool=3,
            flaw_discovery_rate=0.0,
            attacks=(AttackSpec("lazy", 1, 0.5),),
        )
        result = run_simulation(config, seed=4)
        self.assertEqual(result.summary["flaws_claimed"], 0)
        self.assertEqual(result.summary["payout_status"], "nobody paid")
        self.assertTrue(all(row.nobody_paid for row in result.rounds))

    def test_compute_rewards_requires_new_flaw_flag_for_per_flaw_once(self) -> None:
        config = SubnetConfig(
            name="flaw-call",
            num_miners=2,
            num_validators=1,
            colluder_validator_fraction=0.0,
            weight_copier_fraction=0.0,
            payout="per_flaw_once",
            flaw_pool=2,
            flaw_discovery_rate=1.0,
            rounds=2,
            attacks=(AttackSpec("lazy", 1, 0.5),),
        )
        miners = [
            Miner(uid=0, role="honest", quality=0.6, stake=0.5),
            Miner(uid=1, role="lazy", quality=0.3, stake=0.5, detectability=0.5),
        ]
        with self.assertRaises(ValueError):
            compute_rewards([0.7, 0.3], miners, config, horizon_rounds=2)
        paid, _ = compute_rewards(
            [0.7, 0.3], miners, config, horizon_rounds=2, new_flaw=True
        )
        self.assertEqual(paid, [1.0, 0.0])
        burned, roi = compute_rewards(
            [0.7, 0.3], miners, config, horizon_rounds=2, new_flaw=False
        )
        self.assertEqual(burned, [0.0, 0.0])
        self.assertAlmostEqual(roi, -1.0, places=9)

    def test_flaw_ledger_claims_at_most_pool(self) -> None:
        ledger = FlawLedger(pool=2)
        self.assertTrue(ledger.claim())
        self.assertTrue(ledger.claim())
        self.assertFalse(ledger.claim())
        self.assertEqual(ledger.claimed, 2)
        self.assertEqual(ledger.remaining, 0)


class PayoutConfigValidationTests(unittest.TestCase):
    def test_new_config_fields_parse_and_validate(self) -> None:
        raw = {
            "name": "v050-config",
            "num_miners": 8,
            "num_validators": 2,
            "payout": "per_flaw_once",
            "flaw_pool": 5,
            "flaw_discovery_rate": 0.5,
            "submission_cap": "content_addressed",
            "attacks": [{"type": "lazy", "count": 1}],
        }
        config = from_dict(raw)
        self.assertEqual(config.payout, "per_flaw_once")
        self.assertEqual(config.flaw_pool, 5)
        self.assertEqual(config.flaw_discovery_rate, 0.5)
        self.assertEqual(config.submission_cap, "content_addressed")
        data = config.to_dict()
        self.assertEqual(data["flaw_pool"], 5)
        self.assertEqual(data["submission_cap"], "content_addressed")

        for bad in (
            {"payout": "per_flaw"},
            {"flaw_pool": 0},
            {"flaw_pool": 1.5},
            {"flaw_pool": True},
            {"flaw_discovery_rate": 1.5},
            {"submission_cap": "coldkey"},
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(ConfigError):
                    from_dict({**raw, **bad})


if __name__ == "__main__":
    unittest.main()
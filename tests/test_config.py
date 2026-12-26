from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from redteam.config import DEFAULT_TOML, ConfigError, from_dict, load_config


class ConfigTests(unittest.TestCase):
    def test_default_toml_is_valid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "subnet.toml"
            path.write_text(DEFAULT_TOML, encoding="utf-8")
            config = load_config(path)
        self.assertEqual(config.name, "demo-subnet-a")
        self.assertEqual(config.rounds, 200)
        self.assertEqual(config.miner_attack_count, 26)

    def test_unknown_attack_is_rejected(self) -> None:
        raw = {
            "name": "bad",
            "num_miners": 8,
            "num_validators": 4,
            "attacks": [{"type": "ghost", "count": 1}],
        }
        with self.assertRaises(ConfigError):
            from_dict(raw)

    def test_attack_count_must_leave_honest_miner(self) -> None:
        raw = {
            "name": "bad",
            "num_miners": 4,
            "num_validators": 4,
            "attacks": [{"type": "lazy", "count": 4}],
        }
        with self.assertRaises(ConfigError):
            from_dict(raw)

    def test_bad_consensus_mode_is_rejected(self) -> None:
        raw = {
            "name": "bad",
            "num_miners": 8,
            "num_validators": 4,
            "consensus": "majority",
            "attacks": [{"type": "lazy", "count": 1}],
        }
        with self.assertRaises(ConfigError):
            from_dict(raw)

    def test_miner_stake_profile_must_match_population(self) -> None:
        raw = {
            "name": "bad",
            "num_miners": 8,
            "num_validators": 4,
            "miner_stakes": [1.0, 2.0],
            "attacks": [{"type": "lazy", "count": 1}],
        }
        with self.assertRaises(ConfigError):
            from_dict(raw)

    def test_bad_stake_assignment_is_rejected(self) -> None:
        raw = {
            "name": "bad",
            "num_miners": 8,
            "num_validators": 4,
            "stake_assignment": "whale",
            "attacks": [{"type": "lazy", "count": 1}],
        }
        with self.assertRaises(ConfigError):
            from_dict(raw)

    def test_attack_measured_overrides_are_parsed(self) -> None:
        raw = {
            "name": "measured",
            "num_miners": 8,
            "num_validators": 4,
            "miner_stake_weight": 0.5,
            "attacks": [
                {
                    "type": "lazy",
                    "count": 1,
                    "quality_multiplier": 0.42,
                    "detectability": 0.61,
                }
            ],
        }
        config = from_dict(raw)
        self.assertEqual(config.miner_stake_weight, 0.5)
        attack = config.attacks[0]
        self.assertEqual(attack.quality_multiplier, 0.42)
        self.assertEqual(attack.detectability, 0.61)
        self.assertTrue(attack.uses_measured_overrides)
        self.assertEqual(config.to_dict()["attacks"][0]["quality_multiplier"], 0.42)

    def test_invalid_attack_override_is_rejected(self) -> None:
        raw = {
            "name": "bad",
            "num_miners": 8,
            "num_validators": 4,
            "attacks": [
                {"type": "lazy", "count": 1, "detectability": 1.5},
            ],
        }
        with self.assertRaises(ConfigError):
            from_dict(raw)
        raw["attacks"] = [{"type": "lazy", "count": 1, "quality_multiplier": -0.1}]
        with self.assertRaises(ConfigError):
            from_dict(raw)

    def test_invalid_miner_stake_weight_is_rejected(self) -> None:
        raw = {
            "name": "bad",
            "num_miners": 8,
            "num_validators": 4,
            "miner_stake_weight": 1.5,
            "attacks": [{"type": "lazy", "count": 1}],
        }
        with self.assertRaises(ConfigError):
            from_dict(raw)

    def test_payout_and_false_positive_fields_parse(self) -> None:
        raw = {
            "name": "payout",
            "num_miners": 4,
            "num_validators": 1,
            "payout": "winner_take_all",
            "winner_margin": 0.25,
            "honest_false_positive_rate": 0.004,
            "colluder_validator_fraction": 0.0,
            "weight_copier_fraction": 0.0,
            "attacks": [{"type": "lazy", "count": 1}],
        }
        config = from_dict(raw)
        self.assertEqual(config.payout, "winner_take_all")
        self.assertEqual(config.winner_margin, 0.25)
        self.assertEqual(config.honest_false_positive_rate, 0.004)
        data = config.to_dict()
        self.assertEqual(data["payout"], "winner_take_all")
        self.assertEqual(data["winner_margin"], 0.25)
        self.assertEqual(data["honest_false_positive_rate"], 0.004)
        self.assertEqual(from_dict({"num_miners": 4, "num_validators": 4}).payout, "proportional")

    def test_invalid_payout_or_false_positive_rate_is_rejected(self) -> None:
        base = {
            "name": "bad",
            "num_miners": 4,
            "num_validators": 1,
            "colluder_validator_fraction": 0.0,
            "weight_copier_fraction": 0.0,
        }
        for override in (
            {"payout": "lottery"},
            {"winner_margin": -0.1},
            {"honest_false_positive_rate": 1.1},
            {"honest_false_positive_rate": True},
            {"num_validators": 0, "colluder_validator_fraction": 0.15},
        ):
            with self.assertRaises(ConfigError):
                from_dict({**base, **override})

    def test_non_finite_numeric_fields_are_rejected(self) -> None:
        base = {
            "name": "bad-finite",
            "num_miners": 4,
            "num_validators": 3,
            "colluder_validator_fraction": 0.0,
            "weight_copier_fraction": 0.0,
            "attacks": [{"type": "lazy", "count": 1}],
        }
        for key in (
            "stake_alpha",
            "quality_mean",
            "quality_std",
            "validator_noise",
            "detector_sensitivity",
            "registration_cost",
            "miner_stake_weight",
            "winner_margin",
            "collusion_boost",
            "honest_false_positive_rate",
        ):
            for value in (float("nan"), float("inf"), float("-inf")):
                with self.subTest(key=key, value=value):
                    with self.assertRaises(ConfigError):
                        from_dict({**base, key: value})

    def test_direct_config_validate_rejects_non_finite_value(self) -> None:
        from redteam.config import SubnetConfig

        cfg = SubnetConfig(
            name="bad-direct",
            num_miners=4,
            num_validators=1,
            colluder_validator_fraction=0.0,
            weight_copier_fraction=0.0,
            stake_alpha=float("nan"),
            attacks=(),
        )
        with self.assertRaises(ConfigError):
            cfg.validate()

    def test_tempo_must_be_positive_integer(self) -> None:
        from redteam.config import SubnetConfig

        base = {
            "name": "bad-tempo",
            "num_miners": 4,
            "num_validators": 1,
            "colluder_validator_fraction": 0.0,
            "weight_copier_fraction": 0.0,
            "attacks": [{"type": "lazy", "count": 1}],
        }
        for value in (-5, 0, 1.5, True):
            with self.subTest(value=value):
                with self.assertRaises(ConfigError):
                    from_dict({**base, "tempo": value})
                cfg = SubnetConfig(
                    name="bad-tempo",
                    num_miners=4,
                    num_validators=1,
                    tempo=value,
                    colluder_validator_fraction=0.0,
                    weight_copier_fraction=0.0,
                    attacks=(),
                )
                with self.assertRaises(ConfigError):
                    cfg.validate()

    def test_version_is_consistent_across_package_and_pyproject(self) -> None:
        import redteam
        from pathlib import Path

        pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
        text = pyproject.read_text(encoding="utf-8")
        self.assertIn(f'version = "{redteam.__version__}"', text)
        self.assertEqual(redteam.__version__, "0.4.2")


if __name__ == "__main__":
    unittest.main()

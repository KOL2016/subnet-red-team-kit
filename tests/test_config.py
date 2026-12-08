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


if __name__ == "__main__":
    unittest.main()

"""Subnet Red Team Kit: adversarial testing for Bittensor-style subnet incentives."""

from .config import ALL_ATTACK_TYPES, MINER_ATTACK_TYPES, VALIDATOR_ATTACK_TYPES, ConfigError, SubnetConfig, load_config
from .models import Miner, RoundMetrics, SimulationResult, Validator
from .simulator import run_simulation

__all__ = [
    "ALL_ATTACK_TYPES",
    "MINER_ATTACK_TYPES",
    "VALIDATOR_ATTACK_TYPES",
    "ConfigError",
    "SubnetConfig",
    "Miner",
    "Validator",
    "RoundMetrics",
    "SimulationResult",
    "run_simulation",
]

__version__ = "0.1.0"

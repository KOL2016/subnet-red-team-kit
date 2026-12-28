"""Configuration loading and validation for Subnet Red Team Kit.

The project deliberately supports TOML (Python 3.11+) and JSON so the core
simulator has no third-party runtime dependencies. That keeps the tool easy to
install on Windows, macOS, Linux, and CI.
"""

from __future__ import annotations

import json
import math
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class ConfigError(ValueError):
    """Raised when a subnet configuration is invalid."""


def _require_finite(name: str, value: Any) -> None:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(float(value))
    ):
        raise ConfigError(f"{name} must be a finite number")


MINER_ATTACK_TYPES = ("lazy", "plagiarist", "sybil", "colluder", "spammer")
VALIDATOR_ATTACK_TYPES = ("weight_copier",)
ALL_ATTACK_TYPES = MINER_ATTACK_TYPES + VALIDATOR_ATTACK_TYPES
CONSENSUS_MODES = ("weighted_median", "mean")
PAYOUT_MODES = ("proportional", "winner_take_all", "per_flaw_once")
SUBMISSION_CAP_MODES = ("off", "content_addressed")


def _optional_nonneg_int(item: dict[str, Any], key: str, attack_type: str) -> int | None:
    value = item.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ConfigError(
            f"attack {attack_type!r} {key} must be a non-negative integer or omitted"
        )
    return value


@dataclass(frozen=True)
class AttackSpec:
    type: str
    count: int
    strength: float = 0.7
    quality_multiplier: float | None = None
    detectability: float | None = None
    # Optional multi-round attacker state machine (v0.5.0): a hotkey can join
    # late (`entry_round`), leave after a deadline (`exit_round`, inclusive), and
    # sit out `pause_after_detection` rounds after each detection.
    entry_round: int | None = None
    exit_round: int | None = None
    pause_after_detection: int | None = None

    @property
    def uses_measured_overrides(self) -> bool:
        return self.quality_multiplier is not None or self.detectability is not None

    @property
    def is_stateful(self) -> bool:
        return any(
            value is not None
            for value in (self.entry_round, self.exit_round, self.pause_after_detection)
        )


@dataclass(frozen=True)
class SubnetConfig:
    name: str = "demo-subnet"
    seed: int = 42
    rounds: int = 200
    num_miners: int = 64
    num_validators: int = 16
    tempo: int = 360
    immunity_rounds: int = 10
    colluder_validator_fraction: float = 0.15
    weight_copier_fraction: float = 0.15
    stake_alpha: float = 1.6
    quality_mean: float = 0.65
    quality_std: float = 0.12
    validator_noise: float = 0.05
    detector_sensitivity: float = 0.7
    registration_cost: float = 0.002
    miner_stake_weight: float = 0.0
    payout: str = "proportional"
    winner_margin: float = 0.10
    honest_false_positive_rate: float | None = None
    miner_stakes: tuple[float, ...] = field(default_factory=tuple)
    validator_stakes: tuple[float, ...] = field(default_factory=tuple)
    stake_source: str = ""
    stake_assignment: str = "shuffle"
    consensus: str = "weighted_median"
    collusion_boost: float = 0.25
    attacks: tuple[AttackSpec, ...] = field(default_factory=tuple)
    # v0.5.0: content-addressed duplicate-submission cap ("off" by default),
    # and the per-flaw paid-once payout parameters.
    submission_cap: str = "off"
    flaw_pool: int = 8
    flaw_discovery_rate: float = 0.25

    @property
    def miner_attack_count(self) -> int:
        return sum(a.count for a in self.attacks if a.type in MINER_ATTACK_TYPES)

    @property
    def honest_miner_count(self) -> int:
        return self.num_miners - self.miner_attack_count

    @property
    def colluder_validator_count(self) -> int:
        return round(self.num_validators * self.colluder_validator_fraction)

    @property
    def weight_copier_count(self) -> int:
        return round(self.num_validators * self.weight_copier_fraction)

    @property
    def honest_validator_count(self) -> int:
        return self.num_validators - self.colluder_validator_count - self.weight_copier_count

    def validate(self) -> None:
        if not self.name.strip():
            raise ConfigError("name must not be empty")
        if self.rounds < 1:
            raise ConfigError("rounds must be >= 1")
        if self.num_miners < 2:
            raise ConfigError("num_miners must be >= 2")
        if self.num_validators < 1:
            raise ConfigError("num_validators must be >= 1")
        if (
            isinstance(self.tempo, bool)
            or not isinstance(self.tempo, int)
            or self.tempo < 1
        ):
            raise ConfigError("tempo must be a positive integer")
        for name in (
            "colluder_validator_fraction",
            "weight_copier_fraction",
            "stake_alpha",
            "quality_mean",
            "quality_std",
            "validator_noise",
            "detector_sensitivity",
            "registration_cost",
            "miner_stake_weight",
            "winner_margin",
            "collusion_boost",
        ):
            _require_finite(name, getattr(self, name))
        if self.honest_false_positive_rate is not None:
            _require_finite(
                "honest_false_positive_rate", self.honest_false_positive_rate
            )
        if not 0 <= self.colluder_validator_fraction <= 1:
            raise ConfigError("colluder_validator_fraction must be between 0 and 1")
        if not 0 <= self.weight_copier_fraction <= 1:
            raise ConfigError("weight_copier_fraction must be between 0 and 1")
        if self.colluder_validator_fraction + self.weight_copier_fraction > 1:
            raise ConfigError("colluder + weight copier fractions must be <= 1")
        if self.honest_validator_count < 1:
            raise ConfigError("at least one honest validator is required")
        if self.miner_attack_count >= self.num_miners:
            raise ConfigError("attack count must leave at least one honest miner")
        if self.consensus not in CONSENSUS_MODES:
            raise ConfigError(f"consensus must be one of {CONSENSUS_MODES}")
        if self.stake_alpha <= 1:
            raise ConfigError("stake_alpha must be > 1 for a heavy-tailed stake distribution")
        if not 0 <= self.quality_mean <= 1:
            raise ConfigError("quality_mean must be between 0 and 1")
        if self.quality_std < 0:
            raise ConfigError("quality_std must be >= 0")
        if not 0 <= self.validator_noise <= 1:
            raise ConfigError("validator_noise must be between 0 and 1")
        if not 0 <= self.detector_sensitivity <= 1:
            raise ConfigError("detector_sensitivity must be between 0 and 1")
        if self.registration_cost < 0:
            raise ConfigError("registration_cost must be >= 0")
        if not 0 <= self.miner_stake_weight <= 1:
            raise ConfigError("miner_stake_weight must be between 0 and 1")
        if self.payout not in PAYOUT_MODES:
            raise ConfigError(f"payout must be one of {PAYOUT_MODES}")
        if self.submission_cap not in SUBMISSION_CAP_MODES:
            raise ConfigError(f"submission_cap must be one of {SUBMISSION_CAP_MODES}")
        if (
            isinstance(self.flaw_pool, bool)
            or not isinstance(self.flaw_pool, int)
            or self.flaw_pool < 1
        ):
            raise ConfigError("flaw_pool must be a positive integer")
        _require_finite("flaw_discovery_rate", self.flaw_discovery_rate)
        if not 0 <= self.flaw_discovery_rate <= 1:
            raise ConfigError("flaw_discovery_rate must be between 0 and 1")
        if not math.isfinite(self.winner_margin) or self.winner_margin < 0:
            raise ConfigError("winner_margin must be a finite number >= 0")
        if self.honest_false_positive_rate is not None:
            if not 0 <= self.honest_false_positive_rate <= 1:
                raise ConfigError("honest_false_positive_rate must be between 0 and 1")
        if self.miner_stakes:
            if len(self.miner_stakes) != self.num_miners:
                raise ConfigError(
                    "miner_stakes length must match num_miners "
                    f"({len(self.miner_stakes)} != {self.num_miners})"
                )
            if any(not math.isfinite(x) or x < 0 for x in self.miner_stakes):
                raise ConfigError("miner_stakes must contain finite non-negative numbers")
            if sum(self.miner_stakes) <= 0:
                raise ConfigError("miner_stakes must sum to a positive value")
        if self.validator_stakes:
            if len(self.validator_stakes) != self.num_validators:
                raise ConfigError(
                    "validator_stakes length must match num_validators "
                    f"({len(self.validator_stakes)} != {self.num_validators})"
                )
            if any(not math.isfinite(x) or x < 0 for x in self.validator_stakes):
                raise ConfigError("validator_stakes must contain finite non-negative numbers")
            if sum(self.validator_stakes) <= 0:
                raise ConfigError("validator_stakes must sum to a positive value")
        if self.immunity_rounds < 0:
            raise ConfigError("immunity_rounds must be >= 0")
        if self.stake_assignment not in ("shuffle", "top_attackers"):
            raise ConfigError("stake_assignment must be 'shuffle' or 'top_attackers'")
        seen: set[str] = set()
        for attack in self.attacks:
            if attack.type not in MINER_ATTACK_TYPES:
                raise ConfigError(
                    f"unknown miner attack type: {attack.type!r}; "
                    f"expected one of {MINER_ATTACK_TYPES}"
                )
            if attack.type in seen:
                raise ConfigError(f"duplicate attack type: {attack.type}")
            seen.add(attack.type)
            if (
                isinstance(attack.count, bool)
                or not isinstance(attack.count, int)
                or attack.count < 1
            ):
                raise ConfigError(f"attack {attack.type!r} count must be a positive integer")
            _require_finite(f"attack {attack.type!r} strength", attack.strength)
            if not 0 <= attack.strength <= 1:
                raise ConfigError(f"attack {attack.type!r} strength must be between 0 and 1")
            if attack.quality_multiplier is not None:
                _require_finite(
                    f"attack {attack.type!r} quality_multiplier",
                    attack.quality_multiplier,
                )
                if attack.quality_multiplier < 0:
                    raise ConfigError(
                        f"attack {attack.type!r} quality_multiplier must be a finite number >= 0"
                    )
            if attack.detectability is not None:
                _require_finite(
                    f"attack {attack.type!r} detectability", attack.detectability
                )
                if not 0 <= attack.detectability <= 1:
                    raise ConfigError(
                        f"attack {attack.type!r} detectability must be between 0 and 1"
                    )
            for field_name in ("entry_round", "exit_round", "pause_after_detection"):
                value = getattr(attack, field_name)
                if value is None:
                    continue
                if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                    raise ConfigError(
                        f"attack {attack.type!r} {field_name} must be a non-negative integer or omitted"
                    )
            if (
                attack.entry_round is not None
                and attack.exit_round is not None
                and attack.exit_round < attack.entry_round
            ):
                raise ConfigError(
                    f"attack {attack.type!r} exit_round must be >= entry_round"
                )

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "name": self.name,
            "seed": self.seed,
            "rounds": self.rounds,
            "num_miners": self.num_miners,
            "num_validators": self.num_validators,
            "tempo": self.tempo,
            "immunity_rounds": self.immunity_rounds,
            "colluder_validator_fraction": self.colluder_validator_fraction,
            "weight_copier_fraction": self.weight_copier_fraction,
            "stake_alpha": self.stake_alpha,
            "quality_mean": self.quality_mean,
            "quality_std": self.quality_std,
            "validator_noise": self.validator_noise,
            "detector_sensitivity": self.detector_sensitivity,
            "registration_cost": self.registration_cost,
            "miner_stake_weight": self.miner_stake_weight,
            "payout": self.payout,
            "winner_margin": self.winner_margin,
            "honest_false_positive_rate": self.honest_false_positive_rate,
            "stake_source": self.stake_source,
            "stake_assignment": self.stake_assignment,
            "consensus": self.consensus,
            "collusion_boost": self.collusion_boost,
            "submission_cap": self.submission_cap,
            "flaw_pool": self.flaw_pool,
            "flaw_discovery_rate": self.flaw_discovery_rate,
            "attacks": [
                {
                    "type": a.type,
                    "count": a.count,
                    "strength": a.strength,
                    **(
                        {"quality_multiplier": a.quality_multiplier}
                        if a.quality_multiplier is not None
                        else {}
                    ),
                    **(
                        {"detectability": a.detectability}
                        if a.detectability is not None
                        else {}
                    ),
                    **(
                        {"entry_round": a.entry_round}
                        if a.entry_round is not None
                        else {}
                    ),
                    **(
                        {"exit_round": a.exit_round}
                        if a.exit_round is not None
                        else {}
                    ),
                    **(
                        {"pause_after_detection": a.pause_after_detection}
                        if a.pause_after_detection is not None
                        else {}
                    ),
                }
                for a in self.attacks
            ],
        }
        if self.miner_stakes:
            data["miner_stakes"] = [round(x, 12) for x in self.miner_stakes]
        if self.validator_stakes:
            data["validator_stakes"] = [round(x, 12) for x in self.validator_stakes]
        return data


def _as_float(raw: dict[str, Any], key: str, default: float) -> float:
    value = raw.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"{key} must be a number")
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ConfigError(f"{key} must be a finite number")
    return parsed


def _as_int(raw: dict[str, Any], key: str, default: int) -> int:
    value = raw.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigError(f"{key} must be an integer")
    return value


def _as_float_list(raw: dict[str, Any], key: str) -> list[float]:
    value = raw.get(key, [])
    if value is None:
        return []
    if not isinstance(value, list):
        raise ConfigError(f"{key} must be a list of numbers")
    parsed: list[float] = []
    for i, item in enumerate(value):
        if not isinstance(item, (int, float)) or isinstance(item, bool):
            raise ConfigError(f"{key}[{i}] must be a number")
        number = float(item)
        if not math.isfinite(number):
            raise ConfigError(f"{key}[{i}] must be a finite number")
        parsed.append(number)
    return parsed


def from_dict(raw: dict[str, Any]) -> SubnetConfig:
    if not isinstance(raw, dict):
        raise ConfigError("configuration root must be an object")

    attacks_raw = raw.get("attacks", [])
    if not isinstance(attacks_raw, list):
        raise ConfigError("attacks must be a list of tables")

    attacks: list[AttackSpec] = []
    for item in attacks_raw:
        if not isinstance(item, dict):
            raise ConfigError("each attack must be an object")
        attack_type = item.get("type")
        if not isinstance(attack_type, str):
            raise ConfigError("attack.type must be a string")
        count = item.get("count")
        if not isinstance(count, int):
            raise ConfigError(f"attack {attack_type!r} count must be an integer")
        strength = item.get("strength", 0.7)
        if not isinstance(strength, (int, float)) or isinstance(strength, bool):
            raise ConfigError(f"attack {attack_type!r} strength must be a number")
        quality_multiplier = item.get("quality_multiplier")
        if quality_multiplier is not None and (
            not isinstance(quality_multiplier, (int, float))
            or isinstance(quality_multiplier, bool)
        ):
            raise ConfigError(
                f"attack {attack_type!r} quality_multiplier must be a number"
            )
        detectability = item.get("detectability")
        if detectability is not None and (
            not isinstance(detectability, (int, float))
            or isinstance(detectability, bool)
        ):
            raise ConfigError(f"attack {attack_type!r} detectability must be a number")
        attacks.append(
            AttackSpec(
                attack_type,
                count,
                float(strength),
                float(quality_multiplier) if quality_multiplier is not None else None,
                float(detectability) if detectability is not None else None,
                entry_round=_optional_nonneg_int(item, "entry_round", attack_type),
                exit_round=_optional_nonneg_int(item, "exit_round", attack_type),
                pause_after_detection=_optional_nonneg_int(
                    item, "pause_after_detection", attack_type
                ),
            )
        )

    miner_stakes = _as_float_list(raw, "miner_stakes")
    validator_stakes = _as_float_list(raw, "validator_stakes")
    num_miners = _as_int(raw, "num_miners", len(miner_stakes) if miner_stakes else 64)
    num_validators = _as_int(
        raw, "num_validators", len(validator_stakes) if validator_stakes else 16
    )
    honest_fp_raw = raw.get("honest_false_positive_rate")
    if honest_fp_raw is not None and (
        isinstance(honest_fp_raw, bool)
        or not isinstance(honest_fp_raw, (int, float))
    ):
        raise ConfigError("honest_false_positive_rate must be a number or null")

    config = SubnetConfig(
        name=str(raw.get("name", "demo-subnet")),
        seed=_as_int(raw, "seed", 42),
        rounds=_as_int(raw, "rounds", 200),
        num_miners=num_miners,
        num_validators=num_validators,
        tempo=_as_int(raw, "tempo", 360),
        immunity_rounds=_as_int(raw, "immunity_rounds", 10),
        colluder_validator_fraction=_as_float(raw, "colluder_validator_fraction", 0.15),
        weight_copier_fraction=_as_float(raw, "weight_copier_fraction", 0.15),
        stake_alpha=_as_float(raw, "stake_alpha", 1.6),
        quality_mean=_as_float(raw, "quality_mean", 0.65),
        quality_std=_as_float(raw, "quality_std", 0.12),
        validator_noise=_as_float(raw, "validator_noise", 0.05),
        detector_sensitivity=_as_float(raw, "detector_sensitivity", 0.7),
        registration_cost=_as_float(raw, "registration_cost", 0.002),
        miner_stake_weight=_as_float(raw, "miner_stake_weight", 0.0),
        payout=str(raw.get("payout", "proportional")),
        winner_margin=_as_float(raw, "winner_margin", 0.10),
        honest_false_positive_rate=(
            float(honest_fp_raw) if honest_fp_raw is not None else None
        ),
        miner_stakes=tuple(miner_stakes),
        validator_stakes=tuple(validator_stakes),
        stake_source=str(raw.get("stake_source", "")),
        stake_assignment=str(raw.get("stake_assignment", "shuffle")),
        consensus=str(raw.get("consensus", "weighted_median")),
        collusion_boost=_as_float(raw, "collusion_boost", 0.25),
        attacks=tuple(attacks),
        submission_cap=str(raw.get("submission_cap", "off")),
        flaw_pool=_as_int(raw, "flaw_pool", 8),
        flaw_discovery_rate=_as_float(raw, "flaw_discovery_rate", 0.25),
    )
    config.validate()
    return config


def load_config(path: str | Path) -> SubnetConfig:
    path = Path(path)
    if not path.exists():
        raise ConfigError(f"configuration file not found: {path}")
    suffix = path.suffix.lower()
    try:
        raw_bytes = path.read_bytes()
        if suffix == ".toml":
            raw = tomllib.loads(raw_bytes.decode("utf-8"))
        elif suffix == ".json":
            raw = json.loads(raw_bytes.decode("utf-8"))
        else:
            raise ConfigError("configuration must be .toml or .json")
    except (tomllib.TOMLDecodeError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ConfigError(f"failed to parse {path}: {exc}") from exc
    return from_dict(raw)


DEFAULT_TOML = """\
# Subnet Red Team Kit — example configuration
name = "demo-subnet-a"
seed = 42
rounds = 200
num_miners = 64
num_validators = 16
tempo = 360  # snapshot metadata only; does not change round-based results
immunity_rounds = 10  # provenance metadata only; chain immunity protects against deregistration, not detection
colluder_validator_fraction = 0.15
weight_copier_fraction = 0.15
stake_alpha = 1.6
quality_mean = 0.65
quality_std = 0.12
validator_noise = 0.05
detector_sensitivity = 0.70
registration_cost = 0.002
# 0.0 = stake-neutral miner payouts (matches chain behavior for zero-stake paid miners).
# Nonzero values are an explicit opt-in stake-weighting experiment.
miner_stake_weight = 0.0
# "proportional" (default), "winner_take_all", or "per_flaw_once".
# - winner_take_all pays the top consensus UID only; exact ties go to the lower
#   UID, and a runner-up within winner_margin (relative) burns the round.
# - per_flaw_once pays the top consensus UID only when a new reward-rule flaw is
#   surfaced in that round (flaw_pool unique flaws, flaw_discovery_rate per
#   round). Any round without a new flaw burns its pool share.
payout = "proportional"
winner_margin = 0.10
# "off" (default) or "content_addressed": cap each equivalence class of
# byte-identical submissions at one submission's share (duplicate coldkeys
# cannot out-earn the original author).
submission_cap = "off"
flaw_pool = 8
flaw_discovery_rate = 0.25
# Optional explicit honest false-positive rate. When omitted, the model uses
# detector_sensitivity * 0.01.
# honest_false_positive_rate = 0.005
consensus = "weighted_median"
collusion_boost = 0.25

# Optional multi-round attacker state machine per [[attacks]] block:
# entry_round = 30          # 0-based first round the hotkey is active
# exit_round = 150          # inclusive last round (deadline / seal)
# pause_after_detection = 5 # sit out this many rounds after each detection

[[attacks]]
type = "lazy"
count = 8
strength = 0.60
# Optional measured overrides (defaults come from attacks.py):
# quality_multiplier = 0.45
# detectability = 0.55

[[attacks]]
type = "plagiarist"
count = 6
strength = 0.80

[[attacks]]
type = "sybil"
count = 12
strength = 0.70
"""

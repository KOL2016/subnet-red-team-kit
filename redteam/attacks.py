"""Population builders and adversarial miner behaviours."""

from __future__ import annotations

import math
import random

from .config import SubnetConfig
from .models import Miner, Validator


ROLE_LABELS = {
    "honest": "honest",
    "lazy": "lazy miner",
    "plagiarist": "plagiarist",
    "sybil": "sybil",
    "colluder": "colluder",
    "spammer": "spammer",
    "weight_copier": "weight copier",
}

# Default per-attack parameters. A config's [[attacks]] entry can override
# either value (e.g. with measured numbers from a scoring replay).
# Since v0.5.0 `strength` is an attack-power factor on the quality multiplier
# (0.5x..1.0x) and no longer scales detection; `detectability` alone drives the
# detection probability `detector_sensitivity * detectability`.
DETECTABILITY = {
    "lazy": 0.55,
    "plagiarist": 0.85,
    "sybil": 0.70,
    "colluder": 0.75,
    "spammer": 0.60,
}

# How much of honest quality an attacker retains before detection.
QUALITY_MULTIPLIER = {
    "lazy": 0.45,
    "plagiarist": 0.98,
    "sybil": 0.60,
    "colluder": 1.00,
    "spammer": 0.35,
}


def _clip(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def power_law_stakes(count: int, alpha: float, rng: random.Random) -> list[float]:
    """Return a normalized heavy-tailed stake distribution.

    This is not a model of on-chain stake; it is a controllable way to create
    realistic concentration so consensus tests do not assume equal stake.
    """
    if count <= 0:
        return []
    raw = [max(rng.random(), 1e-12) ** (-1.0 / alpha) for _ in range(count)]
    total = sum(raw)
    return [x / total for x in raw]


def _honest_quality(config: SubnetConfig, rng: random.Random) -> float:
    return _clip(rng.gauss(config.quality_mean, config.quality_std))


def build_miners(config: SubnetConfig, rng: random.Random) -> list[Miner]:
    miners: list[Miner] = []
    uid = 0
    stake_pool = list(config.miner_stakes) if config.miner_stakes else None
    honest_pool: list[float] | None = None
    attacker_pool: list[float] | None = None
    if stake_pool is not None:
        if config.stake_assignment == "top_attackers":
            sorted_pool = sorted(stake_pool, reverse=True)
            attacker_count = sum(attack.count for attack in config.attacks)
            attacker_pool = sorted_pool[:attacker_count]
            honest_pool = sorted_pool[attacker_count:]
            rng.shuffle(attacker_pool)
            rng.shuffle(honest_pool)
        else:
            # Preserve the observed distribution while randomizing which role
            # gets which stake. The seed makes the assignment reproducible.
            rng.shuffle(stake_pool)
            honest_pool = stake_pool[: config.honest_miner_count]
            attacker_pool = stake_pool[config.honest_miner_count :]

    honest_stakes = (
        power_law_stakes(config.honest_miner_count, config.stake_alpha, rng)
        if stake_pool is None
        else []
    )

    for i in range(config.honest_miner_count):
        miners.append(
            Miner(
                uid=uid,
                role="honest",
                quality=_honest_quality(config, rng),
                stake=honest_pool[i] if honest_pool is not None else honest_stakes[i],
                coldkey=f"coldkey-{uid}",
                submission=f"honest-{uid}",
            )
        )
        uid += 1

    # The best honest miner (highest quality, ties to the lowest UID) is the
    # copy target for plagiarists since v0.5.0.
    best_honest = max(miners, key=lambda m: (m.quality, -m.uid))

    attack_cursor = 0
    for attack in config.attacks:
        attack_stakes = (
            power_law_stakes(attack.count, config.stake_alpha, rng)
            if stake_pool is None
            else []
        )
        strength_factor = 0.5 + 0.5 * _clip(attack.strength)
        for i in range(attack.count):
            if attack.type == "plagiarist":
                # Copy the best honest miner's submission and quality; do not
                # draw an independent honest sample.
                base_quality = best_honest.quality
            else:
                base_quality = _honest_quality(config, rng)
            quality_multiplier = (
                attack.quality_multiplier
                if attack.quality_multiplier is not None
                else QUALITY_MULTIPLIER[attack.type]
            )
            detectability = (
                attack.detectability
                if attack.detectability is not None
                else DETECTABILITY[attack.type]
            )
            quality = _clip(base_quality * quality_multiplier * strength_factor)
            submission = (
                best_honest.submission
                if attack.type == "plagiarist"
                else f"{attack.type}-{uid}"
            )
            if attacker_pool is not None:
                # Real snapshot stakes already encode Sybil splitting and
                # colluder concentration. Do not apply synthetic multipliers.
                stake = attacker_pool[attack_cursor]
            else:
                stake = attack_stakes[i]
                # Sybils split stake across many identities; colluders look normal.
                if attack.type == "sybil":
                    stake *= 0.08
                elif attack.type == "colluder":
                    stake *= 1.50
            miners.append(
                Miner(
                    uid=uid,
                    role=attack.type,
                    quality=quality,
                    stake=stake,
                    strength=attack.strength,
                    group=(i % 3) if attack.type == "colluder" else None,
                    detectability=detectability,
                    quality_multiplier=quality_multiplier,
                    coldkey=f"coldkey-{uid}",
                    submission=submission,
                    entry_round=attack.entry_round if attack.entry_round is not None else 0,
                    exit_round=attack.exit_round,
                    pause_after_detection=(
                        attack.pause_after_detection
                        if attack.pause_after_detection is not None
                        else 0
                    ),
                )
            )
            uid += 1
            attack_cursor += 1

    # Re-normalize miner stake to 1 for interpretable metrics.
    total = sum(m.stake for m in miners)
    if total > 0:
        for miner in miners:
            miner.stake /= total
    return miners


def build_validators(config: SubnetConfig, rng: random.Random) -> list[Validator]:
    validators: list[Validator] = []
    uid = 0
    stake_pool = list(config.validator_stakes) if config.validator_stakes else None
    honest_pool: list[float] | None = None
    attacker_pool: list[float] | None = None
    if stake_pool is not None:
        if config.stake_assignment == "top_attackers":
            sorted_pool = sorted(stake_pool, reverse=True)
            attacker_count = config.colluder_validator_count + config.weight_copier_count
            attacker_pool = sorted_pool[:attacker_count]
            honest_pool = sorted_pool[attacker_count:]
            rng.shuffle(attacker_pool)
            rng.shuffle(honest_pool)
        else:
            rng.shuffle(stake_pool)
            honest_pool = stake_pool[: config.honest_validator_count]
            attacker_pool = stake_pool[config.honest_validator_count :]

    stakes = (
        power_law_stakes(config.num_validators, config.stake_alpha, rng)
        if stake_pool is None
        else []
    )

    for i in range(config.honest_validator_count):
        validators.append(
            Validator(
                uid=uid,
                role="honest",
                stake=honest_pool[i] if honest_pool is not None else stakes[uid],
            )
        )
        uid += 1

    attacker_cursor = 0
    for i in range(config.colluder_validator_count):
        validators.append(
            Validator(
                uid=uid,
                role="colluder",
                stake=attacker_pool[attacker_cursor]
                if attacker_pool is not None
                else stakes[uid],
                group=i % 3,
            )
        )
        uid += 1
        attacker_cursor += 1

    honest_indices = [v.uid for v in validators if v.role == "honest"]
    for _ in range(config.weight_copier_count):
        source = rng.choice(honest_indices) if honest_indices else 0
        validators.append(
            Validator(
                uid=uid,
                role="weight_copier",
                stake=attacker_pool[attacker_cursor]
                if attacker_pool is not None
                else stakes[uid],
                copied_from=source,
            )
        )
        uid += 1
        attacker_cursor += 1

    total = sum(v.stake for v in validators)
    if total > 0:
        for validator in validators:
            validator.stake /= total
    return validators


def attacker_uids(miners: list[Miner]) -> list[int]:
    return [m.uid for m in miners if m.is_attacker]


def population_stats(miners: list[Miner], validators: list[Validator]) -> dict[str, object]:
    counts: dict[str, int] = {}
    for miner in miners:
        counts[miner.role] = counts.get(miner.role, 0) + 1
    for validator in validators:
        counts[validator.role] = counts.get(validator.role, 0) + 1

    stakes = [m.stake for m in miners]
    mean_stake = sum(stakes) / len(stakes) if stakes else 0.0
    variance = sum((s - mean_stake) ** 2 for s in stakes) / len(stakes) if stakes else 0.0
    return {
        "counts": counts,
        "miner_count": len(miners),
        "validator_count": len(validators),
        "miner_stake_mean": round(mean_stake, 6),
        "miner_stake_std": round(math.sqrt(variance), 6),
        "attacker_uids": attacker_uids(miners),
    }

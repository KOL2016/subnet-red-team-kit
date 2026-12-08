"""Validator scoring, attack detection, and reward accounting."""

from __future__ import annotations

import random

from .attacks import DETECTABILITY
from .config import SubnetConfig
from .models import Miner, RoundMetrics, Validator


def _clip(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def update_detection(
    miners: list[Miner],
    config: SubnetConfig,
    rng: random.Random,
    round_index: int,
) -> None:
    """Update detected flags for this round.

    The immunity period protects new UIDs. After it expires, attackers are
    detected with a probability proportional to the configured detector
    sensitivity and the attack's detectability. Honest miners have a small
    false-positive probability.
    """
    for miner in miners:
        miner.detected = False
        if round_index < config.immunity_rounds:
            continue
        if miner.is_attacker:
            detectability = DETECTABILITY.get(miner.role, 0.5)
            probability = config.detector_sensitivity * detectability * (
                0.5 + 0.5 * miner.strength
            )
        else:
            probability = config.detector_sensitivity * 0.01
        miner.detected = rng.random() < probability


def score_round(
    miners: list[Miner],
    validators: list[Validator],
    config: SubnetConfig,
    rng: random.Random,
) -> list[list[float]]:
    """Return a validator x miner score matrix.

    Honest validators score true quality with noise. Colluders boost miners in
    their own group and penalize outsiders. Weight copiers copy an honest
    validator's row, which is the validator-side attack this tool measures.
    """
    n_validators = len(validators)
    n_miners = len(miners)
    rows: list[list[float]] = [[0.0] * n_miners for _ in range(n_validators)]
    by_uid = {validator.uid: idx for idx, validator in enumerate(validators)}

    for idx, validator in enumerate(validators):
        if validator.role == "weight_copier":
            continue
        for j, miner in enumerate(miners):
            if miner.detected:
                rows[idx][j] = 0.0
                continue
            base = miner.quality + rng.gauss(0.0, config.validator_noise)
            if validator.role == "colluder":
                if miner.group is not None and miner.group == validator.group:
                    base += config.collusion_boost
                elif miner.group is not None:
                    base -= config.collusion_boost * 0.5
            rows[idx][j] = _clip(base)

    for idx, validator in enumerate(validators):
        if validator.role != "weight_copier":
            continue
        source_idx = by_uid.get(validator.copied_from, 0)
        source_row = rows[source_idx]
        rows[idx] = [
            _clip(value + rng.gauss(0.0, config.validator_noise * 0.5))
            for value in source_row
        ]

    return rows


def compute_rewards(
    consensus: list[float],
    miners: list[Miner],
    config: SubnetConfig,
) -> tuple[list[float], float]:
    """Return gross rewards and attacker ROI.

    Gross rewards are the normalized consensus weights. Net reward subtracts a
    per-UID registration cost from attackers only; that is the simplest way to
    express the economic hurdle a Sybil must clear.
    """
    gross = [max(0.0, value) for value in consensus]
    total = sum(gross)
    if total > 0:
        gross = [value / total for value in gross]

    attackers = [m for m in miners if m.is_attacker]
    if attackers:
        total_cost = config.registration_cost * len(attackers)
        net_attacker = sum(
            max(0.0, gross[m.uid] - config.registration_cost) for m in attackers
        )
        if total_cost > 0:
            roi = net_attacker / total_cost
        else:
            roi = 1.0 if net_attacker > 0 else 0.0
    else:
        roi = 0.0
    return gross, roi


def compute_round_metrics(
    round_index: int,
    miners: list[Miner],
    consensus: list[float],
    gross_rewards: list[float],
    consensus_deviation_value: float,
    attack_roi: float,
) -> RoundMetrics:
    total_reward = sum(gross_rewards)
    if total_reward <= 0:
        total_reward = 1.0
    attackers = [m for m in miners if m.is_attacker]
    honest = [m for m in miners if not m.is_attacker]
    attacker_reward = sum(gross_rewards[m.uid] for m in attackers)
    honest_reward = sum(gross_rewards[m.uid] for m in honest)
    attacker_uid_share = len(attackers) / len(miners) if miners else 0.0
    attacked_share = attacker_reward / total_reward
    capture_ratio = attacked_share / attacker_uid_share if attacker_uid_share > 0 else 0.0

    detected_attackers = sum(1 for m in attackers if m.detected)
    detected_honest = sum(1 for m in honest if m.detected)
    detection_rate = detected_attackers / len(attackers) if attackers else 0.0
    false_positive_rate = detected_honest / len(honest) if honest else 0.0

    # Gini is computed on gross rewards, not net of registration costs.
    from .consensus import gini

    return RoundMetrics(
        round=round_index,
        attacker_reward_share=attacked_share,
        honest_reward_share=honest_reward / total_reward,
        attacker_uid_share=attacker_uid_share,
        capture_ratio=capture_ratio,
        gini=gini(gross_rewards),
        consensus_deviation=consensus_deviation_value,
        detection_rate=detection_rate,
        false_positive_rate=false_positive_rate,
        attack_roi=attack_roi,
        total_detected=detected_attackers + detected_honest,
    )

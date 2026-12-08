"""Metric aggregation and bootstrap confidence intervals."""

from __future__ import annotations

import random
from statistics import mean

from .models import RoundMetrics


SUMMARY_KEYS = (
    "attacker_reward_share",
    "honest_reward_share",
    "capture_ratio",
    "gini",
    "consensus_deviation",
    "detection_rate",
    "false_positive_rate",
    "attack_roi",
)


def _bootstrap_ci(
    values: list[float],
    rng: random.Random,
    samples: int = 800,
    confidence: float = 0.95,
) -> tuple[float, float]:
    if not values:
        return (0.0, 0.0)
    if len(values) == 1:
        return (values[0], values[0])
    estimates: list[float] = []
    n = len(values)
    for _ in range(samples):
        draw = [values[rng.randrange(n)] for _ in range(n)]
        estimates.append(mean(draw))
    estimates.sort()
    alpha = (1.0 - confidence) / 2.0
    low_idx = int(alpha * (len(estimates) - 1))
    high_idx = int((1.0 - alpha) * (len(estimates) - 1))
    return (estimates[low_idx], estimates[high_idx])


def summarize_rounds(rounds: list[RoundMetrics], seed: int = 42) -> dict[str, object]:
    rng = random.Random(seed)
    summary: dict[str, object] = {"rounds": len(rounds)}
    for key in SUMMARY_KEYS:
        values = [float(getattr(r, key)) for r in rounds]
        low, high = _bootstrap_ci(values, rng)
        summary[key] = {
            "mean": round(mean(values), 6) if values else 0.0,
            "ci95_low": round(low, 6),
            "ci95_high": round(high, 6),
        }
    return summary



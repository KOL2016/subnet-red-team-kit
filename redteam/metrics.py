"""Metric aggregation and uncertainty reporting.

Two uncertainty scopes are reported explicitly:

- single seed: a bootstrap over rounds (round-to-round noise);
- multiple seeds: a percentile range over per-seed means (cross-seed spread).

The summary uses the key names ``ci95_low`` and ``ci95_high`` in both cases;
``ci_scope`` and ``ci_method`` state which uncertainty is being shown.
"""

from __future__ import annotations

import random
from statistics import mean, pstdev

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


def _percentile(sorted_values: list[float], fraction: float) -> float:
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return sorted_values[0]
    position = (len(sorted_values) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(sorted_values) - 1)
    weight = position - lower
    return sorted_values[lower] * (1.0 - weight) + sorted_values[upper] * weight


def summarize_rounds(rounds: list[RoundMetrics], seed: int = 42) -> dict[str, object]:
    """Summarize one simulation run with round-to-round bootstrap CIs."""
    rng = random.Random(seed)
    summary: dict[str, object] = {
        "rounds": len(rounds),
        "seed_count": 1,
        "seeds": [seed],
        "ci_scope": "round-to-round",
        "ci_method": "round-to-round bootstrap (800 resamples, single seed)",
        "ci_note": "CI covers round-to-round noise for this seed, not seed-to-seed spread. Use --seeds N for cross-seed intervals.",
    }
    for key in SUMMARY_KEYS:
        values = [float(getattr(r, key)) for r in rounds]
        low, high = _bootstrap_ci(values, rng)
        summary[key] = {
            "mean": round(mean(values), 6) if values else 0.0,
            "ci95_low": round(low, 6),
            "ci95_high": round(high, 6),
        }
    return summary


def summarize_seed_means(
    seed_summaries: list[dict[str, object]],
    seed_list: list[int],
) -> dict[str, object]:
    """Aggregate per-seed summaries into a cross-seed summary.

    The interval is the empirical 2.5th-97.5th percentile of per-seed means;
    ``seed_min`` / ``seed_max`` show the full observed range.
    """
    if not seed_summaries:
        raise ValueError("seed_summaries must not be empty")
    summary: dict[str, object] = {
        "rounds": seed_summaries[0].get("rounds", 0),
        "seed_count": len(seed_list),
        "seeds": list(seed_list),
        "ci_scope": "cross-seed",
        "ci_method": "cross-seed percentile range (2.5%-97.5%) over per-seed means",
        "ci_note": "CI covers seed-to-seed spread across the listed seeds; per-round bootstrap is not used here.",
    }
    for key in SUMMARY_KEYS:
        means = [float(block[key]["mean"]) for block in seed_summaries]
        ordered = sorted(means)
        summary[key] = {
            "mean": round(mean(means), 6),
            "ci95_low": round(_percentile(ordered, 0.025), 6),
            "ci95_high": round(_percentile(ordered, 0.975), 6),
            "seed_min": round(ordered[0], 6),
            "seed_max": round(ordered[-1], 6),
            "seed_std": round(pstdev(means), 6) if len(means) > 1 else 0.0,
        }
    return summary
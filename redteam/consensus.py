"""Simplified consensus and inequality metrics.

This is intentionally a *local* model of how validator scores become miner
rewards. It borrows the key Yuma idea - stake-weighted median with excess weight
clipped - but it is not a bit-exact reimplementation of the chain.
"""

from __future__ import annotations

from typing import Sequence


def weighted_median(values: Sequence[float], weights: Sequence[float]) -> float:
    if len(values) != len(weights):
        raise ValueError("values and weights must have the same length")
    if not values:
        raise ValueError("cannot compute a median of an empty sequence")
    pairs = sorted(zip(values, weights), key=lambda p: p[0])
    total = sum(weights)
    if total <= 0:
        return pairs[len(pairs) // 2][0]
    cumulative = 0.0
    for value, weight in pairs:
        cumulative += weight
        if cumulative >= total / 2.0:
            return value
    return pairs[-1][0]


def yuma_consensus(
    score_matrix: Sequence[Sequence[float]],
    validator_stakes: Sequence[float],
) -> list[float]:
    """Aggregate validator score rows into one miner score vector.

    For each miner, take the stake-weighted median across validators. Scores
    above the median are clipped to the median (the "excess weight" penalty),
    then the clipped scores are aggregated by validator stake and normalized.
    """
    if not score_matrix:
        return []
    n_validators = len(score_matrix)
    n_miners = len(score_matrix[0])
    if len(validator_stakes) != n_validators:
        raise ValueError("validator_stakes length must match score_matrix rows")
    if any(len(row) != n_miners for row in score_matrix):
        raise ValueError("all score rows must have the same length")

    consensus: list[float] = []
    for miner_idx in range(n_miners):
        values = [float(score_matrix[v][miner_idx]) for v in range(n_validators)]
        median = weighted_median(values, validator_stakes)
        clipped = [min(value, median) for value in values]
        total_stake = sum(validator_stakes)
        if total_stake <= 0:
            aggregate = sum(clipped) / n_validators
        else:
            aggregate = sum(
                clipped[v] * validator_stakes[v] for v in range(n_validators)
            ) / total_stake
        consensus.append(max(0.0, aggregate))

    total = sum(consensus)
    if total <= 0:
        return [1.0 / n_miners] * n_miners
    return [x / total for x in consensus]


def consensus_deviation(
    score_matrix: Sequence[Sequence[float]],
    consensus: Sequence[float],
    validator_stakes: Sequence[float],
) -> float:
    """Stake-weighted mean absolute deviation between validator scores and consensus."""
    if not score_matrix:
        return 0.0
    total_stake = sum(validator_stakes)
    if total_stake <= 0:
        total_stake = len(validator_stakes)
    weighted = 0.0
    for v, row in enumerate(score_matrix):
        row_dev = sum(abs(row[j] - consensus[j]) for j in range(len(consensus))) / max(
            1, len(consensus)
        )
        weight = validator_stakes[v] if sum(validator_stakes) > 0 else 1.0
        weighted += row_dev * weight
    return weighted / total_stake


def gini(values: Sequence[float]) -> float:
    """Gini coefficient for non-negative values. 0 is equal, 1 is maximal."""
    clean = [max(0.0, float(v)) for v in values]
    if not clean:
        return 0.0
    total = sum(clean)
    if total <= 0:
        return 0.0
    sorted_values = sorted(clean)
    n = len(sorted_values)
    cumulative = 0.0
    for i, value in enumerate(sorted_values, start=1):
        cumulative += i * value
    return (2.0 * cumulative) / (n * total) - (n + 1.0) / n

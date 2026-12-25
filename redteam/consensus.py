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
    consensus_mode: str = "weighted_median",
) -> list[float]:
    """Aggregate validator score rows into one miner score vector.

    Each validator row is first normalized to sum to 1 so that a validator
    which scores on a different scale cannot outvote others. An all-zero row
    stays all zero.

    Two aggregation modes are supported:

    - ``weighted_median`` (default): Yuma-style approximation. For each miner,
      take the stake-weighted median across validators, clip scores above the
      median, then aggregate clipped scores by validator stake and normalize.
    - ``mean``: stake-weighted arithmetic mean of the normalized validator
      rows, then normalize. No median clipping is applied.

    If every normalized score is zero, the returned vector is all zeros: no
    miner is paid ("nobody paid") instead of silently splitting rewards equally.
    An unknown ``consensus_mode`` raises ``ValueError``.
    """
    if consensus_mode not in ("weighted_median", "mean"):
        raise ValueError(
            "consensus_mode must be 'weighted_median' or 'mean' "
            f"(got {consensus_mode!r})"
        )
    if not score_matrix:
        return []
    n_validators = len(score_matrix)
    n_miners = len(score_matrix[0])
    if len(validator_stakes) != n_validators:
        raise ValueError("validator_stakes length must match score_matrix rows")
    if any(len(row) != n_miners for row in score_matrix):
        raise ValueError("all score rows must have the same length")
    if any(float(stake) < 0 for stake in validator_stakes):
        raise ValueError("validator_stakes must be non-negative")

    normalized_rows: list[list[float]] = []
    for row in score_matrix:
        clean = [max(0.0, float(value)) for value in row]
        row_total = sum(clean)
        if row_total > 0:
            normalized_rows.append([value / row_total for value in clean])
        else:
            normalized_rows.append([0.0] * n_miners)

    consensus: list[float] = []
    total_stake = sum(validator_stakes)
    for miner_idx in range(n_miners):
        values = [normalized_rows[v][miner_idx] for v in range(n_validators)]
        if consensus_mode == "mean":
            if total_stake <= 0:
                aggregate = sum(values) / n_validators
            else:
                aggregate = sum(
                    values[v] * validator_stakes[v] for v in range(n_validators)
                ) / total_stake
        else:
            median = weighted_median(values, validator_stakes)
            clipped = [min(value, median) for value in values]
            if total_stake <= 0:
                aggregate = sum(clipped) / n_validators
            else:
                aggregate = sum(
                    clipped[v] * validator_stakes[v] for v in range(n_validators)
                ) / total_stake
        consensus.append(max(0.0, aggregate))

    total = sum(consensus)
    if total <= 0:
        return [0.0] * n_miners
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

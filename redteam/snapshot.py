"""Utilities for reading a metagraph snapshot.

The simulator does not need a live chain. A snapshot is enough to calibrate UID
counts, stake concentration, and the shape of consensus scores. This module
keeps that path explicit and auditable.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .consensus import gini


class SnapshotError(ValueError):
    pass


def load_snapshot(path: str | Path) -> dict[str, Any]:
    path = Path(path)
    if not path.exists():
        raise SnapshotError(f"snapshot not found: {path}")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise SnapshotError(f"failed to parse snapshot: {exc}") from exc
    if not isinstance(raw, dict):
        raise SnapshotError("snapshot root must be an object")
    neurons = raw.get("neurons")
    if not isinstance(neurons, list) or not neurons:
        raise SnapshotError("snapshot must contain a non-empty neurons list")
    for i, neuron in enumerate(neurons):
        if not isinstance(neuron, dict):
            raise SnapshotError(f"neuron {i} must be an object")
        for key in ("uid", "stake", "incentive"):
            if key not in neuron:
                raise SnapshotError(f"neuron {i} missing key {key!r}")
    return raw


def summarize_snapshot(snapshot: dict[str, Any], top_n: int = 5) -> dict[str, Any]:
    neurons = snapshot["neurons"]
    stakes = [float(n["stake"]) for n in neurons]
    incentives = [float(n["incentive"]) for n in neurons]
    top = sorted(neurons, key=lambda n: float(n["stake"]), reverse=True)[:top_n]
    return {
        "netuid": snapshot.get("netuid"),
        "block": snapshot.get("block"),
        "source": snapshot.get("source", "unknown"),
        "neuron_count": len(neurons),
        "total_stake": round(sum(stakes), 6),
        "stake_gini": round(gini(stakes), 6),
        "incentive_gini": round(gini(incentives), 6),
        "top_stake": [
            {
                "uid": n.get("uid"),
                "stake": round(float(n.get("stake", 0.0)), 6),
                "incentive": round(float(n.get("incentive", 0.0)), 6),
            }
            for n in top
        ],
    }

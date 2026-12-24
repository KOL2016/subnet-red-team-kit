#!/usr/bin/env python3
"""Export a read-only Bittensor metagraph snapshot to JSON.

This script is intentionally separate from the core simulator so the simulator
never needs a Bittensor installation or a network connection.

Usage:
    python3 scripts/export_metagraph.py --netuid 8 --network finney --out snap.json
    python3 scripts/export_metagraph.py --netuid 0 --network test --out root.json

Exit codes:
    0  snapshot exported
    1  chain query or serialization failed (clean message on stderr, no traceback)
    2  bittensor SDK is not installed or CLI arguments are invalid

Notes on Bittensor SDK 11.x balance types:
    Neuron ``total_stake`` and ``emission`` are ``Balance`` objects. Calling
    ``float(balance)`` raises ``TypeError``, and reading ``balance.alpha`` raises
    ``UnitMismatchError`` on root subnet (``netuid == 0``) where stake is TAO
    rather than alpha. ``Balance.amount`` is always the numeric amount in the
    balance's own unit (alpha for netuid > 0, TAO for netuid 0); we also fall back
    to guarded ``.alpha`` / ``.tao`` reads for older Balance-like objects.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def balance_to_float(value: Any) -> float:
    """Convert a numeric value or Bittensor Balance to float in its native unit."""
    if isinstance(value, bool):
        raise ValueError(f"boolean is not a numeric balance: {value!r}")
    if isinstance(value, (int, float)):
        number = float(value)
    else:
        number = None
        amount = getattr(value, "amount", None)
        if isinstance(amount, (int, float)) and not isinstance(amount, bool):
            number = float(amount)
        else:
            for attr in ("alpha", "tao"):
                try:
                    candidate = getattr(value, attr)
                except Exception:
                    # UnitMismatchError when asking .alpha on TAO or .tao on alpha.
                    continue
                if isinstance(candidate, (int, float)) and not isinstance(candidate, bool):
                    number = float(candidate)
                    break
            if number is None:
                rao = getattr(value, "rao", None)
                if isinstance(rao, int) and not isinstance(rao, bool):
                    number = rao / 1_000_000_000.0
        if number is None:
            text = (
                str(value)
                .replace(",", "")
                .replace("α", "")
                .replace("τ", "")
                .replace("ε", "")
                .strip()
            )
            try:
                number = float(text)
            except ValueError as exc:
                raise ValueError(f"cannot convert balance {value!r} to float") from exc
    if not math.isfinite(number):
        raise ValueError(f"balance must be finite, got {number!r}")
    return number


def as_float(value: Any) -> float:
    """Backward-compatible alias kept for callers importing ``as_float``."""
    return balance_to_float(value)


def _optional_number(neuron: Any, key: str) -> float | None:
    raw = getattr(neuron, key, None)
    if raw is None or isinstance(raw, bool):
        return None
    try:
        return balance_to_float(raw)
    except Exception:
        return None


def stake_unit_of(balance: Any, netuid: int) -> str:
    """Return 'tao' or 'alpha' describing the stake unit of an exported stake."""
    unit = getattr(balance, "unit", None)
    if unit in ("τ", "TAO", "tao"):
        return "tao"
    if unit in ("α", "alpha", "ALPHA"):
        return "alpha"
    return "tao" if int(netuid) == 0 else "alpha"


def build_snapshot(metagraph: Any, netuid: int, network: str, sdk_version: str) -> dict[str, Any]:
    """Build the JSON-serializable metagraph snapshot from a metagraph object."""
    raw_neurons = getattr(metagraph, "neurons", None)
    if not raw_neurons:
        raise ValueError(f"metagraph for netuid {netuid} returned no neurons")

    neurons: list[dict[str, Any]] = []
    units: set[str] = set()
    for neuron in raw_neurons:
        total_stake = getattr(neuron, "total_stake", None)
        if total_stake is None:
            raise ValueError(f"neuron {getattr(neuron, 'uid', '?')} has no total_stake")
        unit = stake_unit_of(total_stake, netuid)
        units.add(unit)

        item: dict[str, Any] = {
            "uid": int(neuron.uid),
            "stake": balance_to_float(total_stake),
            "incentive": float(getattr(neuron, "incentive", 0.0) or 0.0),
            "validator_permit": bool(neuron.validator_permit),
            "active": bool(neuron.active),
        }
        for key in ("trust", "rank", "consensus", "dividends", "emission"):
            value = _optional_number(neuron, key)
            if value is not None:
                item[key] = value
        if hasattr(neuron, "validator_trust"):
            value = _optional_number(neuron, "validator_trust")
            if value is not None:
                item["validator_trust"] = value
        last_update = getattr(neuron, "last_update", None)
        if last_update is not None and not isinstance(last_update, bool):
            try:
                item["last_update"] = int(last_update)
            except (TypeError, ValueError):
                pass
        neurons.append(item)

    block = metagraph.block
    block_int = int(getattr(block, "number", block)) if block is not None else None

    return {
        "schema": "subnet-red-team-kit/metagraph-v1",
        "netuid": int(getattr(metagraph, "netuid", netuid)),
        "block": block_int,
        "network": network,
        "tempo": int(getattr(metagraph, "tempo", 0) or 0),
        "source": f"bittensor-sdk {sdk_version} / {network}",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "stake_unit": units.pop() if len(units) == 1 else ("tao" if int(netuid) == 0 else "alpha"),
        "neurons": neurons,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--netuid", type=int, required=True, help="Subnet netuid (0 for root subnet)")
    parser.add_argument("--network", default="finney", help="Bittensor network name or endpoint")
    parser.add_argument("--out", required=True, help="Output JSON path")
    args = parser.parse_args(argv)

    try:
        import bittensor as bt  # type: ignore
    except ImportError:
        print(
            "error: bittensor is not installed. Run: python3 -m pip install bittensor",
            file=sys.stderr,
        )
        return 2

    try:
        subtensor = bt.Subtensor(network=args.network)
        metagraph = subtensor.subnets.metagraph(netuid=args.netuid)
        sdk_version = getattr(bt, "__version__", "unknown")
        snapshot = build_snapshot(metagraph, args.netuid, args.network, sdk_version)

        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    except Exception as exc:
        print(
            f"error: failed to export metagraph for network={args.network} "
            f"netuid={args.netuid}: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        return 1

    print(
        f"wrote {args.out} (netuid={snapshot['netuid']}, network={args.network}, "
        f"block={snapshot['block']}, neurons={len(snapshot['neurons'])}, "
        f"stake_unit={snapshot['stake_unit']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

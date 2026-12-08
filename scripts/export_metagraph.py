#!/usr/bin/env python3
"""Export a read-only Bittensor metagraph snapshot for Subnet Red Team Kit.

This script is the optional bridge to the official SDK. The core simulator
never imports ``bittensor``; only this exporter does. It reads public chain
state and writes a small JSON file with no keys, signatures, or transactions.

Usage:
    pip install bittensor
    python scripts/export_metagraph.py --netuid 8 --out examples/snapshot_subnet8.json
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export a Bittensor metagraph snapshot")
    parser.add_argument("--netuid", type=int, required=True, help="subnet netuid")
    parser.add_argument("--network", default="finney", help="Bittensor network name")
    parser.add_argument("--out", required=True, help="output JSON path")
    args = parser.parse_args(argv)

    try:
        import bittensor as bt
    except ImportError:
        print("bittensor is required for export: pip install bittensor")
        return 2

    subtensor = bt.Subtensor(network=args.network)
    metagraph = subtensor.subnets.metagraph(netuid=args.netuid)

    def as_float(value):
        # Bittensor Balance objects expose .alpha; plain numbers do not.
        return float(getattr(value, "alpha", value))

    neurons = []
    for neuron in metagraph.neurons:
        neurons.append(
            {
                "uid": int(neuron.uid),
                "stake": as_float(neuron.total_stake),
                "incentive": float(neuron.incentive),
                "validator_permit": bool(neuron.validator_permit),
                "trust": float(neuron.trust),
                "rank": float(neuron.rank),
                "consensus": float(neuron.consensus),
                "dividends": float(neuron.dividends),
                "active": bool(neuron.active),
                "last_update": int(neuron.last_update),
            }
        )

    snapshot = {
        "schema": "subnet-red-team-kit/metagraph-v1",
        "network": args.network,
        "netuid": int(metagraph.netuid),
        "block": int(metagraph.block),
        "tempo": int(getattr(metagraph, "tempo", 360) or 360),
        "exported_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "source": f"bittensor-sdk {getattr(bt, '__version__', 'unknown')} / {args.network}",
        "total_stake_alpha": sum(float(n["stake"]) for n in neurons),
        "neurons": neurons,
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"wrote {out} | netuid={snapshot['netuid']} block={snapshot['block']} "
        f"neurons={len(neurons)} validators={sum(1 for n in neurons if n['validator_permit'])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Exit non-zero when a simulation result violates subnet safety thresholds."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _mean(summary: dict, key: str) -> float:
    block = summary.get(key, {})
    if isinstance(block, dict):
        return float(block.get("mean", 0.0))
    return float(block)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CI gate for Subnet Red Team Kit results")
    parser.add_argument("result", help="path to result.json")
    parser.add_argument("--max-attacker-share", type=float, default=0.15)
    parser.add_argument("--max-capture-ratio", type=float, default=1.20)
    parser.add_argument("--min-detection-rate", type=float, default=0.50)
    parser.add_argument("--max-attack-roi", type=float, default=1.00)
    args = parser.parse_args(argv)

    path = Path(args.result)
    if not path.exists():
        print(f"result not found: {path}", file=sys.stderr)
        return 2
    data = json.loads(path.read_text(encoding="utf-8"))
    summary = data.get("summary", {})

    checks = [
        ("attacker_reward_share", _mean(summary, "attacker_reward_share"), "<=", args.max_attacker_share),
        ("capture_ratio", _mean(summary, "capture_ratio"), "<=", args.max_capture_ratio),
        ("detection_rate", _mean(summary, "detection_rate"), ">=", args.min_detection_rate),
        ("attack_roi", _mean(summary, "attack_roi"), "<=", args.max_attack_roi),
    ]

    failed = 0
    for name, value, op, threshold in checks:
        ok = value <= threshold if op == "<=" else value >= threshold
        status = "PASS" if ok else "FAIL"
        if not ok:
            failed += 1
        print(f"[{status}] {name}={value:.4f} {op} {threshold:.4f}")

    if failed:
        print(f"{failed} gate(s) failed", file=sys.stderr)
        return 1
    print("all gates passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Exit non-zero when a simulation result violates subnet safety thresholds.

Examples:
    python scripts/check_gate.py reports/ci/result.json --preset balanced
    python scripts/check_gate.py reports/ci/result.json --preset strict \
        --max-attack-roi 1.20
    python scripts/check_gate.py --list-presets
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Allow `python scripts/check_gate.py` to import the package without an
# editable install. The GitHub Action installs the package, but local users
# should not have to.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from redteam.gate import (  # noqa: E402
    DEFAULT_PRESET,
    GATE_PRESETS,
    GateThresholds,
    GateValidationError,
    evaluate_result,
    format_human,
    preset_rows,
    thresholds_from_preset,
)


def _thresholds_from_args(args: argparse.Namespace) -> tuple[GateThresholds, str | None]:
    preset_name = args.preset
    base = thresholds_from_preset(preset_name or DEFAULT_PRESET)
    overrides = {
        "max_attacker_share": args.max_attacker_share,
        "max_capture_ratio": args.max_capture_ratio,
        "min_detection_rate": args.min_detection_rate,
        "max_attack_roi": args.max_attack_roi,
    }
    merged = {**base.to_dict(), **{key: value for key, value in overrides.items() if value is not None}}
    return GateThresholds(**merged), preset_name


def _print_presets() -> None:
    print(f"{'preset':<12} {'attacker':>9} {'capture':>9} {'detection':>10} {'ROI':>7}")
    print("-" * 52)
    for name, thresholds in preset_rows():
        print(
            f"{name:<12} {thresholds.max_attacker_share:>9.2f} "
            f"{thresholds.max_capture_ratio:>9.2f} "
            f"{thresholds.min_detection_rate:>10.2f} "
            f"{thresholds.max_attack_roi:>7.2f}"
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="CI gate for Subnet Red Team Kit results",
    )
    parser.add_argument("result", nargs="?", help="path to result.json")
    parser.add_argument(
        "--preset",
        choices=sorted(GATE_PRESETS),
        default=None,
        help=f"policy preset (default: {DEFAULT_PRESET})",
    )
    parser.add_argument("--max-attacker-share", type=float, default=None)
    parser.add_argument("--max-capture-ratio", type=float, default=None)
    parser.add_argument("--min-detection-rate", type=float, default=None)
    parser.add_argument("--max-attack-roi", type=float, default=None)
    parser.add_argument(
        "--json",
        action="store_true",
        help="print the verdict as machine-readable JSON",
    )
    parser.add_argument(
        "--list-presets",
        action="store_true",
        help="print the built-in presets and exit",
    )
    args = parser.parse_args(argv)

    if args.list_presets:
        _print_presets()
        return 0
    if not args.result:
        parser.error("result is required unless --list-presets is used")

    path = Path(args.result)
    if not path.exists():
        print(f"result not found: {path}", file=sys.stderr)
        return 2
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"invalid JSON in {path}: {exc}", file=sys.stderr)
        return 2

    thresholds, preset_name = _thresholds_from_args(args)
    try:
        gate = evaluate_result(data, thresholds, preset=preset_name)
    except GateValidationError as exc:
        print(f"invalid result: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(gate, indent=2, ensure_ascii=False))
    else:
        print(format_human(gate))

    if not gate["passed"]:
        print(f"{gate['failed']} gate(s) failed", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

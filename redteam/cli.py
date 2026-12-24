"""Command-line interface for Subnet Red Team Kit."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .attacks import ROLE_LABELS
from .config import ALL_ATTACK_TYPES, DEFAULT_TOML, ConfigError, load_config
from .gate import (
    GATE_PRESETS,
    evaluate_result,
    format_human,
    thresholds_from_preset,
)
from .report import write_html, write_json
from .simulator import run_simulation
from .snapshot import (
    SnapshotError,
    calibrate_config,
    load_snapshot,
    summarize_snapshot,
)


def _print_summary(result) -> None:
    summary = result.summary
    print("")
    print(f"Subnet: {summary.get('config_name')}")
    print(f"Rounds: {summary.get('rounds')}   Miners: {summary.get('miner_count')}   Validators: {summary.get('validator_count')}")
    print(f"Attackers: {summary.get('attacker_count')}   Honest: {summary.get('honest_count')}")
    print("-" * 64)
    for key in (
        "attacker_reward_share",
        "honest_reward_share",
        "capture_ratio",
        "gini",
        "detection_rate",
        "false_positive_rate",
        "attack_roi",
    ):
        block = summary.get(key, {})
        mean = block.get("mean", 0.0)
        low = block.get("ci95_low", 0.0)
        high = block.get("ci95_high", 0.0)
        print(f"{key:24s} {mean:8.4f}   95% CI [{low:.4f}, {high:.4f}]")
    print("-" * 64)
    for role, stats in sorted(result.per_attack.items()):
        print(
            f"{role:14s} uids={int(stats['uids']):3d} "
            f"reward_share={stats['final_reward_share_of_subnet']:.2%} "
            f"detected={stats['final_detection_rate']:.2%}"
        )
    print("")


def cmd_init(args: argparse.Namespace) -> int:
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists() and not args.force:
        print(f"refusing to overwrite existing file: {out} (use --force)", file=sys.stderr)
        return 2
    out.write_text(DEFAULT_TOML, encoding="utf-8")
    print(f"wrote example config to {out}")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    try:
        config = load_config(args.config)
    except ConfigError as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 2

    try:
        result = run_simulation(config, rounds=args.rounds, seed=args.seed)
    except Exception as exc:  # noqa: BLE001 - CLI boundary
        print(f"simulation failed: {exc}", file=sys.stderr)
        return 1

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    result_dict = result.to_dict()
    gate = None
    if args.gate_preset:
        gate = evaluate_result(
            result_dict,
            thresholds_from_preset(args.gate_preset),
            preset=args.gate_preset,
        )
        result_dict["gate"] = gate
    json_path = write_json(result_dict, out_dir / "result.json")
    html_path = write_html(result_dict, out_dir / "report.html")

    if not args.quiet:
        _print_summary(result)
        if gate is not None:
            print(format_human(gate))
            print("")
        print(f"JSON: {json_path}")
        print(f"HTML: {html_path}")
    if gate is not None and not gate["passed"] and args.fail_on_gate:
        return 1
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    source = Path(args.input)
    if not source.exists():
        print(f"input not found: {source}", file=sys.stderr)
        return 2
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"invalid JSON: {exc}", file=sys.stderr)
        return 2
    gate = None
    if args.gate_preset:
        gate = evaluate_result(
            data,
            thresholds_from_preset(args.gate_preset),
            preset=args.gate_preset,
        )
        data["gate"] = gate
    out = write_html(data, args.out)
    print(f"wrote HTML report to {out}")
    if gate is not None:
        print(format_human(gate))
        if not gate["passed"] and args.fail_on_gate:
            return 1
    return 0


def cmd_list_attacks(args: argparse.Namespace) -> int:
    print("Miner attacks:")
    for attack in ALL_ATTACK_TYPES:
        if attack == "weight_copier":
            continue
        print(f"  {attack:14s} {ROLE_LABELS.get(attack, attack)}")
    print("Validator attacks:")
    print(f"  {'weight_copier':14s} {ROLE_LABELS['weight_copier']}")
    return 0


def cmd_snapshot(args: argparse.Namespace) -> int:
    try:
        snapshot = load_snapshot(args.input)
    except SnapshotError as exc:
        print(f"snapshot error: {exc}", file=sys.stderr)
        return 2
    summary = summarize_snapshot(snapshot)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


def cmd_calibrate(args: argparse.Namespace) -> int:
    try:
        snapshot = load_snapshot(args.snapshot)
        config = calibrate_config(
            snapshot,
            name=args.name,
            rounds=args.rounds,
            seed=args.seed,
            stake_assignment=args.stake_assignment,
            include_zero_stake_miners=args.include_zero_stake_miners,
            zero_stake_floor=args.zero_stake_floor,
        )
    except SnapshotError as exc:
        print(f"calibration error: {exc}", file=sys.stderr)
        return 2

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
    summary = summarize_snapshot(snapshot)
    print(
        json.dumps(
            {
                "snapshot": {
                    "netuid": summary.get("netuid"),
                    "block": summary.get("block"),
                    "miner_count": summary.get("miner_count"),
                    "validator_count": summary.get("validator_count"),
                    "stake_gini": summary.get("stake_gini"),
                    "top1_stake_share": summary.get("top1_stake_share"),
                },
                "config": str(out),
                "attackers": sum(a["count"] for a in config["attacks"]),
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="redteam",
        description="Adversarial testing and CI gate for Bittensor-style subnet incentive mechanisms.",
    )
    parser.add_argument("--version", action="version", version="subnet-red-team-kit 0.3.0")
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init", help="write an example TOML config")
    init.add_argument("--out", default="examples/subnet_a.toml")
    init.add_argument("--force", action="store_true")
    init.set_defaults(func=cmd_init)

    run = sub.add_parser("run", help="run a simulation and write JSON + HTML reports")
    run.add_argument("--config", required=True, help="path to a .toml or .json subnet config")
    run.add_argument("--out", default="reports/latest", help="output directory")
    run.add_argument("--rounds", type=int, default=None, help="override config rounds")
    run.add_argument("--seed", type=int, default=None, help="override config seed")
    run.add_argument(
        "--gate-preset",
        choices=sorted(GATE_PRESETS),
        default=None,
        help="attach a gate verdict to result.json and report.html",
    )
    run.add_argument(
        "--fail-on-gate",
        action="store_true",
        help="return exit code 1 when the attached gate fails",
    )
    run.add_argument("--quiet", action="store_true")
    run.set_defaults(func=cmd_run)

    report = sub.add_parser("report", help="render an HTML report from result.json")
    report.add_argument("--input", required=True)
    report.add_argument("--out", required=True)
    report.add_argument(
        "--gate-preset",
        choices=sorted(GATE_PRESETS),
        default=None,
        help="attach a gate verdict to the rendered report",
    )
    report.add_argument(
        "--fail-on-gate",
        action="store_true",
        help="return exit code 1 when the attached gate fails",
    )
    report.set_defaults(func=cmd_report)

    list_attacks = sub.add_parser("list-attacks", help="list supported attack types")
    list_attacks.set_defaults(func=cmd_list_attacks)

    snapshot = sub.add_parser("snapshot", help="summarize a metagraph snapshot")
    snapshot.add_argument("--input", required=True)
    snapshot.set_defaults(func=cmd_snapshot)

    calibrate = sub.add_parser(
        "calibrate",
        help="turn a metagraph snapshot into a runnable JSON config",
    )
    calibrate.add_argument("--snapshot", required=True, help="read-only metagraph JSON export")
    calibrate.add_argument("--out", default="examples/calibrated.json")
    calibrate.add_argument("--name", default=None)
    calibrate.add_argument("--rounds", type=int, default=200)
    calibrate.add_argument("--seed", type=int, default=42)
    calibrate.add_argument(
        "--stake-assignment",
        choices=("shuffle", "top_attackers"),
        default="shuffle",
        help="randomize stakes across roles or give the largest stakes to attackers",
    )
    calibrate.add_argument(
        "--include-zero-stake-miners",
        action="store_true",
        help=(
            "also include registered non-permit neurons with zero on-chain stake, "
            "assigning them --zero-stake-floor as a calibration weight (recorded in stake_source)"
        ),
    )
    calibrate.add_argument(
        "--zero-stake-floor",
        type=float,
        default=1.0,
        help="positive calibration stake weight for zero-stake miners when --include-zero-stake-miners is set",
    )
    calibrate.set_defaults(func=cmd_calibrate)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())

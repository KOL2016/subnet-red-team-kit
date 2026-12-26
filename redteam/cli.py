"""Command-line interface for Subnet Red Team Kit."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

from . import __version__
from .attacks import ROLE_LABELS
from .config import ALL_ATTACK_TYPES, DEFAULT_TOML, ConfigError, from_dict, load_config
from .incentive_ci import (
    IncentiveCIError,
    derive_measured_overrides,
    is_incentive_ci_payload,
)
from .sensitivity import render_markdown, run_sensitivity
from .gate import (
    GATE_PRESETS,
    GateValidationError,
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
    seed_count = int(summary.get("seed_count", 1))
    scope = summary.get("ci_scope", "round-to-round")
    ci_label = "round CI" if scope == "round-to-round" else "seed CI"
    print("")
    print(f"Subnet: {summary.get('config_name')}")
    print(
        f"Rounds: {summary.get('rounds')}   Miners: {summary.get('miner_count')}   "
        f"Validators: {summary.get('validator_count')}   Seeds: {seed_count}"
    )
    print(f"Attackers: {summary.get('attacker_count')}   Honest: {summary.get('honest_count')}")
    print(f"Uncertainty: {summary.get('ci_method', ci_label)}")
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
        print(f"{key:24s} {mean:8.4f}   95% {ci_label} [{low:.4f}, {high:.4f}]")
    print("-" * 64)
    per_attack_scope = (
        f"mean over {seed_count} seeds" if seed_count > 1 else "mean over all rounds"
    )
    for role, stats in sorted(result.per_attack.items()):
        mean_detection = stats.get("mean_detection_rate", stats["final_detection_rate"])
        mean_reward = stats.get(
            "mean_reward_share_of_subnet", stats["final_reward_share_of_subnet"]
        )
        print(
            f"{role:14s} uids={int(stats['uids']):3d} "
            f"reward_share={mean_reward:.2%} "
            f"detected={mean_detection:.2%} ({per_attack_scope})"
        )
    if summary.get("payout_status") == "nobody paid":
        print("Payout: nobody paid (all miner rewards are zero)")
    elif summary.get("nobody_paid_rounds", 0):
        print(f"Payout: {summary['nobody_paid_rounds']} round(s) with nobody paid")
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
        result = run_simulation(config, rounds=args.rounds, seed=args.seed, seeds=args.seeds)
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
        try:
            gate = evaluate_result(
                data,
                thresholds_from_preset(args.gate_preset),
                preset=args.gate_preset,
            )
        except GateValidationError as exc:
            print(f"invalid result: {exc}", file=sys.stderr)
            return 2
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


def _load_measured_overrides(
    path: str | Path,
    *,
    attack_counts: dict[str, int] | None = None,
) -> dict[str, dict[str, float]]:
    """Read per-attack measured overrides from a small JSON file."""
    source = Path(path)
    if not source.exists():
        raise ConfigError(f"measured parameters file not found: {source}")
    try:
        raw = json.loads(source.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ConfigError(f"failed to parse measured parameters {source}: {exc}") from exc

    if is_incentive_ci_payload(raw):
        try:
            return derive_measured_overrides(
                raw, attack_counts=attack_counts
            ).overrides
        except IncentiveCIError as exc:
            raise ConfigError(f"invalid Incentive CI JSON: {exc}") from exc

    if isinstance(raw, dict) and "attacks" in raw:
        raw = raw["attacks"]
    mapping: dict[str, dict[str, float]] = {}
    if isinstance(raw, list):
        for index, item in enumerate(raw):
            if not isinstance(item, dict) or not isinstance(item.get("type"), str):
                raise ConfigError(f"measured attacks[{index}] must have a string type")
            mapping[item["type"]] = item
    elif isinstance(raw, dict):
        for attack_type, item in raw.items():
            if not isinstance(attack_type, str) or not isinstance(item, dict):
                raise ConfigError("measured attacks must map attack type to an object")
            mapping[attack_type] = item
    else:
        raise ConfigError("measured parameters must be a JSON object or list")

    allowed = {"quality_multiplier", "detectability", "strength"}
    cleaned: dict[str, dict[str, float]] = {}
    for attack_type, values in mapping.items():
        if attack_type not in ALL_ATTACK_TYPES:
            raise ConfigError(f"unknown measured attack type: {attack_type!r}")
        cleaned_values: dict[str, float] = {}
        for key in allowed:
            if key in values and values[key] is not None:
                value = values[key]
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    raise ConfigError(
                        f"measured {attack_type}.{key} must be a number"
                    )
                cleaned_values[key] = float(value)
        if cleaned_values:
            cleaned[attack_type] = cleaned_values
    return cleaned


def _parse_strategy_map(items: list[str]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for item in items:
        if "=" not in item:
            raise ConfigError("--map entries must use STRATEGY=ATTACK")
        strategy, attack = (part.strip() for part in item.split("=", 1))
        if not strategy or not attack:
            raise ConfigError("--map entries must use STRATEGY=ATTACK")
        mapping[strategy] = attack
    return mapping


def cmd_convert_incentive_ci(args: argparse.Namespace) -> int:
    try:
        source = Path(args.input)
        raw = json.loads(source.read_text(encoding="utf-8"))
        strategy_map = _parse_strategy_map(args.map)
        attack_counts = (
            {"sybil": int(args.sybil_count)} if args.sybil_count is not None else None
        )
        result = derive_measured_overrides(
            raw, strategy_map=strategy_map, attack_counts=attack_counts
        )
    except (OSError, json.JSONDecodeError, UnicodeDecodeError, IncentiveCIError, ConfigError) as exc:
        print(f"incentive-ci conversion error: {exc}", file=sys.stderr)
        return 2

    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(result.overrides, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        summary = {
            "input": str(source),
            "schema": result.schema,
            "out": str(out),
            "overrides": result.overrides,
            "selected": [
                {
                    "attack": item.attack,
                    "strategy": item.strategy,
                    "case": item.case,
                    "ratio": round(item.ratio, 9),
                    "hotkeys": item.hotkeys,
                    "total_ratio": (
                        round(item.total_ratio, 9)
                        if item.total_ratio is not None
                        else None
                    ),
                    "target_count": item.target_count,
                    "quality_multiplier": item.quality_multiplier,
                    "per_hotkey": item.per_hotkey,
                    "field_per_hotkey": item.field_per_hotkey,
                }
                for item in result.selected
            ],
            "unmapped_strategies": list(result.unmapped_strategies),
            "unmapped": [
                {
                    "strategy": item.strategy,
                    "max_ratio": (
                        round(item.max_ratio, 9) if item.max_ratio is not None else None
                    ),
                    "case": item.case,
                    "hotkeys": item.hotkeys,
                }
                for item in result.unmapped_details
            ],
        }
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        print(json.dumps(result.overrides, indent=2, sort_keys=True))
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
        attack_counts = {
            attack["type"]: int(attack["count"])
            for attack in config.get("attacks", [])
            if isinstance(attack, dict)
            and isinstance(attack.get("type"), str)
            and isinstance(attack.get("count"), int)
        }
        measured = (
            _load_measured_overrides(args.measured, attack_counts=attack_counts)
            if args.measured
            else {}
        )
        if measured:
            for attack in config.get("attacks", []):
                overrides = measured.get(attack.get("type"))
                if overrides:
                    attack.update(overrides)
            from_dict(config)
    except (SnapshotError, ConfigError) as exc:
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
                "measured_overrides": sorted(measured),
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


def cmd_sensitivity(args: argparse.Namespace) -> int:
    try:
        config = load_config(args.config)
        if args.seed is not None:
            config = replace(config, seed=args.seed)
    except ConfigError as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 2
    try:
        result = run_sensitivity(config, rounds=args.rounds, seeds=args.seeds)
    except Exception as exc:  # noqa: BLE001 - CLI boundary
        print(f"sensitivity failed: {exc}", file=sys.stderr)
        return 1

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "sensitivity.json"
    md_path = out_dir / "sensitivity.md"
    json_path.write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    md_path.write_text(render_markdown(result), encoding="utf-8")
    print(f"Sensitivity JSON: {json_path}")
    print(f"Sensitivity Markdown: {md_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="redteam",
        description="Adversarial testing and CI gate for Bittensor-style subnet incentive mechanisms.",
    )
    parser.add_argument("--version", action="version", version=f"subnet-red-team-kit {__version__}")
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
        "--seeds",
        type=int,
        default=1,
        help="run N consecutive seeds and report cross-seed intervals (default: 1)",
    )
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
    calibrate.add_argument(
        "--measured",
        default=None,
        help=(
            "optional JSON with measured per-attack overrides: "
            "{'lazy': {'quality_multiplier': 0.4, 'detectability': 0.6}}"
        ),
    )
    calibrate.set_defaults(func=cmd_calibrate)

    convert_ci = sub.add_parser(
        "convert-incentive-ci",
        help="convert Incentive CI run JSON into measured attack overrides",
    )
    convert_ci.add_argument("--input", required=True, help="Incentive CI JSON (list or wrapped rows)")
    convert_ci.add_argument("--out", default=None, help="write measured overrides JSON here")
    convert_ci.add_argument(
        "--sybil-count",
        type=int,
        default=None,
        help=(
            "number of sybil UIDs in the target config; splitter total pay is "
            "divided by this count (calibrate does this automatically)"
        ),
    )
    convert_ci.add_argument(
        "--map",
        action="append",
        default=[],
        metavar="STRATEGY=ATTACK",
        help="override or add a strategy-to-attack mapping (repeatable)",
    )
    convert_ci.set_defaults(func=cmd_convert_incentive_ci)

    sensitivity = sub.add_parser(
        "sensitivity",
        help="run one-at-a-time sensitivity sweeps and write JSON + Markdown",
    )
    sensitivity.add_argument("--config", required=True)
    sensitivity.add_argument("--out", default="reports/sensitivity")
    sensitivity.add_argument("--rounds", type=int, default=None)
    sensitivity.add_argument("--seed", type=int, default=None)
    sensitivity.add_argument(
        "--seeds",
        type=int,
        default=1,
        help="seeds per sweep point (default: 1; use 20+ for cross-seed intervals)",
    )
    sensitivity.set_defaults(func=cmd_sensitivity)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())

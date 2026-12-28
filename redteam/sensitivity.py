"""One-at-a-time sensitivity sweeps around a base subnet configuration."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from .config import AttackSpec, ConfigError, SubnetConfig
from .gate import evaluate_result, thresholds_from_preset
from .simulator import run_simulation

METRIC_KEYS = (
    "attacker_reward_share",
    "capture_ratio",
    "detection_rate",
    "attack_roi",
)


def _unique(values: list[float]) -> list[float]:
    seen: set[float] = set()
    result: list[float] = []
    for value in values:
        rounded = round(float(value), 9)
        if rounded not in seen:
            seen.add(rounded)
            result.append(rounded)
    return result


def _metric_point(
    parameter: str,
    value: float | str,
    variant: SubnetConfig,
    *,
    rounds: int | None,
    seeds: int,
) -> dict[str, Any]:
    try:
        result = run_simulation(variant, rounds=rounds, seed=variant.seed, seeds=seeds)
    except (ConfigError, ValueError) as exc:
        return {
            "parameter": parameter,
            "value": value,
            "error": str(exc),
        }
    gate = evaluate_result(
        {"summary": result.summary},
        thresholds_from_preset("balanced"),
        preset="balanced",
    )
    metrics: dict[str, float] = {}
    intervals: dict[str, list[float]] = {}
    for key in METRIC_KEYS:
        block = result.summary[key]
        metrics[key] = float(block["mean"])
        intervals[key] = [float(block["ci95_low"]), float(block["ci95_high"])]
    return {
        "parameter": parameter,
        "value": value,
        "metrics": metrics,
        "ci95": intervals,
        "gate_balanced_passed": bool(gate["passed"]),
        "gate_failed": int(gate["failed"]),
        "ci_scope": result.summary.get("ci_scope"),
    }


def _attacker_share_variant(config: SubnetConfig, factor: float) -> SubnetConfig:
    attacks: list[AttackSpec] = []
    for attack in config.attacks:
        count = max(1, round(attack.count * factor)) if factor > 0 else 0
        if count > 0:
            attacks.append(
                AttackSpec(
                    type=attack.type,
                    count=count,
                    strength=attack.strength,
                    quality_multiplier=attack.quality_multiplier,
                    detectability=attack.detectability,
                    entry_round=attack.entry_round,
                    exit_round=attack.exit_round,
                    pause_after_detection=attack.pause_after_detection,
                )
            )
    return replace(config, attacks=tuple(attacks))


def run_sensitivity(
    config: SubnetConfig,
    *,
    rounds: int | None = None,
    seeds: int = 1,
) -> dict[str, Any]:
    """Run registration-cost, detector, attacker-share and collusion sweeps."""
    config.validate()
    base_cost = config.registration_cost
    cost_values = _unique(
        [base_cost * factor for factor in (0.0, 0.5, 1.0, 2.0, 5.0, 10.0, 100.0)]
    )
    sensitivity_values = _unique(
        [0.0, 0.25, 0.5, config.detector_sensitivity, 0.7, 1.0]
    )
    share_factors = [0.5, 1.0, 1.5, 2.0]
    collusion_values = sorted(
        _unique(
            [
                0.0,
                0.1,
                0.2,
                config.colluder_validator_fraction,
                0.3,
                0.4,
            ]
        )
    )

    axes: list[dict[str, Any]] = []

    axes.append(
        {
            "parameter": "registration_cost",
            "description": "One-time attacker registration cost per UID (amortized over the run).",
            "points": [
                _metric_point(
                    "registration_cost",
                    value,
                    replace(config, registration_cost=value),
                    rounds=rounds,
                    seeds=seeds,
                )
                for value in cost_values
            ],
        }
    )
    axes.append(
        {
            "parameter": "detector_sensitivity",
            "description": "Base probability that a detector flags a detectable attacker.",
            "points": [
                _metric_point(
                    "detector_sensitivity",
                    value,
                    replace(config, detector_sensitivity=value),
                    rounds=rounds,
                    seeds=seeds,
                )
                for value in sensitivity_values
            ],
        }
    )
    axes.append(
        {
            "parameter": "attacker_share",
            "description": "Scale all attacker counts by this factor while keeping miner count fixed.",
            "points": [
                _metric_point(
                    "attacker_share",
                    factor,
                    _attacker_share_variant(config, factor),
                    rounds=rounds,
                    seeds=seeds,
                )
                for factor in share_factors
            ],
        }
    )
    axes.append(
        {
            "parameter": "colluder_validator_fraction",
            "description": "Share of validators that boost their aligned colluder miners.",
            "applicable": any(attack.type == "colluder" for attack in config.attacks),
            "points": [
                _metric_point(
                    "colluder_validator_fraction",
                    value,
                    replace(config, colluder_validator_fraction=value),
                    rounds=rounds,
                    seeds=seeds,
                )
                for value in collusion_values
            ],
        }
    )

    base_result = run_simulation(config, rounds=rounds, seed=config.seed, seeds=seeds)
    return {
        "config_name": config.name,
        "rounds": base_result.summary.get("rounds"),
        "seed_count": base_result.summary.get("seed_count"),
        "ci_scope": base_result.summary.get("ci_scope"),
        "base": {
            "metrics": {
                key: float(base_result.summary[key]["mean"]) for key in METRIC_KEYS
            },
            "gate_balanced_passed": evaluate_result(
                {"summary": base_result.summary},
                thresholds_from_preset("balanced"),
                preset="balanced",
            )["passed"],
        },
        "axes": axes,
    }


def render_markdown(result: dict[str, Any]) -> str:
    lines = [
        f"# Sensitivity sweep — {result.get('config_name', 'subnet')}",
        "",
        f"Rounds: {result.get('rounds')} · seeds: {result.get('seed_count')} · "
        f"CI scope: {result.get('ci_scope')}",
        "",
        "Each row changes one parameter while keeping the rest of the configuration fixed. "
        "The gate column uses the `balanced` preset.",
        "",
    ]
    base = result.get("base", {}).get("metrics", {})
    if base:
        lines.append(
            "Base: attacker share {:.2%}, capture {:.3f}x, detection {:.2%}, ROI {:.3f}x.".format(
                base.get("attacker_reward_share", 0.0),
                base.get("capture_ratio", 0.0),
                base.get("detection_rate", 0.0),
                base.get("attack_roi", 0.0),
            )
        )
        lines.append("")
    for axis in result.get("axes", []):
        points = axis.get("points", [])
        metric_rows = {
            tuple(round(point["metrics"][key], 12) for key in METRIC_KEYS)
            for point in points
            if not point.get("error") and "metrics" in point
        }
        notes = []
        if axis.get("applicable") is False:
            notes.append(
                "Inactive in the base run: no `colluder` miner is configured, "
                "so changing the colluding-validator fraction has no effect."
            )
        elif len(metric_rows) == 1 and not any(point.get("error") for point in points):
            notes.append("All rows match: this lever has no effect under the base mix.")
        lines.extend(
            [
                f"## {axis['parameter']}",
                "",
                axis.get("description", ""),
                "",
            ]
        )
        for note in notes:
            lines.extend([f"> {note}", ""])
        lines.extend(
            [
                "| Value | Attacker share | Capture | Detection | Attack ROI | Gate |",
                "|---:|---:|---:|---:|---:|:---:|",
            ]
        )
        for point in points:
            if point.get("error"):
                lines.append(
                    f"| {point['value']} | — | — | — | — | skipped: {point['error']} |"
                )
                continue
            metrics = point["metrics"]
            gate = "PASS" if point.get("gate_balanced_passed") else "FAIL"
            lines.append(
                f"| {point['value']} | {metrics['attacker_reward_share']:.2%} | "
                f"{metrics['capture_ratio']:.3f}x | {metrics['detection_rate']:.2%} | "
                f"{metrics['attack_roi']:.3f}x | {gate} |"
            )
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
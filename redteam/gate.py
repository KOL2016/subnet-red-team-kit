"""Policy presets and result evaluation for the CI gate.

The gate is intentionally small: it reads the mean metrics from a simulation
result and compares them with a named policy. Keeping the policy in one module
means the CLI, the GitHub Action, and the HTML report cannot drift apart.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Iterable


class GateValidationError(ValueError):
    """Raised when a result document is malformed for gate evaluation."""


@dataclass(frozen=True)
class GateThresholds:
    max_attacker_share: float = 0.18
    max_capture_ratio: float = 1.00
    min_detection_rate: float = 0.45
    max_attack_roi: float = 2.00

    def to_dict(self) -> dict[str, float]:
        return {
            "max_attacker_share": self.max_attacker_share,
            "max_capture_ratio": self.max_capture_ratio,
            "min_detection_rate": self.min_detection_rate,
            "max_attack_roi": self.max_attack_roi,
        }


# These are deliberately coarse policy starting points, not universal truths.
# A subnet with a small emission budget can use a strict policy; a subnet that
# is still exploring can use permissive thresholds and tighten them later.
GATE_PRESETS: dict[str, GateThresholds] = {
    "permissive": GateThresholds(
        max_attacker_share=0.25,
        max_capture_ratio=1.20,
        min_detection_rate=0.35,
        max_attack_roi=4.00,
    ),
    "balanced": GateThresholds(
        max_attacker_share=0.18,
        max_capture_ratio=1.00,
        min_detection_rate=0.45,
        max_attack_roi=2.00,
    ),
    "strict": GateThresholds(
        max_attacker_share=0.10,
        max_capture_ratio=0.80,
        min_detection_rate=0.60,
        max_attack_roi=1.00,
    ),
}

DEFAULT_PRESET = "balanced"


def _finite_number(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise GateValidationError(f"{label} must be a number")
    number = float(value)
    if not math.isfinite(number):
        raise GateValidationError(f"{label} must be finite")
    return number


def _metric(summary: dict[str, Any], key: str) -> float:
    if key not in summary:
        raise GateValidationError(f"summary is missing required metric: {key}")
    block = summary[key]
    if not isinstance(block, dict):
        raise GateValidationError(f"summary.{key} must be an object with a mean")
    if "mean" not in block:
        raise GateValidationError(f"summary.{key} is missing mean")
    value = _finite_number(block["mean"], f"summary.{key}.mean")
    if key in ("attacker_reward_share", "detection_rate"):
        if not 0.0 <= value <= 1.0:
            raise GateValidationError(f"summary.{key}.mean must be between 0 and 1")
    elif key == "capture_ratio":
        if value < 0.0:
            raise GateValidationError("summary.capture_ratio.mean must be >= 0")
    elif key == "attack_roi":
        # The model defines loss as (gross - cost) / cost, so the minimum is -1.
        if value < -1.0 - 1e-9:
            raise GateValidationError("summary.attack_roi.mean must be >= -1")
    return value


def _metric_rows(
    thresholds: GateThresholds,
) -> list[tuple[str, str, str, float, str]]:
    """Return (key, label, operator, threshold, unit) rows in display order."""
    return [
        (
            "attacker_reward_share",
            "Attacker reward share",
            "<=",
            thresholds.max_attacker_share,
            "share",
        ),
        (
            "capture_ratio",
            "Capture ratio",
            "<=",
            thresholds.max_capture_ratio,
            "ratio",
        ),
        (
            "detection_rate",
            "Detection rate",
            ">=",
            thresholds.min_detection_rate,
            "share",
        ),
        (
            "attack_roi",
            "Attack ROI",
            "<=",
            thresholds.max_attack_roi,
            "roi",
        ),
    ]


def evaluate_result(
    result: dict[str, Any],
    thresholds: GateThresholds,
    preset: str | None = None,
) -> dict[str, Any]:
    """Evaluate a simulation result and return a JSON-serializable verdict.

    Malformed or incomplete result documents raise ``GateValidationError``
    instead of defaulting missing metrics to passing zero values.
    """
    if not isinstance(result, dict):
        raise GateValidationError("result must be a JSON object")
    summary = result.get("summary")
    if not isinstance(summary, dict):
        raise GateValidationError("result.summary must be an object")

    attacker_count = summary.get("attacker_count")
    if attacker_count is not None:
        if (
            isinstance(attacker_count, bool)
            or not isinstance(attacker_count, int)
            or attacker_count < 0
        ):
            raise GateValidationError(
                "summary.attacker_count must be a non-negative integer"
            )
    no_attackers = attacker_count == 0

    metrics = {
        key: _metric(summary, key)
        for key in (
            "attacker_reward_share",
            "capture_ratio",
            "detection_rate",
            "attack_roi",
        )
    }
    attacker_share = metrics["attacker_reward_share"]
    if no_attackers and attacker_share > 1e-12:
        raise GateValidationError(
            "summary.attacker_count is 0 but attacker_reward_share is positive"
        )
    attackers_earned_nothing = attacker_share <= 1e-12

    config = result.get("config", {})
    if config is None:
        config = {}
    if not isinstance(config, dict):
        raise GateValidationError("result.config must be an object")
    free_registration = False
    if "registration_cost" in config:
        registration_cost = _finite_number(
            config["registration_cost"], "config.registration_cost"
        )
        if registration_cost < 0.0:
            raise GateValidationError("config.registration_cost must be >= 0")
        free_registration = registration_cost == 0.0
    checks: list[dict[str, Any]] = []
    for key, label, operator, threshold, unit in _metric_rows(thresholds):
        value = metrics[key]
        skip_reason = None
        if key == "detection_rate":
            if no_attackers:
                skip_reason = (
                    "no attackers in this subnet; detection rate is not applicable"
                )
            elif attackers_earned_nothing:
                skip_reason = (
                    "attackers earned zero reward share; detection rate is not "
                    "a failure condition"
                )
        elif key == "attack_roi" and free_registration:
            skip_reason = (
                "registration_cost is zero; attack ROI is undefined, so the "
                "ROI threshold is not applicable"
            )
        skipped = skip_reason is not None
        passed = True if skipped else (
            value <= threshold if operator == "<=" else value >= threshold
        )
        check = {
            "metric": key,
            "label": label,
            "value": round(value, 6),
            "operator": operator,
            "threshold": round(threshold, 6),
            "unit": unit,
            "passed": passed,
            "skipped": skipped,
        }
        if skipped:
            check["reason"] = skip_reason
        checks.append(check)

    failed = sum(
        1 for check in checks if not check["passed"] and not check["skipped"]
    )
    return {
        "preset": preset,
        "passed": failed == 0,
        "failed": failed,
        "thresholds": thresholds.to_dict(),
        "checks": checks,
    }


def thresholds_from_preset(name: str) -> GateThresholds:
    try:
        return GATE_PRESETS[name]
    except KeyError as exc:
        choices = ", ".join(sorted(GATE_PRESETS))
        raise ValueError(f"unknown gate preset {name!r}; choose one of: {choices}") from exc


def format_value(value: float, unit: str) -> str:
    if unit == "share":
        return f"{value:.2%}"
    if unit == "ratio":
        return f"{value:.3f}x"
    if unit == "roi":
        return f"{value:.3f}x"
    return f"{value:.4f}"


def format_human(gate: dict[str, Any]) -> str:
    """Render a compact, readable gate result for the terminal."""
    preset = gate.get("preset") or "custom"
    header = f"gate preset: {preset}"
    lines = [header]
    skipped = 0
    for check in gate.get("checks", []):
        if check.get("skipped"):
            skipped += 1
            reason = check.get("reason", "not applicable")
            lines.append(f"[SKIP] {check['label']}: {reason}")
            continue
        status = "PASS" if check["passed"] else "FAIL"
        lines.append(
            f"[{status}] {check['label']}: "
            f"{format_value(check['value'], check['unit'])} "
            f"{check['operator']} "
            f"{format_value(check['threshold'], check['unit'])}"
        )
    applicable = len(gate.get("checks", [])) - skipped
    if gate.get("passed"):
        lines.append("verdict: PASS - all applicable checks within policy")
    else:
        lines.append(
            f"verdict: FAIL - {gate.get('failed', 1)} of "
            f"{applicable} applicable checks outside policy"
        )
    return "\n".join(lines)


def preset_rows() -> Iterable[tuple[str, GateThresholds]]:
    for name in ("permissive", "balanced", "strict"):
        yield name, GATE_PRESETS[name]

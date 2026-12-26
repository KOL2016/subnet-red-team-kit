"""Adapter for Incentive CI JSON run output.

Incentive CI 0.4.4 writes a JSON list of rows. A future release wraps the same
rows in ``{"schema": "incentive-ci/run-v1", "rows": [...]}``. This module accepts
both forms and converts per-hotkey attacker pay to the ``quality_multiplier``
override used by Subnet Red Team Kit.

Conversion rule (from the Incentive CI JSON README): for a given test case,
divide the attacker strategy's ``per_hotkey`` by the ``field`` row's
``per_hotkey`` in the same case. The converter selects the highest ratio across
cases (a conservative stress-test assumption) for each mapped strategy.

For a splitter (mapped to ``sybil``), Incentive CI reports pay per hotkey while
the model applies one ``quality_multiplier`` to every sybil UID. The total pay
of the splitter group is ``per_hotkey_ratio * hotkeys``. When the target attack
count is known (``calibrate`` does this automatically; ``convert-incentive-ci``
accepts ``--sybil-count``), the adapter divides that total by the number of
sybil UIDs in the configuration, so the group total equals one honest miner at
most. Without a target count it keeps the historical per-hotkey ratio.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Any, Mapping

from .config import MINER_ATTACK_TYPES

DEFAULT_STRATEGY_MAP: dict[str, str] = {
    "copier": "plagiarist",
    "splitter": "sybil",
}


class IncentiveCIError(ValueError):
    """Raised when an Incentive CI JSON payload cannot be adapted."""


@dataclass(frozen=True)
class IncentiveCIOverride:
    attack: str
    strategy: str
    case: str
    ratio: float
    per_hotkey: float
    field_per_hotkey: float
    hotkeys: int | None = None
    total_ratio: float | None = None
    quality_multiplier: float | None = None
    target_count: int | None = None


@dataclass(frozen=True)
class UnmappedStrategy:
    strategy: str
    max_ratio: float | None
    case: str | None
    hotkeys: int | None


@dataclass(frozen=True)
class IncentiveCIResult:
    overrides: dict[str, dict[str, float]]
    selected: tuple[IncentiveCIOverride, ...]
    unmapped_strategies: tuple[str, ...]
    schema: str | None
    unmapped_details: tuple[UnmappedStrategy, ...] = ()


def _rows_from_payload(raw: Any) -> tuple[list[Any], str | None]:
    if isinstance(raw, list):
        return raw, None
    if isinstance(raw, dict) and "rows" in raw:
        rows = raw["rows"]
        if not isinstance(rows, list):
            raise IncentiveCIError("incentive-ci rows must be a list")
        schema = raw.get("schema")
        if schema is not None and not isinstance(schema, str):
            raise IncentiveCIError("incentive-ci schema must be a string")
        return rows, schema
    raise IncentiveCIError(
        "expected Incentive CI rows: a JSON list or an object with a 'rows' list"
    )


def _validate_rows(raw: Any) -> tuple[list[dict[str, Any]], str | None]:
    rows, schema = _rows_from_payload(raw)
    if not rows:
        raise IncentiveCIError("incentive-ci payload contains no rows")
    cleaned: list[dict[str, Any]] = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise IncentiveCIError(f"incentive-ci row[{index}] must be an object")
        case = row.get("case")
        strategy = row.get("strategy")
        per_hotkey = row.get("per_hotkey")
        if not isinstance(case, str) or not case.strip():
            raise IncentiveCIError(f"incentive-ci row[{index}].case must be a non-empty string")
        if not isinstance(strategy, str) or not strategy.strip():
            raise IncentiveCIError(
                f"incentive-ci row[{index}].strategy must be a non-empty string"
            )
        if (
            isinstance(per_hotkey, bool)
            or not isinstance(per_hotkey, (int, float))
            or not math.isfinite(float(per_hotkey))
            or float(per_hotkey) < 0
        ):
            raise IncentiveCIError(
                f"incentive-ci row[{index}].per_hotkey must be a finite number >= 0"
            )
        hotkeys = row.get("hotkeys")
        if hotkeys is not None and (
            isinstance(hotkeys, bool) or not isinstance(hotkeys, int) or hotkeys < 1
        ):
            raise IncentiveCIError(
                f"incentive-ci row[{index}].hotkeys must be a positive integer when present"
            )
        copy = dict(row)
        copy["per_hotkey"] = float(per_hotkey)
        cleaned.append(copy)
    return cleaned, schema


def is_incentive_ci_payload(raw: Any) -> bool:
    """Return True when ``raw`` looks like Incentive CI rows (list or wrapped)."""
    try:
        rows, _ = _rows_from_payload(raw)
    except IncentiveCIError:
        return False
    if not rows:
        return False
    for row in rows:
        if not isinstance(row, dict):
            return False
        if not all(key in row for key in ("case", "strategy", "per_hotkey")):
            return False
    return True


def derive_measured_overrides(
    raw: Any,
    *,
    strategy_map: Mapping[str, str] | None = None,
    attack_counts: Mapping[str, int] | None = None,
) -> IncentiveCIResult:
    """Convert Incentive CI rows into SRTK measured attack overrides."""
    rows, schema = _validate_rows(raw)
    mapping = dict(DEFAULT_STRATEGY_MAP)
    if strategy_map:
        for strategy, attack in strategy_map.items():
            if attack not in MINER_ATTACK_TYPES:
                raise IncentiveCIError(
                    f"mapped attack {attack!r} is not a miner attack; "
                    f"expected one of {MINER_ATTACK_TYPES}"
                )
            mapping[strategy] = attack

    counts: dict[str, int] = {}
    if attack_counts:
        for attack, count in attack_counts.items():
            if (
                not isinstance(attack, str)
                or isinstance(count, bool)
                or not isinstance(count, int)
                or count < 1
            ):
                raise IncentiveCIError(
                    "attack_counts must map attack names to positive integers"
                )
            counts[attack] = count

    grouped: dict[str, dict[str, dict[str, Any]]] = {}
    for row in rows:
        case_rows = grouped.setdefault(row["case"], {})
        strategy = row["strategy"]
        if strategy in case_rows:
            previous_row = case_rows[strategy]
            same_pay = previous_row["per_hotkey"] == row["per_hotkey"]
            same_hotkeys = previous_row.get("hotkeys") == row.get("hotkeys")
            if same_pay and same_hotkeys:
                continue
            raise IncentiveCIError(
                f"conflicting duplicate strategy {strategy!r} in "
                f"incentive-ci case {row['case']!r}"
            )
        case_rows[strategy] = row

    best: dict[str, IncentiveCIOverride] = {}
    unmapped_best: dict[str, UnmappedStrategy] = {}
    for case, by_strategy in grouped.items():
        field_row = by_strategy.get("field")
        field_per_hotkey = field_row["per_hotkey"] if field_row else None
        field_usable = field_per_hotkey is not None and field_per_hotkey > 0
        for strategy, row in by_strategy.items():
            if strategy in ("field", "honest"):
                continue
            hotkeys = row.get("hotkeys")
            attack = mapping.get(strategy)
            if not attack:
                if field_usable:
                    ratio: float | None = row["per_hotkey"] / field_per_hotkey
                else:
                    ratio = None
                previous_unmapped = unmapped_best.get(strategy)
                if previous_unmapped is None or (
                    ratio is not None
                    and (
                        previous_unmapped.max_ratio is None
                        or ratio > previous_unmapped.max_ratio
                    )
                ):
                    unmapped_best[strategy] = UnmappedStrategy(
                        strategy=strategy,
                        max_ratio=ratio,
                        case=case,
                        hotkeys=hotkeys,
                    )
                continue
            if field_row is None:
                raise IncentiveCIError(
                    f"incentive-ci case {case!r} has {strategy!r} but no 'field' row"
                )
            if not field_usable:
                raise IncentiveCIError(
                    f"incentive-ci case {case!r} has an invalid 'field' per_hotkey"
                )
            ratio = row["per_hotkey"] / field_per_hotkey
            total_ratio = ratio * (hotkeys if hotkeys is not None else 1)
            candidate = IncentiveCIOverride(
                attack=attack,
                strategy=strategy,
                case=case,
                ratio=ratio,
                per_hotkey=row["per_hotkey"],
                field_per_hotkey=field_per_hotkey,
                hotkeys=hotkeys,
                total_ratio=total_ratio,
            )
            previous = best.get(attack)
            score = total_ratio if attack == "sybil" else ratio
            previous_score = None
            if previous is not None:
                previous_score = (
                    (previous.total_ratio or 0.0)
                    if attack == "sybil"
                    else previous.ratio
                )
            if previous is None or previous_score is None or score > previous_score:
                best[attack] = candidate

    if not best:
        raise IncentiveCIError(
            "no Incentive CI strategies matched the attack map; "
            f"mapped strategies are {sorted(mapping)}"
        )

    overrides: dict[str, dict[str, float]] = {}
    selected: list[IncentiveCIOverride] = []
    for attack in sorted(best):
        chosen = best[attack]
        target_count: int | None = None
        if attack == "sybil" and attack in counts:
            target_count = counts[attack]
            multiplier = (chosen.total_ratio or 0.0) / target_count
        else:
            multiplier = chosen.ratio
        overrides[attack] = {"quality_multiplier": round(multiplier, 9)}
        selected.append(
            replace(
                chosen,
                quality_multiplier=round(multiplier, 9),
                target_count=target_count,
            )
        )

    details = tuple(unmapped_best[name] for name in sorted(unmapped_best))
    return IncentiveCIResult(
        overrides=overrides,
        selected=tuple(selected),
        unmapped_strategies=tuple(item.strategy for item in details),
        schema=schema,
        unmapped_details=details,
    )
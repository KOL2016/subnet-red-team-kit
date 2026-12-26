"""Read-only metagraph snapshot import, summary, and calibration.

The core simulator never connects to a chain. This module accepts a JSON export
from the Bittensor SDK (or a compatible ``btcli`` export), normalizes the
different shapes into one neuron schema, and turns a real population into a
runnable config. The only supported direction is read: no keys, no signatures,
no transactions.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any, Iterable

from .config import ConfigError, from_dict
from .consensus import gini

SNAPSHOT_SCHEMA = "subnet-red-team-kit/metagraph-v1"

DEFAULT_ATTACK_FRACTIONS: dict[str, float] = {
    "lazy": 0.05,
    "plagiarist": 0.03,
    "sybil": 0.06,
    "colluder": 0.03,
    "spammer": 0.03,
}

DEFAULT_ATTACK_STRENGTH: dict[str, float] = {
    "lazy": 0.60,
    "plagiarist": 0.80,
    "sybil": 0.70,
    "colluder": 0.75,
    "spammer": 0.60,
}


class SnapshotError(ValueError):
    pass


def _number(value: Any) -> float:
    """Parse a number from JSON, a balance object, or a display string."""
    if isinstance(value, bool):
        raise SnapshotError("expected a number, got a boolean")
    if isinstance(value, (int, float)):
        parsed = float(value)
    elif isinstance(value, dict):
        for key in ("alpha", "tao", "value", "stake", "total_stake"):
            if key in value:
                return _number(value[key])
        raise SnapshotError(f"cannot read a number from object keys {sorted(value)}")
    elif isinstance(value, str):
        cleaned = value.replace(",", "").replace("α", "").replace("τ", "").strip()
        match = re.search(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?", cleaned)
        if not match:
            raise SnapshotError(f"cannot parse number from {value!r}")
        parsed = float(match.group(0))
    else:
        raise SnapshotError(f"expected a number, got {type(value).__name__}")

    if not math.isfinite(parsed):
        raise SnapshotError("expected a finite number")
    return parsed


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y"}
    return bool(value)


def _normalize_neuron(raw: dict[str, Any], index: int) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise SnapshotError(f"neuron {index} must be an object")

    uid_raw = raw.get("uid", index)
    try:
        uid = int(uid_raw)
    except (TypeError, ValueError) as exc:
        raise SnapshotError(f"neuron {index} has invalid uid {uid_raw!r}") from exc

    stake_raw = raw.get(
        "stake",
        raw.get("total_stake", raw.get("alpha_stake", raw.get("total_stake_alpha", 0.0))),
    )
    stake = _number(stake_raw)
    incentive = _number(raw.get("incentive", raw.get("incentives", 0.0)))

    if "validator_permit" in raw:
        validator_permit = _as_bool(raw["validator_permit"])
    elif "validator_trust" in raw:
        validator_permit = _number(raw["validator_trust"]) > 0
    elif "dividends" in raw:
        validator_permit = _number(raw["dividends"]) > 0
    else:
        validator_permit = False

    neuron: dict[str, Any] = {
        "uid": uid,
        "stake": stake,
        "incentive": incentive,
        "validator_permit": validator_permit,
        "active": _as_bool(raw.get("active", False)),
    }
    for key in ("trust", "rank", "consensus", "dividends", "emission"):
        if key in raw:
            neuron[key] = _number(raw[key])
    if "validator_trust" in raw:
        neuron["validator_trust"] = _number(raw["validator_trust"])
    if "last_update" in raw:
        try:
            neuron["last_update"] = int(raw["last_update"])
        except (TypeError, ValueError):
            pass
    return neuron


def _series(raw: dict[str, Any], keys: Iterable[str], length: int, default: Any) -> list[Any]:
    for key in keys:
        if key not in raw:
            continue
        value = raw[key]
        if isinstance(value, list):
            if len(value) < length:
                raise SnapshotError(
                    f"{key} has {len(value)} entries, expected at least {length}"
                )
            return value[:length]
        return [value] * length
    return [default] * length


def normalize_snapshot(raw: dict[str, Any]) -> dict[str, Any]:
    """Normalize a neuron-list or parallel-array metagraph export."""
    if not isinstance(raw, dict):
        raise SnapshotError("snapshot root must be an object")

    if "neurons" in raw:
        neurons_raw = raw["neurons"]
        if not isinstance(neurons_raw, list) or not neurons_raw:
            raise SnapshotError("snapshot must contain a non-empty neurons list")
        neurons = [_normalize_neuron(item, i) for i, item in enumerate(neurons_raw)]
        output = dict(raw)
    else:
        uids_raw = raw.get("uids", raw.get("uid"))
        if isinstance(uids_raw, list) and uids_raw:
            length = len(uids_raw)
            uids = uids_raw
        else:
            stake_probe = raw.get(
                "stake",
                raw.get("stakes", raw.get("total_stake", raw.get("total_stakes"))),
            )
            if not isinstance(stake_probe, list) or not stake_probe:
                raise SnapshotError(
                    "snapshot must contain a neurons list or parallel uids/stake arrays"
                )
            length = len(stake_probe)
            uids = list(range(length))

        stakes = _series(raw, ("stake", "stakes", "total_stake", "total_stakes"), length, 0.0)
        incentives = _series(raw, ("incentive", "incentives"), length, 0.0)
        permits = _series(
            raw,
            ("validator_permit", "validator_permits", "validator_permit_flags"),
            length,
            False,
        )
        active = _series(raw, ("active", "active_flags"), length, False)
        trust = _series(raw, ("trust", "trusts"), length, 0.0)
        rank = _series(raw, ("rank", "ranks"), length, 0.0)
        consensus = _series(raw, ("consensus", "consensuses"), length, 0.0)
        dividends = _series(raw, ("dividends",), length, 0.0)
        has_emission = "emission" in raw or "emissions" in raw
        emissions = _series(raw, ("emission", "emissions"), length, 0.0)

        neurons = []
        for i in range(length):
            item: dict[str, Any] = {
                "uid": uids[i],
                "stake": stakes[i],
                "incentive": incentives[i],
                "validator_permit": permits[i],
                "active": active[i],
                "trust": trust[i],
                "rank": rank[i],
                "consensus": consensus[i],
                "dividends": dividends[i],
            }
            if has_emission:
                item["emission"] = emissions[i]
            neurons.append(_normalize_neuron(item, i))
        output = {
            key: value
            for key, value in raw.items()
            if key
            not in {
                "neurons",
                "uids",
                "uid",
                "stake",
                "stakes",
                "total_stake",
                "total_stakes",
                "incentive",
                "incentives",
                "validator_permit",
                "validator_permits",
                "validator_permit_flags",
                "active",
                "active_flags",
                "trust",
                "trusts",
                "rank",
                "ranks",
                "consensus",
                "consensuses",
                "dividends",
                "emission",
                "emissions",
            }
        }

    neurons.sort(key=lambda n: n["uid"])
    output["neurons"] = neurons
    output.setdefault("schema", SNAPSHOT_SCHEMA)
    return output


def load_snapshot(path: str | Path) -> dict[str, Any]:
    path = Path(path)
    if not path.exists():
        raise SnapshotError(f"snapshot not found: {path}")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise SnapshotError(f"failed to parse snapshot: {exc}") from exc
    return normalize_snapshot(raw)


def snapshot_population(snapshot: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return nonzero-stake miners and validators from a normalized snapshot."""
    neurons = snapshot.get("neurons")
    if not isinstance(neurons, list) or not neurons:
        raise SnapshotError("snapshot has no neurons")
    miners = [
        n for n in neurons if not n.get("validator_permit") and float(n.get("stake", 0.0)) > 0
    ]
    validators = [
        n for n in neurons if n.get("validator_permit") and float(n.get("stake", 0.0)) > 0
    ]
    return miners, validators


def _top_share(values: list[float], k: int) -> float:
    if not values:
        return 0.0
    total = sum(values)
    if total <= 0:
        return 0.0
    return sum(sorted(values, reverse=True)[:k]) / total


def summarize_snapshot(snapshot: dict[str, Any], top_n: int = 5) -> dict[str, Any]:
    neurons = snapshot["neurons"]
    miners, validators = snapshot_population(snapshot)
    stakes = [float(n["stake"]) for n in neurons]
    incentives = [float(n["incentive"]) for n in neurons]
    emissions = [float(n.get("emission", 0.0) or 0.0) for n in neurons]
    miner_stakes = [float(n["stake"]) for n in miners]
    validator_stakes = [float(n["stake"]) for n in validators]
    total_stake = sum(stakes)
    top = sorted(neurons, key=lambda n: float(n["stake"]), reverse=True)[:top_n]

    return {
        "schema": snapshot.get("schema", SNAPSHOT_SCHEMA),
        "netuid": snapshot.get("netuid"),
        "block": snapshot.get("block"),
        "network": snapshot.get("network"),
        "tempo": snapshot.get("tempo"),
        "source": snapshot.get("source", "unknown"),
        "exported_at": snapshot.get("exported_at"),
        "neuron_count": len(neurons),
        "registered_miner_count": sum(1 for n in neurons if not n.get("validator_permit")),
        "registered_validator_count": sum(1 for n in neurons if n.get("validator_permit")),
        "miner_count": len(miners),
        "validator_count": len(validators),
        "active_count": sum(1 for n in neurons if n.get("active")),
        "nonzero_stake_count": sum(1 for x in stakes if x > 0),
        "total_stake": round(total_stake, 6),
        "validator_stake_share": (
            round(sum(validator_stakes) / total_stake, 6) if total_stake > 0 else 0.0
        ),
        "stake_gini": round(gini(stakes), 6),
        "miner_stake_gini": round(gini(miner_stakes), 6),
        "validator_stake_gini": round(gini(validator_stakes), 6),
        "incentive_gini": round(gini(incentives), 6),
        "emission_gini": round(gini(emissions), 6),
        "emission_nonzero_count": sum(1 for x in emissions if x > 0),
        "stake_unit": snapshot.get("stake_unit", "alpha"),
        "top1_stake_share": round(_top_share(stakes, 1), 6),
        "top5_stake_share": round(_top_share(stakes, 5), 6),
        "top10_stake_share": round(_top_share(stakes, 10), 6),
        "top_stake": [
            {
                "uid": n.get("uid"),
                "stake": round(float(n.get("stake", 0.0)), 6),
                "share": round(float(n.get("stake", 0.0)) / total_stake, 6)
                if total_stake > 0
                else 0.0,
                "incentive": round(float(n.get("incentive", 0.0)), 6),
                "validator_permit": bool(n.get("validator_permit")),
            }
            for n in top
        ],
    }


def _allocate_attacks(num_miners: int, fractions: dict[str, float]) -> list[dict[str, Any]]:
    if num_miners < 2:
        return []
    budget = num_miners - 1
    items: list[list[Any]] = []
    for attack_type, fraction in fractions.items():
        count = max(1, int(round(num_miners * fraction)))
        items.append([attack_type, count])

    while sum(int(count) for _, count in items) > budget:
        reducible = [i for i, (_, count) in enumerate(items) if count > 1]
        if reducible:
            index = max(reducible, key=lambda i: int(items[i][1]))
            items[index][1] = int(items[index][1]) - 1
        else:
            items.pop()

    return [
        {
            "type": attack_type,
            "count": int(count),
            "strength": DEFAULT_ATTACK_STRENGTH.get(attack_type, 0.7),
        }
        for attack_type, count in items
        if int(count) > 0
    ]


def calibrate_config(
    snapshot: dict[str, Any],
    *,
    name: str | None = None,
    rounds: int = 200,
    seed: int = 42,
    stake_assignment: str = "shuffle",
    include_zero_stake_miners: bool = False,
    zero_stake_floor: float = 1.0,
) -> dict[str, Any]:
    """Build a runnable config from an observed population.

    By default only nonzero-stake non-permit neurons are treated as miners,
    preserving earlier behavior. With ``include_zero_stake_miners=True``, registered
    non-permit neurons with zero observed stake are also included using
    ``zero_stake_floor`` as their calibration stake weight; this is recorded in
    ``stake_source`` and never changes the exported on-chain stake values.
    The validator floor is >= 1 nonzero-stake permit validator. A single
    validator is allowed so one-validator subnets can be modeled; outlier
    tolerance still requires at least three validators.
    """
    neurons = snapshot.get("neurons")
    reg_non_permit = 0
    zero_non_permit = 0
    if isinstance(neurons, list):
        reg_non_permit = sum(1 for n in neurons if not n.get("validator_permit"))
        zero_non_permit = sum(
            1 for n in neurons if not n.get("validator_permit") and float(n.get("stake", 0.0) or 0.0) <= 0
        )

    if include_zero_stake_miners:
        if not isinstance(zero_stake_floor, (int, float)) or isinstance(zero_stake_floor, bool):
            raise SnapshotError("zero_stake_floor must be a positive finite number")
        floor = float(zero_stake_floor)
        if not math.isfinite(floor) or floor <= 0:
            raise SnapshotError("zero_stake_floor must be a positive finite number")
        if isinstance(neurons, list):
            miners = [n for n in neurons if not n.get("validator_permit")]
            _, validators = snapshot_population(snapshot)
        else:
            miners, validators = snapshot_population(snapshot)
        zero_included = sum(1 for n in miners if float(n["stake"]) <= 0)
    else:
        miners, validators = snapshot_population(snapshot)
        zero_included = 0

    if len(miners) < 2:
        hint = (
            "pass --include-zero-stake-miners to include registered non-permit neurons with zero observed stake"
            if zero_non_permit > 0 and not include_zero_stake_miners
            else "export a subnet with at least two registered non-permit neurons"
        )
        raise SnapshotError(
            f"snapshot needs at least two nonzero-stake miners "
            f"(got nonzero_stake_miners={len(miners)}, registered_non_permit={reg_non_permit}, "
            f"zero_stake_non_permit={zero_non_permit}; {hint})"
        )
    if len(validators) < 1:
        raise SnapshotError(
            f"snapshot needs at least one nonzero-stake validator "
            f"(got nonzero_stake_validators={len(validators)}; register stake on a validator permit "
            f"on testnet before calibrating)"
        )

    netuid = snapshot.get("netuid")
    block = snapshot.get("block")
    source = snapshot.get("source") or "metagraph"
    provenance = [str(source)]
    if netuid is not None:
        provenance.append(f"netuid={netuid}")
    if block is not None:
        provenance.append(f"block={block}")
    if include_zero_stake_miners:
        provenance.append(
            f"include_zero_stake_miners=True (zero_stake_miners={zero_included}, zero_stake_floor={float(zero_stake_floor):g}, calibration-weight floor only; on-chain stakes unchanged)"
        )
    source = " | ".join(provenance)
    default_name = f"subnet-{netuid}-block-{block}" if netuid is not None else "snapshot-subnet"
    tempo = snapshot.get("tempo", 360)
    try:
        tempo = int(tempo)
    except (TypeError, ValueError):
        tempo = 360
    if tempo < 1:
        tempo = 360

    config: dict[str, Any] = {
        "name": name or default_name,
        "seed": int(seed),
        "rounds": int(rounds),
        "num_miners": len(miners),
        "num_validators": len(validators),
        "tempo": tempo,
        "immunity_rounds": 10,
        "colluder_validator_fraction": 0.15,
        "weight_copier_fraction": 0.15,
        "stake_alpha": 1.6,
        "quality_mean": 0.65,
        "quality_std": 0.12,
        "validator_noise": 0.05,
        "detector_sensitivity": 0.70,
        "registration_cost": 0.002,
        "stake_source": source,
        "stake_assignment": stake_assignment,
        "consensus": "weighted_median",
        "payout": "proportional",
        "winner_margin": 0.10,
        "collusion_boost": 0.25,
        "miner_stakes": [
            (float(n["stake"]) if float(n["stake"]) > 0 else float(zero_stake_floor))
            if include_zero_stake_miners
            else float(n["stake"])
            for n in miners
        ],
        "validator_stakes": [float(n["stake"]) for n in validators],
        "attacks": _allocate_attacks(len(miners), DEFAULT_ATTACK_FRACTIONS),
    }

    try:
        from_dict(config)
    except ConfigError as exc:
        raise SnapshotError(f"calibrated config is invalid: {exc}") from exc
    return config

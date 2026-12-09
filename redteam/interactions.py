"""Combined-attack interaction lab.

A single attack run answers "what does this role cost?" A combined run answers
"do these roles reinforce each other?" The matrix keeps the attacker count
constant so the combined scenarios are comparable with the single-role
scenarios.

The metric used for the interaction test is reward share per attacker UID:

    per_attacker_excess = attacker_reward_share / attacker_count

The baseline has no attackers, so its excess is zero. For a pair, the expected
additive value is the attacker-count-weighted mean of the two single-role
values. The delta is the combined value minus that expectation.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

from .config import AttackSpec, SubnetConfig
from .simulator import run_simulation


@dataclass(frozen=True)
class ScenarioSpec:
    key: str
    label: str
    attacks: tuple[AttackSpec, ...]
    note: str


def _attack(role: str, count: int) -> AttackSpec:
    return AttackSpec(role, count, 0.7)


# Every attack scenario uses 12 attacker miners. The combined scenarios split
# the same budget 6 + 6, so attacker UID share is held constant.
SCENARIOS: tuple[ScenarioSpec, ...] = (
    ScenarioSpec("baseline", "No attackers", (), "Reference population."),
    ScenarioSpec(
        "sybil",
        "Sybil only",
        (_attack("sybil", 12),),
        "Twelve low-stake identities.",
    ),
    ScenarioSpec(
        "colluder",
        "Colluder only",
        (_attack("colluder", 12),),
        "Twelve miners aligned with colluding validators.",
    ),
    ScenarioSpec(
        "sybil_colluder",
        "Sybil + colluder",
        (_attack("sybil", 6), _attack("colluder", 6)),
        "Six identities plus six aligned miners.",
    ),
    ScenarioSpec(
        "plagiarist",
        "Plagiarist only",
        (_attack("plagiarist", 12),),
        "Twelve near-honest copies.",
    ),
    ScenarioSpec(
        "spammer",
        "Spammer only",
        (_attack("spammer", 12),),
        "Twelve low-quality high-volume submissions.",
    ),
    ScenarioSpec(
        "plagiarist_spammer",
        "Plagiarist + spammer",
        (_attack("plagiarist", 6), _attack("spammer", 6)),
        "Six copies plus six low-quality submissions.",
    ),
)

PAIRS: tuple[tuple[str, str, str], ...] = (
    ("sybil", "colluder", "sybil_colluder"),
    ("plagiarist", "spammer", "plagiarist_spammer"),
)


def _mean(summary: dict[str, Any], key: str) -> float:
    block = summary.get(key, {})
    if isinstance(block, dict):
        return float(block.get("mean", 0.0))
    return float(block)


def _scenario_result(
    base: SubnetConfig,
    spec: ScenarioSpec,
    rounds: int | None,
    seed: int | None,
) -> dict[str, Any]:
    config = replace(
        base,
        name=f"{base.name}-{spec.key}",
        attacks=spec.attacks,
    )
    simulation = run_simulation(config, rounds=rounds, seed=seed)
    summary = simulation.summary
    attacker_count = int(summary.get("attacker_count", 0))
    attacker_share = _mean(summary, "attacker_reward_share")
    return {
        "key": spec.key,
        "label": spec.label,
        "note": spec.note,
        "attacks": [
            {"type": attack.type, "count": attack.count, "strength": attack.strength}
            for attack in spec.attacks
        ],
        "attacker_count": attacker_count,
        "attacker_share": round(attacker_share, 6),
        "per_attacker_excess": round(
            attacker_share / attacker_count if attacker_count else 0.0,
            6,
        ),
        "capture_ratio": round(_mean(summary, "capture_ratio"), 6),
        "detection_rate": round(_mean(summary, "detection_rate"), 6),
        "attack_roi": round(_mean(summary, "attack_roi"), 6),
    }


def _interaction_row(
    by_key: dict[str, dict[str, Any]],
    first: str,
    second: str,
    combined: str,
) -> dict[str, Any]:
    left = by_key[first]
    right = by_key[second]
    both = by_key[combined]
    total_count = left["attacker_count"] + right["attacker_count"]
    expected = (
        (
            left["per_attacker_excess"] * left["attacker_count"]
            + right["per_attacker_excess"] * right["attacker_count"]
        )
        / total_count
        if total_count
        else 0.0
    )
    delta = both["per_attacker_excess"] - expected
    relative = delta / expected if expected else 0.0
    tolerance = max(1e-6, abs(expected) * 0.02)
    if abs(delta) <= tolerance:
        verdict = "additive"
        interpretation = (
            "The combined attack is close to the weighted sum of the single-role "
            "runs. The roles compose without a large synergy or interference."
        )
    elif delta > 0:
        verdict = "super-additive"
        interpretation = (
            "The combined attack extracts more per attacker than the weighted "
            "sum of the single-role runs. The roles reinforce each other."
        )
    else:
        verdict = "sub-additive"
        interpretation = (
            "The combined attack extracts less per attacker than the weighted "
            "sum of the single-role runs. The roles interfere or compete for "
            "the same reward pool."
        )
    magnitude = "weak" if abs(relative) < 0.10 else "clear"
    if magnitude == "weak":
        interpretation += (
            " The relative effect is under 10%, so treat the direction as a "
            "signal rather than a large structural effect."
        )

    return {
        "pair": (
            f"{left['label'].replace(' only', '')} + "
            f"{right['label'].replace(' only', '')}"
        ),
        "combined": both["label"],
        "expected_per_attacker_excess": round(expected, 6),
        "combined_per_attacker_excess": round(both["per_attacker_excess"], 6),
        "delta": round(delta, 6),
        "delta_pp": round(delta * 100, 4),
        "relative_delta": round(relative, 4),
        "verdict": verdict,
        "magnitude": magnitude,
        "verdict_label": f"{verdict} ({magnitude})",
        "interpretation": interpretation,
        "parts": [first, second],
        "combined_key": combined,
    }


def run_interaction_matrix(
    base: SubnetConfig,
    rounds: int | None = None,
    seed: int | None = None,
) -> dict[str, Any]:
    """Run the fixed interaction matrix and return a JSON-serializable report."""
    scenario_rows = [_scenario_result(base, spec, rounds, seed) for spec in SCENARIOS]
    by_key = {row["key"]: row for row in scenario_rows}
    interactions = [
        _interaction_row(by_key, first, second, combined)
        for first, second, combined in PAIRS
    ]
    return {
        "base_config": base.to_dict(),
        "rounds": rounds if rounds is not None else base.rounds,
        "seed": seed if seed is not None else base.seed,
        "scenarios": scenario_rows,
        "interactions": interactions,
        "method": (
            "Per-attacker excess is attacker reward share divided by attacker "
            "count. The expected additive value is the attacker-count-weighted "
            "mean of the two single-role scenarios. A +/-2% relative band is "
            "treated as additive; effects under 10% relative are labelled weak."
        ),
    }


def render_markdown(matrix: dict[str, Any]) -> str:
    """Render a compact Markdown summary for documentation or a PR comment."""
    rows = [
        "| Scenario | Attackers | Reward share | Per-attacker excess | Capture ratio | Detection | ROI |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in matrix["scenarios"]:
        rows.append(
            f"| {row['label']} | {row['attacker_count']} | "
            f"{row['attacker_share']:.4f} | {row['per_attacker_excess']:.4f} | "
            f"{row['capture_ratio']:.3f} | {row['detection_rate']:.3f} | "
            f"{row['attack_roi']:.3f} |"
        )

    interactions = [
        "| Pair | Expected per attacker | Combined per attacker | Delta | Verdict |",
        "|---|---:|---:|---:|---|",
    ]
    for row in matrix["interactions"]:
        interactions.append(
            f"| {row['pair']} | {row['expected_per_attacker_excess']:.4f} | "
            f"{row['combined_per_attacker_excess']:.4f} | "
            f"{row['delta_pp']:+.4f} pp | {row['verdict_label']} |"
        )

    lines = [
        "# Combined-Attack Interaction Lab",
        "",
        f"Config: `{matrix['base_config']['name']}` · seed `{matrix['seed']}` · "
        f"rounds `{matrix['rounds']}`.",
        "",
        "Every scenario uses 12 attacker miners. Combined scenarios split the "
        "same 12 slots 6 + 6, so reward share per attacker is comparable.",
        "",
        "## Scenarios",
        "",
        *rows,
        "",
        "## Interaction verdicts",
        "",
        *interactions,
        "",
        "## Reading the verdicts",
        "",
    ]
    for row in matrix["interactions"]:
        lines.append(
            f"- **{row['pair']} — {row['verdict_label']}.** {row['interpretation']}"
        )
    lines.extend(
        [
            "",
            "## Method",
            "",
            matrix["method"],
            "",
            "These are model results, not chain measurements. The value of the "
            "lab is the direction and relative size of the interaction, not the "
            "absolute numbers.",
            "",
        ]
    )
    return "\n".join(lines)

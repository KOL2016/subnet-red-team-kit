"""Cross-coldkey identical-submission scenario (requested by DREAM, AXIOM).

A subnet that caps emissions per coldkey still leaks when one submission is
posted from several coldkeys: every copy sits on its own coldkey, so a
coldkey-level cap never fires, and the copies dilute the original author.

This module runs three variants on the same base config:

- ``single_author``: no duplicate attackers (reference population);
- ``cross_coldkey_undefended``: ``k`` plagiarists, each on its own coldkey,
  each copying the best honest miner's quality and submission fingerprint,
  with ``submission_cap = "off"``;
- ``cross_coldkey_capped``: the same population with
  ``submission_cap = "content_addressed"``, which caps the equivalence class
  at one submission's share on its lowest-UID canonical member.

The invariant the regression test locks in: with the content-addressed cap the
duplicate coldkeys earn nothing (their class keeps one submission's share on
the canonical member), while without the cap the same coldkeys out-earn the
single honest author they copied.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

from .config import AttackSpec, SubnetConfig
from .simulator import run_simulation

DEFAULT_DUPLICATES = 8
DEFAULT_DUPLICATE_STRENGTH = 0.8


@dataclass(frozen=True)
class ColdkeyVariant:
    key: str
    label: str
    duplicates: int
    submission_cap: str
    note: str


VARIANTS: tuple[ColdkeyVariant, ...] = (
    ColdkeyVariant(
        "single_author",
        "Single author (reference)",
        0,
        "off",
        "Reference population with no duplicate submissions.",
    ),
    ColdkeyVariant(
        "cross_coldkey_undefended",
        "Duplicate coldkeys (no cap)",
        DEFAULT_DUPLICATES,
        "off",
        "Each duplicate sits on its own coldkey and copies the best honest submission.",
    ),
    ColdkeyVariant(
        "cross_coldkey_capped",
        "Duplicate coldkeys (content-addressed cap)",
        DEFAULT_DUPLICATES,
        "content_addressed",
        "Same population with the content-addressed equivalence-class cap enabled.",
    ),
)


def _mean(summary: dict[str, Any], key: str) -> float:
    block = summary.get(key, {})
    if isinstance(block, dict):
        return float(block.get("mean", 0.0))
    return float(block)


def _variant_config(
    base: SubnetConfig,
    variant: ColdkeyVariant,
    duplicates: int,
    strength: float,
) -> SubnetConfig:
    attacks: tuple[AttackSpec, ...] = ()
    if duplicates > 0:
        attacks = (AttackSpec("plagiarist", duplicates, strength),)
    return replace(
        base,
        name=f"{base.name}-{variant.key}",
        attacks=attacks,
        submission_cap=variant.submission_cap,
    )


def _duplicate_identity_check(
    miners: list[dict[str, Any]], duplicates: int
) -> dict[str, Any]:
    attackers = [m for m in miners if m.get("role") == "plagiarist"]
    honest = [m for m in miners if m.get("role") == "honest"]
    if duplicates <= 0 or not attackers or not honest:
        return {
            "duplicate_coldkeys_distinct": False,
            "shared_coldkey_with_author": False,
            "identical_submission": False,
        }
    author = max(honest, key=lambda m: (m.get("quality", 0.0), -m.get("uid", 0)))
    coldkeys = {m.get("coldkey") for m in attackers}
    shared = author.get("coldkey") in coldkeys or any(
        m.get("coldkey") == author.get("coldkey") for m in attackers
    )
    return {
        "duplicate_coldkeys_distinct": len(coldkeys) == len(attackers) == duplicates,
        "shared_coldkey_with_author": bool(shared),
        "identical_submission": all(
            m.get("submission") == author.get("submission") for m in attackers
        ),
        "author_uid": author.get("uid"),
    }


def run_cross_coldkey_scenario(
    base: SubnetConfig,
    *,
    duplicates: int = DEFAULT_DUPLICATES,
    strength: float = DEFAULT_DUPLICATE_STRENGTH,
    rounds: int | None = None,
    seed: int | None = None,
) -> dict[str, Any]:
    """Run the cross-coldkey duplicate-submission scenario and return JSON."""
    rows: list[dict[str, Any]] = []
    for variant in VARIANTS:
        count = duplicates if variant.duplicates else 0
        config = _variant_config(base, variant, count, strength)
        simulation = run_simulation(config, rounds=rounds, seed=seed)
        summary = simulation.summary
        attacker_count = int(summary.get("attacker_count", 0))
        identity = _duplicate_identity_check(simulation.miners, count)
        rows.append(
            {
                "key": variant.key,
                "label": variant.label,
                "note": variant.note,
                "duplicate_count": count,
                "submission_cap": variant.submission_cap,
                "attacker_count": attacker_count,
                "attacker_share": round(_mean(summary, "attacker_reward_share"), 6),
                "capture_ratio": round(_mean(summary, "capture_ratio"), 6),
                "detection_rate": round(_mean(summary, "detection_rate"), 6),
                "attack_roi": round(_mean(summary, "attack_roi"), 6),
                **identity,
            }
        )
    by_key = {row["key"]: row for row in rows}
    undefended = by_key["cross_coldkey_undefended"]
    capped = by_key["cross_coldkey_capped"]
    return {
        "base_config": base.name,
        "rounds": rounds if rounds is not None else base.rounds,
        "seed": seed if seed is not None else base.seed,
        "duplicates": duplicates,
        "variants": rows,
        "verdict": {
            "undefended_attacker_share": undefended["attacker_share"],
            "capped_attacker_share": capped["attacker_share"],
            "invariant_holds": capped["attacker_share"] <= 1e-12
            and undefended["attacker_share"] > 0.0,
            "summary": (
                f"{duplicates} duplicate coldkeys take "
                f"{undefended['attacker_share']:.2%} of the reward pool without a cap "
                f"and {capped['attacker_share']:.2%} with the content-addressed cap; "
                "the capped class keeps one submission's share on its canonical member."
            ),
        },
        "method": (
            "All variants share the base config. Duplicate variants add "
            f"{duplicates} plagiarist miners (strength {strength}); every miner gets "
            "its own coldkey, and each plagiarist copies the best honest miner's "
            "quality and submission fingerprint. The capped variant sets "
            "submission_cap = \"content_addressed\": identical submission fingerprints "
            "form one equivalence class, the class keeps at most its strongest "
            "member's share on the lowest-UID canonical member, and the remaining "
            "weight is renormalized. A coldkey-level cap is a separate layer and is "
            "not modeled."
        ),
    }


def render_markdown(scenario: dict[str, Any]) -> str:
    """Render a compact Markdown summary for docs or a PR comment."""
    lines = [
        "# Cross-Coldkey Duplicate-Submission Scenario",
        "",
        f"Config: `{scenario['base_config']}` · seed `{scenario['seed']}` · "
        f"rounds `{scenario['rounds']}` · duplicates `{scenario['duplicates']}`.",
        "",
        "| Variant | Duplicates | Cap | Attacker share | Capture ratio | Detection | ROI |",
        "|---|---:|---|---:|---:|---:|---:|",
    ]
    for row in scenario["variants"]:
        lines.append(
            f"| {row['label']} | {row['duplicate_count']} | "
            f"{row['submission_cap']} | {row['attacker_share']:.4f} | "
            f"{row['capture_ratio']:.3f} | {row['detection_rate']:.3f} | "
            f"{row['attack_roi']:.3f} |"
        )
    lines.extend(
        [
            "",
            "## Verdict",
            "",
            scenario["verdict"]["summary"],
            "",
            f"Invariant holds: `{scenario['verdict']['invariant_holds']}`.",
            "",
            "## Method",
            "",
            scenario["method"],
            "",
            "These are model results, not chain measurements.",
            "",
        ]
    )
    return "\n".join(lines)
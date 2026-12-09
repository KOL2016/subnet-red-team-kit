"""End-to-end simulation loop."""

from __future__ import annotations

import random

from .attacks import build_miners, build_validators
from .config import SubnetConfig
from .consensus import consensus_deviation, yuma_consensus
from .metrics import summarize_rounds
from .models import RoundMetrics, SimulationResult
from .scoring import compute_rewards, compute_round_metrics, score_round, update_detection


def _per_attack_stats(
    miners: list,
    gross_rewards: list[float],
    rounds: list[RoundMetrics],
) -> dict[str, dict[str, float]]:
    attackers = [m for m in miners if m.is_attacker]
    if not attackers:
        return {}
    total_attacker_reward = sum(gross_rewards[m.uid] for m in attackers)
    final = rounds[-1]
    stats: dict[str, dict[str, float]] = {}
    for role in sorted({m.role for m in attackers}):
        role_miners = [m for m in attackers if m.role == role]
        role_reward = sum(gross_rewards[m.uid] for m in role_miners)
        stats[role] = {
            "uids": float(len(role_miners)),
            "uid_share_of_attackers": len(role_miners) / len(attackers),
            "final_reward_share_of_attackers": (
                role_reward / total_attacker_reward if total_attacker_reward > 0 else 0.0
            ),
            "final_reward_share_of_subnet": role_reward,
            "final_detection_rate": sum(1 for m in role_miners if m.detected)
            / len(role_miners),
            "final_attacker_share": final.attacker_reward_share,
            "final_attack_roi": final.attack_roi,
        }
    return stats


def run_simulation(
    config: SubnetConfig,
    rounds: int | None = None,
    seed: int | None = None,
) -> SimulationResult:
    """Run a deterministic local simulation and return structured results."""
    config.validate()
    rng = random.Random(seed if seed is not None else config.seed)
    miners = build_miners(config, rng)
    validators = build_validators(config, rng)
    validator_stakes = [v.stake for v in validators]

    total_rounds = rounds if rounds is not None else config.rounds
    if total_rounds < 1:
        raise ValueError("rounds must be >= 1")

    result_rounds: list[RoundMetrics] = []
    last_gross: list[float] = []

    for round_index in range(total_rounds):
        update_detection(miners, config, rng, round_index)
        score_matrix = score_round(miners, validators, config, rng)
        consensus = yuma_consensus(score_matrix, validator_stakes)
        deviation = consensus_deviation(score_matrix, consensus, validator_stakes)
        gross_rewards, attack_roi = compute_rewards(consensus, miners, config)
        metrics = compute_round_metrics(
            round_index=round_index,
            miners=miners,
            consensus=consensus,
            gross_rewards=gross_rewards,
            consensus_deviation_value=deviation,
            attack_roi=attack_roi,
        )
        result_rounds.append(metrics)
        last_gross = gross_rewards

    # Attach the final-round reward to each miner so reports can name the UIDs
    # that leak the most value, not just the aggregate role totals.
    for miner in miners:
        miner.final_reward = last_gross[miner.uid] if miner.uid < len(last_gross) else 0.0

    summary = summarize_rounds(result_rounds, seed=config.seed)
    summary["config_name"] = config.name
    summary["miner_count"] = len(miners)
    summary["validator_count"] = len(validators)
    summary["attacker_count"] = sum(1 for m in miners if m.is_attacker)
    summary["honest_count"] = sum(1 for m in miners if not m.is_attacker)

    return SimulationResult(
        config=config.to_dict(),
        summary=summary,
        rounds=result_rounds,
        per_attack=_per_attack_stats(miners, last_gross, result_rounds),
        miners=[m.to_dict() for m in miners],
        validators=[v.to_dict() for v in validators],
    )

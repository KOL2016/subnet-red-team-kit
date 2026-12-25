"""End-to-end simulation loop and multi-seed runner."""

from __future__ import annotations

import random

from .attacks import build_miners, build_validators
from .config import SubnetConfig
from .consensus import consensus_deviation, yuma_consensus
from .metrics import SUMMARY_KEYS, summarize_rounds, summarize_seed_means
from .models import RoundMetrics, SimulationResult
from .scoring import compute_rewards, compute_round_metrics, score_round, update_detection


def _per_attack_stats(
    miners: list,
    gross_rewards: list[float],
    rounds: list[RoundMetrics],
    role_mean_detection: dict[str, float],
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
        final_detection = sum(1 for m in role_miners if m.detected) / len(role_miners)
        stats[role] = {
            "uids": float(len(role_miners)),
            "uid_share_of_attackers": len(role_miners) / len(attackers),
            "final_reward_share_of_attackers": (
                role_reward / total_attacker_reward if total_attacker_reward > 0 else 0.0
            ),
            "final_reward_share_of_subnet": role_reward,
            "final_detection_rate": final_detection,
            "mean_detection_rate": role_mean_detection.get(role, final_detection),
            "final_attacker_share": final.attacker_reward_share,
            "final_attack_roi": final.attack_roi,
        }
    return stats


def _run_single(
    config: SubnetConfig,
    total_rounds: int,
    actual_seed: int,
) -> SimulationResult:
    rng = random.Random(actual_seed)
    miners = build_miners(config, rng)
    validators = build_validators(config, rng)
    validator_stakes = [v.stake for v in validators]

    role_counts: dict[str, int] = {}
    role_detection_sums: dict[str, int] = {}
    for miner in miners:
        if miner.is_attacker:
            role_counts[miner.role] = role_counts.get(miner.role, 0) + 1
            role_detection_sums[miner.role] = 0

    result_rounds: list[RoundMetrics] = []
    last_gross: list[float] = []

    for round_index in range(total_rounds):
        update_detection(miners, config, rng, round_index)
        for miner in miners:
            if miner.is_attacker and miner.detected:
                role_detection_sums[miner.role] += 1
        score_matrix = score_round(miners, validators, config, rng)
        consensus = yuma_consensus(
            score_matrix, validator_stakes, consensus_mode=config.consensus
        )
        deviation = consensus_deviation(score_matrix, consensus, validator_stakes)
        gross_rewards, attack_roi = compute_rewards(
            consensus, miners, config, horizon_rounds=total_rounds
        )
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

    role_mean_detection = {
        role: role_detection_sums[role] / (role_counts[role] * total_rounds)
        for role in role_counts
    }

    summary = summarize_rounds(result_rounds, seed=actual_seed)
    summary["seed"] = actual_seed
    summary["config_name"] = config.name
    summary["miner_count"] = len(miners)
    summary["validator_count"] = len(validators)
    summary["attacker_count"] = sum(1 for m in miners if m.is_attacker)
    summary["honest_count"] = sum(1 for m in miners if not m.is_attacker)
    nobody_paid_rounds = sum(1 for round_metrics in result_rounds if round_metrics.nobody_paid)
    summary["nobody_paid_rounds"] = nobody_paid_rounds
    summary["payout_status"] = (
        "nobody paid" if nobody_paid_rounds == len(result_rounds) else "paid"
    )

    config_dict = config.to_dict()
    config_dict["seed"] = actual_seed
    config_dict["rounds"] = total_rounds

    return SimulationResult(
        config=config_dict,
        summary=summary,
        rounds=result_rounds,
        per_attack=_per_attack_stats(miners, last_gross, result_rounds, role_mean_detection),
        miners=[m.to_dict() for m in miners],
        validators=[v.to_dict() for v in validators],
    )


def run_simulation(
    config: SubnetConfig,
    rounds: int | None = None,
    seed: int | None = None,
    seeds: int = 1,
) -> SimulationResult:
    """Run a deterministic local simulation and return structured results.

    ``seeds=1`` reports round-to-round bootstrap CIs from one run. ``seeds=N``
    runs seeds ``base_seed, base_seed+1, ...`` and reports cross-seed spread;
    the round chart and per-miner tables come from the first seed.
    """
    config.validate()
    total_rounds = rounds if rounds is not None else config.rounds
    if total_rounds < 1:
        raise ValueError("rounds must be >= 1")
    if seeds < 1:
        raise ValueError("seeds must be >= 1")

    base_seed = seed if seed is not None else config.seed
    if seeds == 1:
        return _run_single(config, total_rounds, base_seed)

    seed_list = [base_seed + offset for offset in range(seeds)]
    runs = [_run_single(config, total_rounds, run_seed) for run_seed in seed_list]
    representative = runs[0]
    summary = summarize_seed_means([run.summary for run in runs], seed_list)
    summary["config_name"] = config.name
    summary["miner_count"] = representative.summary["miner_count"]
    summary["validator_count"] = representative.summary["validator_count"]
    summary["attacker_count"] = representative.summary["attacker_count"]
    summary["honest_count"] = representative.summary["honest_count"]
    summary["representative_seed"] = seed_list[0]
    nobody_paid_seeds = sum(
        1 for run in runs if run.summary.get("payout_status") == "nobody paid"
    )
    summary["nobody_paid_seeds"] = nobody_paid_seeds
    summary["payout_status"] = (
        "nobody paid" if nobody_paid_seeds == len(runs) else "paid"
    )

    config_dict = config.to_dict()
    config_dict["seed"] = base_seed
    config_dict["rounds"] = total_rounds
    config_dict["seed_count"] = seeds

    seed_summaries = [
        {
            "seed": run_seed,
            "summary_means": {
                key: run.summary[key]["mean"]  # type: ignore[index]
                for key in SUMMARY_KEYS
            },
            "payout_status": run.summary["payout_status"],
        }
        for run_seed, run in zip(seed_list, runs)
    ]

    return SimulationResult(
        config=config_dict,
        summary=summary,
        rounds=representative.rounds,
        per_attack=representative.per_attack,
        miners=representative.miners,
        validators=representative.validators,
        seed_summaries=seed_summaries,
    )
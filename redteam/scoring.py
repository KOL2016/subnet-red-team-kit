"""Validator scoring, attack detection, and reward accounting."""

from __future__ import annotations

import random
from dataclasses import dataclass

from .attacks import DETECTABILITY
from .config import SubnetConfig
from .models import Miner, RoundMetrics, Validator


@dataclass
class FlawLedger:
    """Tracks per-flaw paid-once claims for ``payout = "per_flaw_once"``.

    The subnet's reward rule contains ``pool`` distinct flaws. Each flaw is
    paid once, to its first finder; a round in which no new flaw is surfaced
    pays nobody and its pool share is burned. After ``pool`` claims the well is
    dry and every later round burns.
    """

    pool: int
    claimed: int = 0

    @property
    def remaining(self) -> int:
        return max(0, self.pool - self.claimed)

    def can_claim(self) -> bool:
        return self.claimed < self.pool

    def claim(self) -> bool:
        if not self.can_claim():
            return False
        self.claimed += 1
        return True


def _clip(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def _attack_detectability(miner: Miner) -> float:
    if miner.detectability is not None:
        return _clip(float(miner.detectability))
    return _clip(float(DETECTABILITY.get(miner.role, 0.5)))


def update_activity(miners: list[Miner], round_index: int) -> None:
    """Advance the optional multi-round attacker state machine.

    An attacker is active in a round when it is inside its
    ``[entry_round, exit_round]`` window and not sitting out a post-detection
    pause. Honest miners are always active. With ``pause_after_detection = P``
    a miner detected in round ``r`` is inactive for rounds ``r+1 .. r+P`` and
    returns at ``r+P+1``. Without lifecycle fields every miner stays active,
    which is the pre-v0.5.0 stateless behavior.
    """
    for miner in miners:
        if not miner.is_attacker:
            miner.active = True
            continue
        in_window = round_index >= miner.entry_round and (
            miner.exit_round is None or round_index <= miner.exit_round
        )
        miner.active = in_window and round_index >= miner.paused_until


def update_detection(
    miners: list[Miner],
    config: SubnetConfig,
    rng: random.Random,
    round_index: int,
) -> None:
    """Update detected flags for this round.

    Since v0.5.0 detection does not depend on ``immunity_rounds``: on chain,
    immunity protects a new UID from deregistration while validators can still
    score it zero, and this simulator has no deregistration process, so the
    field is provenance metadata only. An attacker is detected with probability
    `detector_sensitivity * detectability`. `detectability` comes from the
    attack's config override when provided, otherwise from
    `attacks.DETECTABILITY`. `strength` is an attack-power factor on quality
    (see ``attacks.build_miners``), not a detection multiplier. Inactive
    attackers (before ``entry_round``, after ``exit_round``, or during a
    post-detection pause) cannot be detected.

    Honest miners have a false-positive probability fixed by
    `config.honest_false_positive_rate` when provided, otherwise
    `detector_sensitivity * 0.01`.
    """
    for miner in miners:
        miner.detected = False
        if miner.is_attacker and not miner.active:
            continue
        if miner.is_attacker:
            probability = _clip(
                config.detector_sensitivity * _attack_detectability(miner)
            )
        else:
            probability = (
                config.honest_false_positive_rate
                if config.honest_false_positive_rate is not None
                else config.detector_sensitivity * 0.01
            )
        miner.detected = rng.random() < _clip(probability)
        if miner.detected and miner.is_attacker and miner.pause_after_detection > 0:
            miner.paused_until = round_index + 1 + miner.pause_after_detection


def score_round(
    miners: list[Miner],
    validators: list[Validator],
    config: SubnetConfig,
    rng: random.Random,
) -> list[list[float]]:
    """Return a validator x miner score matrix.

    Honest validators score true quality with noise. Colluders boost miners in
    their own group and penalize outsiders. Weight copiers copy an honest
    validator's row, which is the validator-side attack this tool measures.
    Inactive or detected miners score zero for every validator.
    """
    n_validators = len(validators)
    n_miners = len(miners)
    rows: list[list[float]] = [[0.0] * n_miners for _ in range(n_validators)]
    by_uid = {validator.uid: idx for idx, validator in enumerate(validators)}

    for idx, validator in enumerate(validators):
        if validator.role == "weight_copier":
            continue
        for j, miner in enumerate(miners):
            if miner.detected or not miner.active:
                rows[idx][j] = 0.0
                continue
            base = miner.quality + rng.gauss(0.0, config.validator_noise)
            if validator.role == "colluder":
                if miner.group is not None and miner.group == validator.group:
                    base += config.collusion_boost
                elif miner.group is not None:
                    base -= config.collusion_boost * 0.5
            rows[idx][j] = _clip(base)

    for idx, validator in enumerate(validators):
        if validator.role != "weight_copier":
            continue
        source_idx = by_uid.get(validator.copied_from, 0)
        source_row = rows[source_idx]
        rows[idx] = [
            _clip(value + rng.gauss(0.0, config.validator_noise * 0.5))
            for value in source_row
        ]

    return rows


def _apply_winner_take_all(gross: list[float], margin: float) -> list[float]:
    """Pay the top consensus UID only, or nobody when the margin is too small.

    Exact ties select the lowest UID (first-seen commitment). With
    ``margin > 0`` the winner must beat the runner-up by more than that
    relative margin; otherwise the whole round is burned.
    """
    n_miners = len(gross)
    if n_miners == 0:
        return []
    top = max(gross)
    if top <= 0:
        return [0.0] * n_miners
    winner = min(i for i, value in enumerate(gross) if abs(value - top) <= 1e-12)
    runner = max(
        (gross[i] for i in range(n_miners) if i != winner),
        default=0.0,
    )
    if margin > 0 and runner > 0 and (top - runner) / runner <= margin:
        return [0.0] * n_miners
    paid = [0.0] * n_miners
    paid[winner] = 1.0
    return paid


def _apply_submission_cap(gross: list[float], miners: list[Miner]) -> list[float]:
    """Content-addressed equivalence-class cap for duplicate submissions.

    Miners sharing the same non-empty ``submission`` fingerprint form one
    equivalence class. The class may earn at most the share its strongest
    member would earn on its own: the canonical member (lowest UID among
    positive-score members of the class, approximating first-seen
    commitment) keeps the class cap, every other member is zeroed, and the
    remaining weight is renormalized so the round pool is still allocated
    across unique submissions.

    The fingerprint is the submission content, not the coldkey, so identical
    submissions on distinct coldkeys cannot escape the cap. A coldkey-level
    cap would be a separate layer.
    """
    if len(gross) != len(miners):
        raise ValueError("gross length must match miners")
    classes: dict[str, list[int]] = {}
    for idx, miner in enumerate(miners):
        if miner.submission:
            classes.setdefault(miner.submission, []).append(idx)
    capped = list(gross)
    changed = False
    for indices in classes.values():
        if len(indices) < 2:
            continue
        cap = max(gross[i] for i in indices)
        total = sum(gross[i] for i in indices)
        if total <= cap + 1e-15:
            continue
        canonical = min(
            (i for i in indices if gross[i] > 0),
            key=lambda i: miners[i].uid,
        )
        for i in indices:
            capped[i] = 0.0
        capped[canonical] = cap
        changed = True
    if not changed:
        return capped
    total = sum(capped)
    if total <= 0:
        return [0.0] * len(capped)
    return [value / total for value in capped]


def compute_rewards(
    consensus: list[float],
    miners: list[Miner],
    config: SubnetConfig,
    horizon_rounds: int | None = None,
    new_flaw: bool | None = None,
) -> tuple[list[float], float]:
    """Return gross rewards and attack ROI.

    Gross rewards are normalized consensus weights with an optional
    stake-weighted emission overlay:

        factor_j = (1 - w) + w * n * stake_j / sum(stake)
        gross_j  = normalize(consensus_j * factor_j)

    `w = config.miner_stake_weight` (default 0.0, stake-neutral; nonzero is an
    explicit opt-in experiment). With equal miner stakes every
    factor is 1.0; with w = 0.0 miner stake is ignored. If all consensus weights
    are zero (or all effective weights are zero), gross rewards are all zero and
    no miner is paid.

    Payout rules (``config.payout``):

    - ``"proportional"`` (default): normalized effective weights.
    - ``"winner_take_all"``: the single highest effective weight receives the
      whole round (ties to the lowest UID), and a winner whose lead over the
      runner-up is not greater than ``config.winner_margin`` burns the round.
    - ``"per_flaw_once"`` (v0.5.0): the highest-consensus miner is paid the
      whole round only when ``new_flaw`` is true (a reward-rule flaw surfaced
      that round and has not been paid before). Otherwise the round is burned:
      every miner gets zero. The caller owns the flaw ledger and passes
      ``new_flaw`` explicitly.

    With ``config.submission_cap = "content_addressed"`` (v0.5.0), miners whose
    submissions carry the same content fingerprint are capped together before
    the payout rule runs (see ``_apply_submission_cap``).

    Registration cost is a one-time cost at entry, amortized over the simulation
    horizon. The gross reward shares above sum to 1 per round; the total reward
    pool over the whole horizon is 1 abstract unit, so each round allocates
    1 / horizon_rounds of it. Net attacker reward is not clipped at zero: an
    attacker that earns less than its registration cost has a negative ROI,
    down to -1.0 (-100%). With ROI defined as
    (horizon gross - one-time cost) / one-time cost, 0 is break-even and 1.0
    means a 100% return.
    """
    if len(consensus) != len(miners):
        raise ValueError("consensus length must match miners")
    n_miners = len(miners)
    base = [max(0.0, float(value)) for value in consensus]
    total = sum(base)
    if total <= 0:
        gross = [0.0] * n_miners
    else:
        base = [value / total for value in base]
        weight = config.miner_stake_weight
        if weight > 0 and n_miners > 0:
            stakes = [max(0.0, float(miner.stake)) for miner in miners]
            total_stake = sum(stakes)
            if total_stake <= 0:
                gross = [0.0] * n_miners
            else:
                weighted = [
                    base[j]
                    * (
                        (1.0 - weight)
                        + weight * n_miners * (stakes[j] / total_stake)
                    )
                    for j in range(n_miners)
                ]
                weighted_total = sum(weighted)
                gross = (
                    [value / weighted_total for value in weighted]
                    if weighted_total > 0
                    else [0.0] * n_miners
                )
        else:
            gross = base

    if config.submission_cap == "content_addressed":
        gross = _apply_submission_cap(gross, miners)

    if config.payout == "winner_take_all":
        gross = _apply_winner_take_all(gross, config.winner_margin)
    elif config.payout == "per_flaw_once":
        if new_flaw is None:
            raise ValueError(
                "new_flaw must be provided when payout == 'per_flaw_once'"
            )
        if new_flaw:
            gross = _apply_winner_take_all(gross, 0.0)
        else:
            gross = [0.0] * n_miners

    attackers = [m for m in miners if m.is_attacker]
    if not attackers:
        return gross, 0.0

    horizon = int(horizon_rounds if horizon_rounds is not None else config.rounds)
    if horizon < 1:
        raise ValueError("horizon_rounds must be >= 1")
    per_round_pool = 1.0 / horizon
    per_round_cost = config.registration_cost / horizon
    total_round_cost = per_round_cost * len(attackers)
    net_attacker = sum(
        gross[m.uid] * per_round_pool - per_round_cost for m in attackers
    )
    if total_round_cost > 0:
        roi = net_attacker / total_round_cost
    else:
        attacker_gross = sum(gross[m.uid] for m in attackers)
        roi = 1.0 if attacker_gross > 0 else 0.0
    return gross, roi


def compute_round_metrics(
    round_index: int,
    miners: list[Miner],
    consensus: list[float],
    gross_rewards: list[float],
    consensus_deviation_value: float,
    attack_roi: float,
) -> RoundMetrics:
    total_reward = sum(gross_rewards)
    nobody_paid = total_reward <= 0
    if nobody_paid:
        total_reward = 1.0
    attackers = [m for m in miners if m.is_attacker]
    honest = [m for m in miners if not m.is_attacker]
    attacker_reward = sum(gross_rewards[m.uid] for m in attackers)
    honest_reward = sum(gross_rewards[m.uid] for m in honest)
    attacker_uid_share = len(attackers) / len(miners) if miners else 0.0
    attacked_share = attacker_reward / total_reward
    capture_ratio = attacked_share / attacker_uid_share if attacker_uid_share > 0 else 0.0

    detected_attackers = sum(1 for m in attackers if m.detected)
    detected_honest = sum(1 for m in honest if m.detected)
    active_attackers = [m for m in attackers if m.active]
    detection_rate = (
        detected_attackers / len(active_attackers) if active_attackers else 0.0
    )
    false_positive_rate = detected_honest / len(honest) if honest else 0.0

    # Gini is computed on gross rewards, not net of registration costs.
    from .consensus import gini

    return RoundMetrics(
        round=round_index,
        attacker_reward_share=attacked_share,
        honest_reward_share=honest_reward / total_reward,
        attacker_uid_share=attacker_uid_share,
        capture_ratio=capture_ratio,
        gini=gini(gross_rewards),
        consensus_deviation=consensus_deviation_value,
        detection_rate=detection_rate,
        false_positive_rate=false_positive_rate,
        attack_roi=attack_roi,
        total_detected=detected_attackers + detected_honest,
        nobody_paid=nobody_paid,
    )

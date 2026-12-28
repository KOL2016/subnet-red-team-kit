# Model boundaries and known semantic gaps

Subnet Red Team Kit is a deliberately small local model of a Bittensor-style
subnet incentive mechanism. It is not a chain-exact replica. This page lists
where the model stops matching chain behavior, so a result is not over-read.
The list began from external trials [Issue #2](https://github.com/KOL2016/subnet-red-team-kit/issues/2)
(OoJae / Clearance), [Issue #3](https://github.com/KOL2016/subnet-red-team-kit/issues/3),
and [Issue #4](https://github.com/KOL2016/subnet-red-team-kit/issues/4)
(mryavascann / Loophole) on 25–26 December 2026. v0.5.0 (28 December 2026)
closed the earlier semantic gaps; what remains is listed below.

## Settings that are metadata only

- `tempo` is preserved from metagraph snapshots for provenance. The simulator
  advances by rounds, not wall-clock seconds, so changing `tempo` does not
  change any result.
- `netuid`, `block`, `network`, and `source` are provenance fields only.
- `immunity_rounds` (since v0.5.0). On chain, immunity protects a new UID from
  deregistration while validators may still score it zero. This simulator has
  no deregistration process, so immunity no longer gates detection and the
  field does not change any result. v0.4.2 made early rounds look safer than a
  chain would by skipping detection during immunity; that behavior is gone.

## Miner stake in rewards

Since v0.3.3, `miner_stake_weight` defaults to `0.0`: a miner's own stake does
not change its payout, matching the observed chain behavior described in Issue
#1. Setting a nonzero value turns on the linear overlay
`factor_j = (1 - w) + w * n * stake_j / sum(stake)`. That overlay is a modeling
choice for explicit ablation, not a claim about mainnet rewards. When all
miners have equal stake (for example after a zero-stake floor), `w = 0.0` and
`w = 1.0` give identical results.

## Consensus modes

- `consensus = "weighted_median"` (default) is the Yuma-style approximation:
  each validator row is normalized to sum to 1, a validator-stake-weighted
  median is taken per miner, scores above the median are clipped to the median,
  and clipped scores are aggregated by stake and normalized.
- `consensus = "mean"` uses the stake-weighted arithmetic mean of the normalized
  validator rows and then normalizes. It does not clip excess weight, so a
  single high-stake validator can move the result more than in the median mode.
- Unknown `consensus` values are rejected at config load with an error.
- Neither mode models Yuma bonds, dividends, permits, or owner cut.

## Model semantics since v0.5.0

These replace six gaps listed in earlier versions of this page. Each is an
explicit approximation, not a claim of chain equivalence.

1. **Plagiarist copies the best honest miner (Issue #2 #4).** A plagiarist's
   base quality is the highest-quality honest miner (ties to the lowest UID);
   its quality is `base × quality_multiplier × (0.5 + 0.5 × strength)`, and it
   copies that miner's submission fingerprint. Every miner carries a `coldkey`
   (`coldkey-<uid>`) and a `submission` fingerprint in the output. Limit: the
   copy is a scalar quality; the model does not re-score copied content.
   Measured external scorers enter through `quality_multiplier` /
   `detectability` overrides.
2. **Immunity is metadata (Issue #2 #5).** Detection probability is
   `detector_sensitivity × detectability` for every active attacker.
3. **`strength` is attack power (Issue #2 #6).** `strength` scales the quality
   multiplier from 0.5× to 1.0× and does not change detection probability.
4. **Multi-round attacker state machine (Issue #2 "attacks with a memory").**
   Attack blocks accept optional `entry_round` (0-based first active round),
   `exit_round` (inclusive last active round), and `pause_after_detection`
   (an attacker detected in round `r` is inactive for rounds `r+1 .. r+P` and
   returns at `r+P+1`). Inactive attackers score zero for every validator,
   cannot be detected, and are excluded from the `detection_rate` denominator.
   Defaults reproduce the stateless behavior. Limit: `exit_round` only stops
   scoring; it is not a cryptographic "seal after deadline" check.
5. **Per-flaw paid-once payout (Issue #4).** `payout = "per_flaw_once"` with
   `flaw_pool` (default 8) and `flaw_discovery_rate` (default 0.25). A round
   pays the top-consensus miner the whole pool only when a new flaw is surfaced
   that round; any other round pays nobody and burns its share. Limits: flaw
   discovery is a per-round hazard independent of what miners do; the first
   finder is approximated by the round's top-consensus miner; with all-zero
   consensus no flaw is claimed.
6. **Content-addressed duplicate-submission cap.** `submission_cap = "off"`
   (default) or `"content_addressed"`. Miners sharing a non-empty submission
   fingerprint form an equivalence class; the class keeps at most its strongest
   member's share on the lowest-UID canonical member, other members are zeroed,
   and remaining weight is renormalized. The cap runs before the payout rule.
   Limits: the model expects the submission fingerprint to already be canonical
   (same content normalised, salt/metadata ignored); computing it is the
   subnet's job. A coldkey-level cap is a separate layer and is not modeled.

## Remaining gaps (still not chain-identical)

1. **No deregistration.** Miners never leave the metagraph because of low
   stake or poor scores; immunity therefore cannot be observed, and a
   "deregistered and re-registered" attacker cannot be modeled.
2. **Exogenous, probabilistic detection.** Detection is a per-round coin flip
   (`detector_sensitivity × detectability`) with no adaptive evasion and no
   dependence on what the attacker submits.
3. **Quality is a scalar.** There is no real scoring function, no validator
   code under test, no smart-contract correctness check.
4. **Per-flaw discovery is a hazard, not a mechanism.** See item 5 above.
5. **No standing champion.** Winner-take-all pays the current round's top
   consensus miner (margin-gated, ties to the lower UID); no champion state
   carries between rounds.
6. **Reward pool is fixed, not per-round emission.** The total reward pool over
   the whole horizon is 1 abstract unit, so a longer run does not earn more in
   total; doubling `rounds` spreads the same pool thinner instead of doubling
   cumulative earnings. This is intentional normalization for comparing designs,
   not chain emission accounting (Issue #1 retest).
7. **No coldkey-level cap.** The `content_addressed` cap covers identical
   submissions; caps keyed by coldkey or emission per coldkey are not modeled.
8. **No bonds, dividends, permits, or owner cut** in either consensus mode.

Treat results as comparative model evidence, not as a prediction of mainnet
payouts. The cross-coldkey scenario is in [`cross-coldkey.md`](cross-coldkey.md).
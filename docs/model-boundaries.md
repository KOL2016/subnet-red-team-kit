# Model boundaries and known semantic gaps

Subnet Red Team Kit is a deliberately small local model of a Bittensor-style
subnet incentive mechanism. It is not a chain-exact replica. This page lists
the places where a setting or an attack does not yet match chain behavior, so a
result is not over-read. The list was expanded from the second external trial,
[Issue #2](https://github.com/KOL2016/subnet-red-team-kit/issues/2), on
25 December 2026.

## Settings that are metadata only

- `tempo` is preserved from metagraph snapshots for provenance. The simulator
  advances by rounds, not wall-clock seconds, so changing `tempo` does not
  change any result.
- `netuid`, `block`, `network`, and `source` are provenance fields only.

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

## Known semantic gaps (not chain-identical)

These are real model limitations. They are called out here and in each HTML
report's "Known simplifications" section instead of being hidden behind a
setting name.

1. **Plagiarist quality.** A plagiarist miner draws its own honest-quality
   sample and multiplies it by `quality_multiplier` (default `0.98`). It does
   **not** copy the best honest miner's quality. A configuration with a few
   high-quality honest miners is therefore not the worst case for plagiarism.
2. **Payout is proportional.** Consensus weights become proportional rewards
   (with an optional miner-stake overlay). Winner-takes-all payout is not
   implemented; there is no `payout_rule` switch yet.
3. **Immunity.** In this version, `immunity_rounds` suppresses detection for
   new UIDs. On chain, immunity protects a new UID from deregistration while
   validators can still score it zero. Because this simulator has no
   deregistration process, its immunity behavior can make early rounds look
   safer than a chain would.
4. **`strength` raises detection probability.** `strength` scales the
   per-round detection probability from 0.5× to 1.0× of `detectability`; it does
   not increase attack payoff. A stronger attacker is therefore easier to catch
   in this model, which is the opposite of some readers' expectation. It is not
   an attack-power parameter.
5. **Rounds are independent.** Each round resets detection and miner state.
   There is no persistent attacker memory: a second hotkey cannot arrive late,
   an attacker cannot pause after a bad week, and a seal submitted after a
   deadline is not modeled.

## Planned changes

These gaps require model changes and regression tests, not a one-line fix.
They are tracked in Issue #2 and scheduled for the next minor line:

- Add an explicit `payout_rule` (proportional vs winner-takes-all), keeping
  proportional as the default.
- Let plagiarists copy the best honest miner's quality, with a configurable
  target and a test that pins the worst-case behavior.
- Align immunity with chain behavior: protect against deregistration, not
  detection; if deregistration is not modeled, document immunity as metadata.
- Separate attack power from detectability: `strength` should raise payoff or
  quality, while evasion remains under `detectability`.
- Add an optional multi-round attacker state machine (late entry, pause,
  deadline) for memory-based attacks.

Until those land, treat results as comparative model evidence, not as a
prediction of mainnet payouts.
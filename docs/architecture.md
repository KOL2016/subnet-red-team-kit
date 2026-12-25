# Architecture

## Goal

Subnet Red Team Kit answers one question quickly and reproducibly: **given a subnet population and a set of attacker archetypes, how much value leaks to attackers, and does the design still pay honest miners?**

It is a pre-flight tool. It sits before a testnet deployment, not instead of one.

## Non-goals

- Bit-exact reimplementation of Bittensor consensus.
- Chain reads in the core simulator. The optional `scripts/export_metagraph.py` is a read-only bridge that writes a JSON snapshot; the simulator itself never imports `bittensor`.
- Wallet, signing, or transaction submission.
- Miner or validator node operation.
- Predicting token prices or emissions in TAO.

## Pipeline

```text
metagraph export (optional) --> snapshot.py -- normalize/summarize --> calibrate_config()
                                                                          |
TOML/JSON config                                                         |
      |                                                                  |
      v                                                                  v
config.py  -- validate -->  SubnetConfig  <------------------------------+
      |
      v
attacks.py -- build population --> miners[], validators[]
      |
      v
simulator.py
  for each round:
     scoring.update_detection()     -> per-attacker probability uses miner.detectability
     scoring.score_round()          -> validator x miner matrix
     consensus.yuma_consensus()     -> row-normalized stake-weighted median
     consensus.consensus_deviation()
     scoring.compute_rewards()      -> gross rewards (stake-neutral by default; optional stake overlay) + horizon ROI
     scoring.compute_round_metrics()
      |
      v
metrics.summarize_rounds()  -> round-to-round bootstrap CI (single seed)
  or metrics.summarize_seed_means() -> cross-seed percentiles (--seeds N)
      |
      v
report.write_json() + report.write_html()

sensitivity.py: one-at-a-time sweeps around a base config
snapshot.py calibrate: optional --measured FILE merges per-attack quality/detectability/strength
incentive_ci.py: converts real Incentive CI JSON (plain list or schema wrapper) to measured overrides
```

## Module responsibilities

| Module | Responsibility | Key invariant |
|---|---|---|
| `config.py` | Parse TOML/JSON, validate every field, expose defaults | Invalid configs fail before any random draw |
| `models.py` | Dataclasses for miners, validators, rounds, results | `to_dict()` is JSON-serializable |
| `attacks.py` | Build populations and assign attack parameters | UIDs are contiguous; stakes are normalized |
| `consensus.py` | Row-normalized weighted median, Yuma-style aggregation, Gini | All-zero consensus returns zeros, never uniform shares |
| `scoring.py` | Detection, validator score matrix, miner-stake overlay, reward accounting | ROI is not clipped at zero; registration cost is one-time |
| `simulator.py` | Single-seed and multi-seed loop, result assembly | Same seed + config = same output |
| `metrics.py` | Round-to-round bootstrap and cross-seed percentiles | Single-seed CI is labelled `round-to-round`; multi-seed is labelled `cross-seed` |
| `sensitivity.py` | One-at-a-time sweeps of cost, detector, attacker share, collusion | Each point carries metrics, 95% CI, and balanced-gate status |
| `report.py` | JSON and self-contained HTML | HTML has no external network dependency |
| `snapshot.py` | Read-only metagraph normalization, summary, and config calibration | Missing fields fail loudly; zero-stake neurons are excluded |
| `incentive_ci.py` | Real Incentive CI JSON adapter and strategy mapping | Unmapped strategies are reported, never force-mapped; conflicting duplicate rows fail |
| `cli.py` | Argument parsing and exit codes | Config errors return 2, runtime errors return 1 |

## Determinism

Every random draw comes from one `random.Random(seed)` instance created at the start of `run_simulation`. Population construction consumes draws first, then each round consumes draws in a fixed order. Bootstrap resampling uses a separate `random.Random(config.seed)` so it does not perturb the simulation stream.

Consequence: the same config and seed produce byte-identical `result.json`. This is required for CI regression tests.

## Consensus model

For each validator row `i` and miner `j`:

1. Clamp negative scores to zero and normalize the row: `r_ij = max(0, s_ij) / sum_k max(0, s_ik)`. An all-zero row stays zero. This matches the chain rule that validator rows sum to 1 before consensus.
2. Aggregate according to `config.consensus`:
   - `weighted_median` (default): compute the stake-weighted median `m_j = weighted_median(r_ij, stake_i)`, clip each row-normalized score to `min(r_ij, m_j)`, then aggregate `w_j = sum_i(stake_i * clipped_ij) / sum_i(stake_i)`.
   - `mean`: aggregate `w_j = sum_i(stake_i * r_ij) / sum_i(stake_i)` with no median clipping. A high-stake validator therefore has proportionally more influence.
3. If total `sum_j w_j` is zero, return all zeros and mark the round `nobody_paid = True`; otherwise normalize `w_j` to sum to 1.

Worked example from Issue #1: rows `[0.9, 0.1]` and `[0.01, 0.09]` normalize to `[0.9, 0.1]` and `[0.1, 0.9]`, and equal-stake median gives `[0.5, 0.5]`. Before v0.3.1 the small-number row dominated and produced `[0.1, 0.9]`.

The weighted median is computed by sorting scores and walking cumulative stake until half the total stake is reached. Ties are resolved by sort order; this is deterministic.

This captures the core Yuma intuition: a small group of validators cannot unilaterally inflate a miner above the median, and excess weight is clipped. It does **not** model bonds, dividends, permits, or the exact integer arithmetic used on-chain.

## Miner-stake overlay and reward accounting

After consensus produces `w_j` (summing to 1), `scoring.compute_rewards` applies the miner-stake overlay:

```text
factor_j = (1 - miner_stake_weight) + miner_stake_weight * n * stake_j / sum_k stake_k
gross_j  = w_j * factor_j / sum_k (w_k * factor_k)
```

With `miner_stake_weight = 0.0` (the default since v0.3.3), `gross_j = w_j`
(pure consensus accounting; miner stake does not enter reward). Nonzero values
are an explicit opt-in experiment. With equal miner stakes, any `w` gives a
uniform factor; with `miner_stake_weight = 1.0`, `factor_j` is linear in stake.
All-zero consensus yields all-zero gross rewards and the run reports
`payout_status = "nobody paid"`.

Registration cost is charged once per attacker UID, amortized over the simulation horizon. The gross shares above sum to 1 per round; the total reward pool over the whole horizon is defined as 1 abstract unit, so each round allocates `1 / horizon_rounds` of it. Net attacker reward is not clipped:

```text
net_attacker = sum_j gross_j / horizon_rounds - attackers * registration_cost / horizon_rounds
ROI = net_attacker / (attackers * registration_cost / horizon_rounds)
    = (sum_j gross_j - attackers * registration_cost) / (attackers * registration_cost)
```

Thus `ROI = 0` is break-even, `ROI = 1.0` is a 100% return, and a losing attack is negative down to `-1.0` (`-100%`). If `registration_cost == 0`, ROI falls back to 1.0 when any attacker earns positive gross reward, else 0.0. That avoids division by zero and keeps JSON finite.

## Uncertainty

`metrics.summarize_rounds` computes the round-to-round bootstrap (800 resamples, single seed) and labels it `ci_scope = "round-to-round"`. It describes simulation noise for one drawn population only. With `--seeds N`, `simulator.run_simulation` runs seeds `base_seed + 0 .. base_seed + N - 1`, and `metrics.summarize_seed_means` reports the empirical 2.5%/97.5% percentile range of per-seed means, labelled `ci_scope = "cross-seed"`, with `seed_min`, `seed_max`, and `seed_std`. This responds to Issue #1 point 5: under the v0.3.3 stake-neutral default, the subnet 8 20-seed attacker-share range is `[8.36%, 9.07%]`; the wider v0.3.1 range `[0.41%, 34.87%]` came from the explicit `w = 1.0` stake-overlay ablation.

## Population model

- Honest miner quality: `N(quality_mean, quality_std)`, clipped to [0, 1].
- Attacker quality: role multiplier applied to a fresh honest draw. Each attack block may override `quality_multiplier` and `detectability`; otherwise `QUALITY_MULTIPLIER[type]` and `DETECTABILITY[type]` apply. `strength` scales only detection: `detector_sensitivity * detectability * (0.5 + 0.5 * strength)`.
- Stake: normalized power law with exponent `stake_alpha`; **lower alpha means more concentration** (Gini 0.61 at alpha 1.2 vs 0.20 at alpha 3.0 on 1,000 stakes). The previous "higher alpha means more concentration" wording was wrong and is corrected here.
- Validators: honest, colluder, and weight-copier fractions; honest count is derived and must be at least one.
- Colluders are assigned to one of three groups. Miner-colluder groups align by index modulo three.

## Extension points

The code is intentionally small. The easiest extensions are:

1. **New attack type**: add a role to `MINER_ATTACK_TYPES`, a quality multiplier, a detectability value, and any special scoring behavior.
2. **New consensus rule**: add a mode to `CONSENSUS_MODES` and a branch in `yuma_consensus` or a sibling function.
3. **More calibration heuristics**: map observed incentive statistics to attack strength, not only population and stake.
4. **New gate preset**: add a `GateThresholds` entry to `GATE_PRESETS`; the CLI, action, and report pick it up without further wiring.
5. **New interaction pair**: add the single-role and combined scenarios to `SCENARIOS` and the pair to `PAIRS`; keep the attacker count constant so the comparison stays valid.
6. **Report sections**: add SVG panels in `report.py`; keep all assets inline.
7. **Measured attack adapters**: `incentive_ci.py` handles real Incentive CI JSON (plain list and schema wrapper); extend `_load_measured_overrides` in `cli.py` to auto-detect another harness's schema.
8. **Sensitivity axes**: add an axis to `run_sensitivity` in `sensitivity.py`; record `applicable = False` when the base config does not use the lever.

## Testing strategy

- Unit tests for config validation, weighted median, Gini, snapshot parsing,
  calibration, real stake-vector handling, row normalization, all-zero consensus
  and `nobody paid`, miner-stake weighting and the stake-neutral default,
  negative ROI and one-time cost, per-attack overrides, multi-seed uncertainty,
  measured calibration input, Incentive CI JSON conversion (real `sn13` fixture
  and schema wrapper), and sensitivity sweep.
- Determinism test: same seed, identical `to_dict()`; multi-seed deterministic.
- Bounded-metric test: all rates stay in [0, 1].
- Report test: HTML is self-contained, contains no `http://` or `https://`
  references, and includes the gate verdict and top leaking UIDs.
- CLI integration test: `redteam run` writes both outputs.
- Gate tests: pass and fail exit codes, exact-threshold boundaries, one-step
  over-threshold cases, preset overrides, JSON output, and `--list-presets`.
- Interaction tests: all seven scenarios present, combined scenarios keep the
  attacker count at 12, verdicts stay in the legal set, Markdown contains the
  tables and method, and the matrix is deterministic.
- Action and CI smoke tests: the preset list, a positive smoke check that the
  stake-neutral demo passes stock `permissive`, a negative smoke check that the
  demo fails `balanced` with exit 1, an explicit threshold-override green path,
  the interaction matrix, and the composite action with `preset: permissive`.

The CI workflow runs the suite on Python 3.11 and 3.12, then performs a short CLI smoke run.

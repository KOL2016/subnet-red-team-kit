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
     scoring.update_detection()
     scoring.score_round()          -> validator x miner matrix
     consensus.yuma_consensus()     -> normalized miner weights
     consensus.consensus_deviation()
     scoring.compute_rewards()      -> gross rewards + attack ROI
     scoring.compute_round_metrics()
      |
      v
metrics.summarize_rounds()  -> means + bootstrap CI
      |
      v
report.write_json() + report.write_html()
```

## Module responsibilities

| Module | Responsibility | Key invariant |
|---|---|---|
| `config.py` | Parse TOML/JSON, validate every field, expose defaults | Invalid configs fail before any random draw |
| `models.py` | Dataclasses for miners, validators, rounds, results | `to_dict()` is JSON-serializable |
| `attacks.py` | Build populations and assign attack parameters | UIDs are contiguous; stakes are normalized |
| `consensus.py` | Weighted median, Yuma-style aggregation, Gini | Consensus sums to 1 for non-empty miners |
| `scoring.py` | Detection, validator score matrix, reward accounting | Scores are clipped to [0, 1] |
| `simulator.py` | Loop and result assembly | Same seed + config = same output |
| `metrics.py` | Aggregation and bootstrap intervals | CI bounds bracket the mean in practice |
| `report.py` | JSON and self-contained HTML | HTML has no external network dependency |
| `snapshot.py` | Read-only metagraph normalization, summary, and config calibration | Missing fields fail loudly; zero-stake neurons are excluded |
| `cli.py` | Argument parsing and exit codes | Config errors return 2, runtime errors return 1 |

## Determinism

Every random draw comes from one `random.Random(seed)` instance created at the start of `run_simulation`. Population construction consumes draws first, then each round consumes draws in a fixed order. Bootstrap resampling uses a separate `random.Random(config.seed)` so it does not perturb the simulation stream.

Consequence: the same config and seed produce byte-identical `result.json`. This is required for CI regression tests.

## Consensus model

For each miner `j`:

1. Collect validator scores `s_ij`.
2. Compute the stake-weighted median `m_j = weighted_median(s_ij, stake_i)`.
3. Clip each score to `min(s_ij, m_j)`.
4. Aggregate `w_j = sum_i(stake_i * clipped_ij) / sum_i(stake_i)`.
5. Normalize `w_j` so all miner weights sum to 1.

The weighted median is computed by sorting scores and walking cumulative stake until half the total stake is reached. Ties are resolved by sort order; this is deterministic.

This captures the core Yuma intuition: a small group of validators cannot unilaterally inflate a miner above the median, and excess weight is clipped. It does **not** model bonds, dividends, permits, or the exact integer arithmetic used on-chain.

## Reward accounting

Gross reward for miner `j` is the normalized consensus weight `w_j`.

For attackers only, net reward is `max(0, w_j - registration_cost)`. Attack ROI is:

```text
sum_j max(0, w_j - registration_cost) / (registration_cost * number_of_attackers)
```

If `registration_cost` is zero, ROI falls back to 1.0 when any attacker earns a positive net reward, else 0.0. That avoids division by zero and keeps JSON finite.

## Population model

- Honest miner quality: `N(quality_mean, quality_std)`, clipped to [0, 1].
- Attacker quality: role multiplier applied to a fresh honest draw.
- Stake: normalized power law with exponent `stake_alpha`; higher alpha means more concentration.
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

## Performance

The core loop is O(rounds × validators × miners). With 200 rounds, 16 validators, and 128 miners, that is about 410k score entries per run. On a laptop this completes in well under a second. The bootstrap adds 800 resamples per metric over rounds, which is negligible.

No parallelism is needed. That is a feature: a reviewer can read the whole pipeline in one sitting.

## Testing strategy

- Unit tests for config validation, weighted median, Gini, snapshot parsing,
  calibration, and real stake-vector handling.
- Determinism test: same seed, identical `to_dict()`.
- Bounded-metric test: all rates stay in [0, 1].
- Report test: HTML is self-contained, contains no `http://` or `https://`
  references, and includes the gate verdict and top leaking UIDs.
- CLI integration test: `redteam run` writes both outputs.
- Gate tests: pass and fail exit codes, exact-threshold boundaries, one-step
  over-threshold cases, preset overrides, JSON output, and `--list-presets`.
- Interaction tests: all seven scenarios present, combined scenarios keep the
  attacker count at 12, verdicts stay in the legal set, Markdown contains the
  tables and method, and the matrix is deterministic.
- Action and CI smoke tests: the preset list, the gate, the interaction matrix,
  and the composite action with `preset: permissive`.

The CI workflow runs the suite on Python 3.11 and 3.12, then performs a short CLI smoke run.

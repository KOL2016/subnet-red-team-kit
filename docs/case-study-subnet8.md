# Case study: Bittensor mainnet subnet 8 at block 9,678,454 (v0.3.3)

This is a real-data calibration, not a synthetic demo. The input is a read-only
metagraph snapshot exported from Bittensor mainnet (`finney`) with the official
SDK. No keys, signatures, or chain writes are involved. The snapshot schema and
integration surfaces are documented in [interoperability.md](interoperability.md).

> **v0.3.3 correction (2026-12-26).** Swift Bot Labs' post-trial review
> ([Issue #1](https://github.com/KOL2016/subnet-red-team-kit/issues/1)) showed
> that a miner's own stake does not change its payout on chain, and that many
> paid miners have zero stake. `miner_stake_weight` therefore now defaults to
> `0.0` (stake-neutral). All primary numbers below were regenerated with that
> default. The former v0.3.1 `miner_stake_weight = 1.0` numbers are retained in
> a dedicated ablation section; they are **not** the default model.
>
> Reports: [v0.3.3 seed-42 report](https://kol2016.github.io/subnet-red-team-kit/reports/v033-subnet8-report.html) ·
> [v0.3.3 20-seed report](https://kol2016.github.io/subnet-red-team-kit/reports/v033-subnet8-20seeds-report.html) ·
> [v0.3.1 `w = 1.0` ablation report](https://kol2016.github.io/subnet-red-team-kit/reports/v031-subnet8-report.html)
>
> **v0.5.0 model update (2026-12-28).** Model semantics changed (copy-best
> plagiarist, metadata-only immunity, `strength` on quality; see
> [`model-boundaries.md`](model-boundaries.md)). The tables on this page are
> v0.4.x-model numbers. v0.5.0 reruns live in `reports/v050-subnet8*`; seed 42
> gives attacker share `6.76%` (capture `0.333`), detection `49.52%`, ROI
> `0.300`; the 20-seed mean is `7.02%` with a 95% cross-seed range of
> `[6.75%, 7.30%]`. The strict gate still fails only detection.

## Snapshot

| Field | Value |
|---|---|
| Network | `finney` |
| NetUID | `8` |
| Block | `9,678,454` |
| Exported at | `2026-12-08T16:01:17Z` |
| Exporter | `bittensor-sdk 11.3.8` |
| Registered neurons | 256 |
| Nonzero-stake miners | 128 |
| Nonzero-stake validators | 16 |
| Total alpha stake | 3,732,650.56 |
| Validator share of total stake | 99.977% |
| Miner share of total stake | 0.023% |

Stake concentration is extreme, especially among the 128 miners:

| Metric | Value |
|---|---:|
| Gini, all neurons | 0.9874 |
| Gini, nonzero miners | 0.9366 |
| Gini, validators | 0.7996 |
| Top 1 stake share | 47.07% |
| Top 5 stake share | 95.24% |
| Top 10 stake share | 99.28% |

The top holder is a validator with 47.07% of total subnet alpha stake. The top
five holders control 95.24%. Miner stake is small relative to the subnet total
but highly unequal among miners; in the miner vector one miner holds 360.77
units while the median miner holds a fraction of a unit.

## Calibration

`redteam calibrate` keeps the observed nonzero-stake population and writes a
runnable config:

```bash
python3 -m redteam calibrate \
  --snapshot examples/snapshot_subnet8.json \
  --out examples/subnet8_calibrated.json \
  --rounds 200 \
  --seed 42
```

The calibrated run uses:

- 128 miners and 16 validators;
- 26 attacker miners: 6 lazy, 4 plagiarist, 8 Sybil, 4 colluder, 4 spammer;
- 2 colluding validators and 2 weight-copying validators (15% + 15% of 16);
- 200 rounds, seed 42, default `miner_stake_weight = 0.0` (stake-neutral);
- the observed miner and validator stake vectors, normalized within each group.

The observed stakes are still shuffled across roles with the run seed
(`stake_assignment = "shuffle"`), preserving provenance while avoiding a claim
that a specific public UID is an attacker. Under the stake-neutral default the
shuffle no longer changes rewards through miner stake, so seed variation comes
from quality draws and role assignment, not stake assignment.

## Primary result (seed 42, default `w = 0.0`)

| Metric | Mean | 95% round CI |
|---|---:|---:|
| Attacker reward share | 8.67% | [8.42%, 8.94%] |
| Honest reward share | 91.33% | [91.08%, 91.58%] |
| Capture ratio | 0.4267 | [0.4145, 0.4394] |
| Gini of rewards | 0.2222 | [0.2195, 0.2248] |
| Detection rate | 39.87% | [38.15%, 41.54%] |
| False-positive rate | 0.66% | [0.55%, 0.78%] |
| Attack ROI | 0.6667 | [0.6222, 0.7136] |

Payout status: `paid` (0 rounds with nobody paid). Per-role table:

| Role | UIDs | Last-round share of subnet | Mean detection over all rounds | Last-round detection |
|---|---:|---:|---:|---:|
| colluder | 4 | 2.47% | 47.38% | 25.00% |
| lazy | 6 | 0.70% | 28.25% | 66.67% |
| plagiarist | 4 | 1.12% | 52.88% | 75.00% |
| spammer | 4 | 0.63% | 32.50% | 50.00% |
| sybil | 8 | 2.67% | 42.00% | 37.50% |

Attackers hold 20.31% of miner UIDs but receive 8.67% of rewards: capture ratio
0.427, well below 1.0. ROI is 0.667, below break-even under the one-time-cost
definition. The per-role share column is a single-round snapshot; the detection
column reports the mean over all rounds to avoid last-round bias.

## Cross-seed uncertainty

Running `--seeds 20` confirms the result is no longer seed-sensitive:

```bash
python3 -m redteam run \
  --config examples/subnet8_calibrated.json \
  --out reports/case_subnet8_20seeds \
  --seeds 20
```

| Metric | Mean of 20 seeds | 95% cross-seed range |
|---|---:|---:|
| Attacker reward share | 8.73% | [8.36%, 9.07%] |
| Capture ratio | 0.4296 | [0.4117, 0.4466] |
| Gini of rewards | 0.2155 | [0.2060, 0.2244] |
| Detection rate | 38.67% | [37.63%, 40.00%] |
| False-positive rate | 0.68% | [0.57%, 0.81%] |
| Attack ROI | 0.6783 | [0.6080, 0.7445] |

Per-seed attacker reward share (seeds 42–61):

| Seed | Share | Seed | Share | Seed | Share | Seed | Share |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 42 | 8.67% | 47 | 8.87% | 52 | 8.29% | 57 | 8.44% |
| 43 | 9.03% | 48 | 8.45% | 53 | 8.60% | 58 | 8.76% |
| 44 | 8.69% | 49 | 8.95% | 54 | 8.70% | 59 | 8.66% |
| 45 | 8.79% | 50 | 9.07% | 55 | 8.46% | 60 | 9.07% |
| 46 | 9.03% | 51 | 8.79% | 56 | 8.52% | 61 | 8.71% |

The observed min–max across seeds is `8.29%–9.07%`; the 95% percentile range is
`8.36%–9.07%`. The narrow spread is expected when miner stake does not enter
the reward formula.

## Explicit ablation: `miner_stake_weight = 1.0`

Setting `miner_stake_weight = 1.0` turns on the linear miner-stake overlay:

```text
factor_j = (1 - w) + w * n * stake_j / sum_k stake_k
```

This is an opt-in experiment, not the default model. Re-running the same
snapshot with `miner_stake_weight = 1.0` gives the former v0.3.1 numbers:

| Configuration | Attacker share | Capture ratio | Detection | Attack ROI | Gini |
|---|---:|---:|---:|---:|---:|
| v0.3.3 default (`w = 0.0`), seed 42 | 8.67% | 0.427 | 39.87% | 0.667 | 0.2222 |
| Ablation `w = 1.0`, seed 42 | 28.92% | 1.424 | 39.87% | 4.561 | 0.9245 |
| Ablation `w = 1.0`, 20-seed mean | 10.81% | 0.532 | 38.67% | 1.078 | — |
| Ablation `w = 1.0`, 20-seed share range | [0.41%, 34.87%] | — | — | — | — |

Under `w = 1.0`, shuffling roles over the heavy-tailed miner-stake distribution
occasionally hands a large stake to an attacker, producing a bimodal seed
distribution and a much wider 20-seed range. That sensitivity is real for the
ablation formula; it is no longer a property of the default model. A subnet
that deliberately ties emissions to miner stake should run this ablation
explicitly and report which setting it used.

## Stress scenarios (seed 42, 200 rounds, default `w = 0.0`)

| Scenario | Attacker share | Capture ratio | Detection | Attack ROI |
|---|---:|---:|---:|---:|
| Real subnet 8, randomized role assignment (primary) | 8.67% | 0.427 | 39.87% | 0.667 |
| Real subnet 8, largest stakes assigned to attackers | 9.15% | 0.451 | 38.60% | 0.760 |
| Real subnet 8, 50% validator collusion + largest stakes | 9.20% | 0.453 | 36.88% | 0.769 |
| Synthetic 128-miner / 16-validator control | 8.61% | 0.424 | 39.19% | 0.657 |

Because miner stake is not in the default payout, giving the largest stakes to
attackers barely moves the result (`9.15%` vs `8.67%`), and the synthetic
control lands close to the real snapshot (`8.61%` vs `8.67%`). Adding 50%
validator collusion moves share only to `9.20%` because validator consensus
weight still differs from miner stake; detection falls to `36.88%`.

The same stress configs under the `w = 1.0` ablation reached `92.06%`
(largest-stakes), `92.67%` (validator collusion + largest stakes), and `64.83%`
(synthetic). Those figures illustrate why the old default was misleading: the
stake overlay, not the observed consensus behavior alone, drove the extreme
capture.

![Subnet 8 v0.3.3 metrics chart](case-subnet8-metrics-v033.png)

## Gate verdict on the primary run

```bash
python3 scripts/check_gate.py reports/case_subnet8/result.json \
  --max-attacker-share 0.10 \
  --max-capture-ratio 0.80 \
  --min-detection-rate 0.60 \
  --max-attack-roi 1.00
```

Output:

```text
gate preset: custom
[PASS] Attacker reward share: 8.67% <= 10.00%
[PASS] Capture ratio: 0.427x <= 0.800x
[FAIL] Detection rate: 39.87% >= 60.00%
[PASS] Attack ROI: 0.667x <= 1.000x
verdict: FAIL - 1 of 4 applicable checks outside policy
1 gate(s) failed
```

The primary run now passes share, capture, and ROI under the strict policy and
fails only detection. The `balanced` preset also fails only detection
(`39.87%` vs `45%`). A valid gate result can still be FAIL; the tool's purpose is
to surface the remaining leak, not to make a design look green.

## Reproduce

```bash
# 1. Export a fresh snapshot (optional dependency: pip install bittensor)
python3 scripts/export_metagraph.py --netuid 8 --out examples/snapshot_subnet8.json

# 2. Summarize the population
python3 -m redteam snapshot --input examples/snapshot_subnet8.json

# 3. Calibrate a runnable config (default miner_stake_weight = 0.0)
python3 -m redteam calibrate \
  --snapshot examples/snapshot_subnet8.json \
  --out examples/subnet8_calibrated.json \
  --rounds 200 \
  --seed 42

# 4. Run the simulation, single seed and cross-seed
python3 -m redteam run --config examples/subnet8_calibrated.json --out reports/case_subnet8
python3 -m redteam run --config examples/subnet8_calibrated.json --out reports/case_subnet8_20seeds --seeds 20

# 5. Inspect the self-contained report
xdg-open reports/case_subnet8/report.html
```

The stress-test configs are:

- `examples/subnet8_top_attackers.json` — largest stakes assigned to attackers.
- `examples/subnet8_validator_capture.json` — 50% validator collusion, 10% weight copiers, largest stakes to attackers.
- `examples/subnet8_synthetic.json` — same-size synthetic control.

To reproduce the `w = 1.0` ablation, add `"miner_stake_weight": 1.0` to a copy
of the calibrated config and rerun the same commands.

## Boundaries

- This is a point-in-time snapshot. Mainnet stake changes every block.
- Miner and validator labels come from `validator_permit`; zero-stake neurons are excluded from the calibrated population.
- The simulator normalizes miner stake and validator stake separately. It does not model alpha/TAO conversion, Yuma bonds, owner cut, pending permit queues, or a subnet's own scoring code.
- Miner stake enters reward accounting only when `miner_stake_weight > 0`; the default `0.0` is stake-neutral. The linear overlay is a modeling choice, not a claim that mainnet rewards are linear in stake.
- The attack role assignment is deterministic given the seed, but it is not a claim about any specific UID's behavior.
- Cross-seed ranges reflect role-to-stake assignment and quality draws; they are not confidence intervals for mainnet emissions.
- These numbers are a model output, not a prediction of mainnet emissions or a guarantee that a design is safe.
# Case study: Bittensor mainnet subnet 8 at block 9,678,454 (v0.3.1)

This is a real-data calibration, not a synthetic demo. The input is a read-only
metagraph snapshot exported from Bittensor mainnet (`finney`) with the official
SDK. No keys, signatures, or chain writes are involved. The snapshot schema and
integration surfaces are documented in [interoperability.md](interoperability.md).

> **v0.3.1 correction.** The earlier version of this case study was produced by a
> model that ignored miner stake (`miner_stake_weight` did not exist). v0.3.1
> weights miner rewards by miner stake by default (`miner_stake_weight = 1.0`),
> normalizes validator rows before consensus, charges registration cost once,
> and reports cross-seed uncertainty. Every number below was regenerated on the
> corrected model. The old `8.67%` headline is reproduced only as an explicit
> `miner_stake_weight = 0.0` ablation (`8.67%` on seed 42), which confirms the
> fix is active and shows why the old headline was incomplete.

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
- 200 rounds, seed 42, `miner_stake_weight = 1.0`;
- the observed miner and validator stake vectors, normalized within each group.

The observed stakes are shuffled across roles with the run seed
(`stake_assignment = "shuffle"`). This preserves the distribution while avoiding
a claim that a specific public UID is an attacker. It also means each seed draws
a different role-to-stake assignment, which is the main source of seed
variation reported below.

## Primary result (seed 42)

| Metric | Mean | 95% round CI |
|---|---:|---:|
| Attacker reward share | 28.92% | [26.76%, 31.14%] |
| Honest reward share | 71.08% | [69.01%, 73.25%] |
| Capture ratio | 1.4235 | [1.3205, 1.5289] |
| Gini of rewards | 0.9245 | [0.9235, 0.9255] |
| Detection rate | 39.87% | [38.15%, 41.54%] |
| False-positive rate | 0.66% | [0.55%, 0.78%] |
| Attack ROI | 4.561 | [4.152, 4.953] |

Payout status: `paid` (0 rounds with nobody paid). Per-role table:

| Role | UIDs | Last-round share of subnet | Mean detection over all rounds | Last-round detection |
|---|---:|---:|---:|---:|
| colluder | 4 | 22.27% | 47.38% | 25.00% |
| lazy | 6 | 0.00% | 28.25% | 66.67% |
| plagiarist | 4 | 0.07% | 52.88% | 75.00% |
| spammer | 4 | 0.04% | 32.50% | 50.00% |
| sybil | 8 | 0.14% | 42.00% | 37.50% |

`colluder` is the only role still receiving material reward at the end of the
run: it holds 4 of 128 miner UIDs (3.1%) but 22.27% of the last-round reward
pool. The per-role share column is a single-round snapshot; the detection column
now reports the mean over all rounds to avoid the last-round bias Issue #1
identified.

## Cross-seed uncertainty (the headline is not seed 42)

Running `--seeds 20` changes the interpretation:

```bash
python3 -m redteam run \
  --config examples/subnet8_calibrated.json \
  --out reports/case_subnet8_20seeds \
  --seeds 20
```

| Metric | Mean of 20 seeds | 95% cross-seed range |
|---|---:|---:|
| Attacker reward share | 10.81% | [0.41%, 34.87%] |
| Capture ratio | 0.532 | [0.020, 1.717] |
| Gini of rewards | 0.941 | [0.919, 0.951] |
| Detection rate | 38.67% | [37.63%, 40.00%] |
| False-positive rate | 0.68% | [0.57%, 0.81%] |
| Attack ROI | 1.078 | [-0.922, 5.706] |

Per-seed attacker reward share (seeds 42–61):

| Seed | Share | Seed | Share | Seed | Share | Seed | Share |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 42 | 28.92% | 47 | 1.58% | 52 | 3.43% | 57 | 28.24% |
| 43 | 0.90% | 48 | 1.14% | 53 | 0.27% | 58 | 8.65% |
| 44 | 29.31% | 49 | 0.56% | 54 | 3.12% | 59 | 16.45% |
| 45 | 2.90% | 50 | 7.65% | 55 | 1.67% | 60 | 1.73% |
| 46 | 34.72% | 51 | 35.01% | 56 | 6.44% | 61 | 3.42% |

The distribution is bimodal: in most seeds attackers hold small miner stakes and
earn about 0.3%–8%; in a cluster of seeds they hold one of the large miner
stakes and capture 28%–35%, and attack ROI swings from about `-0.95` (a loss) to
`+5.73`. Reporting only seed 42, or only a round-to-round CI, would hide this.
This is why v0.3.1 adds `--seeds N` and labels the uncertainty scope.

## Why the result moves: miner stake overlay ablation

Setting `miner_stake_weight = 0.0` removes the miner-stake multiplier and
reproduces the old consensus-only accounting:

| Configuration | Attacker share | Capture ratio | Detection | Attack ROI | Gini |
|---|---:|---:|---:|---:|---:|
| v0.3.1 default (`miner_stake_weight = 1.0`), seed 42 | 28.92% | 1.424 | 39.87% | 4.561 | 0.9245 |
| Ablation `miner_stake_weight = 0.0`, seed 42 | 8.67% | 0.427 | 39.87% | 0.667 | 0.2222 |
| Ablation `miner_stake_weight = 0.0`, 20 seeds mean | 8.73% | 0.430 | 38.67% | 0.678 | — |

The ablation confirms three things: (1) the old report was a
`miner_stake_weight = 0` model; (2) the corrected default materially changes
which designs look safe; (3) the consensus-only model was stable across seeds
(8.36%–9.07%), while the stake-weighted model is not. A subnet whose emissions
allow one miner stake to dominate must test that concentration path explicitly.

Note on ROI: the earlier v0.3.0 case study reported `1.068` at `8.67%` attacker
share. That used the old per-round cost accounting. Under the corrected one-time
cost definition, the same `8.67%` share gives ROI `(0.0867 − 0.052) / 0.052 =
0.667`, i.e. below the strict `1.0` bar. The old number is not comparable.

## Stress scenarios (seed 42, 200 rounds)

| Scenario | Attacker share | Capture ratio | Detection | Attack ROI |
|---|---:|---:|---:|---:|
| Real subnet 8, randomized role assignment (primary) | 28.92% | 1.424 | 39.87% | 4.561 |
| Real subnet 8, largest stakes assigned to attackers | 92.06% | 4.532 | 38.60% | 16.704 |
| Real subnet 8, 50% validator collusion + largest stakes | 92.67% | 4.562 | 36.88% | 16.822 |
| Synthetic 128-miner / 16-validator control | 64.83% | 3.192 | 39.19% | 11.467 |

The synthetic control uses the same population size, attack mix, seed, and
rounds, but a power-law stake distribution (`stake_alpha = 1.6`) instead of the
observed stakes. Under the stake-weighted model it no longer lands near the
real randomized run (`64.83%` vs `28.92%`): the real subnet 8 miner-stake
distribution is far more concentrated than the synthetic power law, so the
synthetic control is not a conservative stand-in when miner stake drives
rewards.

The largest-stake stress test reaches 92.06% attacker capture and ROI 16.70; a
50% validator collusion variant moves it only to 92.67% and 16.82 because
miner-stake concentration already dominates. The stress results show the model
is not "resilient" in the way the pre-fix case study claimed; they show that
stake concentration is the primary risk path.

> `docs/case-subnet8-metrics.png` predates v0.3.1 and shows old values. Treat
> the tables above as authoritative until the chart is regenerated.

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
[FAIL] attacker_reward_share=0.2892 <= 0.1000
[FAIL] capture_ratio=1.4235 <= 0.8000
[FAIL] detection_rate=0.3987 >= 0.6000
[FAIL] attack_roi=4.5607 <= 1.0000
4 gate(s) failed
```

The primary run fails all four strict checks. That is a valid outcome: the
tool's purpose is to surface a leak before launch, not to make a design look
green. The old narrative ("passes share and capture, fails detection and ROI")
belonged to the consensus-only ablation.

## Reproduce

```bash
# 1. Export a fresh snapshot (optional dependency: pip install bittensor)
python3 scripts/export_metagraph.py --netuid 8 --out examples/snapshot_subnet8.json

# 2. Summarize the population
python3 -m redteam snapshot --input examples/snapshot_subnet8.json

# 3. Calibrate a runnable config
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

## Boundaries

- This is a point-in-time snapshot. Mainnet stake changes every block.
- Miner and validator labels come from `validator_permit`; zero-stake neurons are excluded from the calibrated population.
- The simulator normalizes miner stake and validator stake separately. It does not model alpha/TAO conversion, Yuma bonds, owner cut, pending permit queues, or a subnet's own scoring code.
- Miner stake now enters reward accounting through a linear `miner_stake_weight` multiplier (default `1.0`). This is a modeling choice, not a claim that mainnet rewards are linear in stake; change the weight to test alternatives.
- The attack role assignment is deterministic given the seed, but it is not a claim about any specific UID's behavior.
- Cross-seed ranges reflect role-to-stake assignment and quality draws; they are not confidence intervals for mainnet emissions.
- These numbers are a model output, not a prediction of mainnet emissions or a guarantee that a design is safe.
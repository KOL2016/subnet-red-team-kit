# Case study: Bittensor mainnet subnet 8 at block 9,678,454

This is a real-data calibration, not a synthetic demo. The input is a read-only
metagraph snapshot exported from Bittensor mainnet (`finney`) with the official
SDK. No keys, signatures, or chain writes are involved. The snapshot schema and
integration surfaces are documented in [interoperability.md](interoperability.md).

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

Stake concentration is extreme:

| Metric | Value |
|---|---:|
| Gini, all neurons | 0.9874 |
| Gini, nonzero miners | 0.9366 |
| Gini, validators | 0.7996 |
| Top 1 stake share | 47.07% |
| Top 5 stake share | 95.24% |
| Top 10 stake share | 99.28% |

The top holder is a validator with 47.07% of total subnet alpha stake. The top
five holders control 95.24%. Miner stake is small in absolute terms and highly
unequal among miners, but it is only 0.023% of the subnet total.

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
- 200 rounds, seed 42;
- the observed miner and validator stake vectors, normalized within each group.

The observed stakes are shuffled across roles with the run seed. This preserves
the distribution while avoiding a claim that a specific public UID is an
attacker.

## Results

Primary run (`stake_assignment = shuffle`):

| Metric | Mean | 95% CI |
|---|---:|---:|
| Attacker reward share | 8.67% | [8.42%, 8.94%] |
| Honest reward share | 91.33% | [91.08%, 91.58%] |
| Capture ratio | 0.4267 | [0.4146, 0.4394] |
| Gini of rewards | 0.2222 | [0.2195, 0.2248] |
| Detection rate | 39.87% | [38.15%, 41.54%] |
| False-positive rate | 0.66% | [0.55%, 0.78%] |
| Attack ROI | 1.068 | [1.036, 1.100] |

Per-role final-round reward share:

| Role | UIDs | Final share | Final detection |
|---|---:|---:|---:|
| colluder | 4 | 2.47% | 25.00% |
| lazy | 6 | 0.70% | 66.67% |
| plagiarist | 4 | 1.13% | 75.00% |
| spammer | 4 | 0.63% | 50.00% |
| sybil | 8 | 2.67% | 37.50% |

These per-role numbers are the last round, not the 200-round mean. They sum to
7.60% in the final round, below the 200-round mean of 8.67%. They are useful for
seeing which role is still leaking at the end of the run, not for reconstructing
the mean.

## Sensitivity checks

| Scenario | Attacker share | Capture ratio | Detection | Attack ROI |
|---|---:|---:|---:|---:|
| Real subnet 8, randomized role assignment | 8.67% | 0.427 | 39.87% | 1.068 |
| Real subnet 8, largest stakes assigned to attackers | 9.15% | 0.451 | 38.60% | 1.142 |
| Real subnet 8, 50% validator collusion + largest stakes | 9.20% | 0.453 | 36.88% | 1.138 |
| Synthetic 128-miner / 16-validator control | 8.62% | 0.424 | 39.19% | 1.049 |

The synthetic control uses the same population size, attack mix, seed, and
rounds, but a power-law stake distribution (`stake_alpha = 1.6`) instead of the
observed stakes. It lands within 0.05 percentage points of the real randomized
run. At this attack mix, the aggregate result is driven more by attack quality
and detection than by stake concentration alone.

The largest-stake stress test raises attack ROI from 1.068 to 1.142. A 50%
validator collusion variant raises it only to 1.138. In this model, the
stake-weighted median with excess-weight clipping is resilient to the tested
collusion pattern; it does not follow that the mechanism is safe under every
collusion structure.

![Attack pressure across four subnet 8 scenarios](case-subnet8-metrics.png)

## Reading the result

The important number is not that attackers capture 8.67% of rewards. It is that
they capture 8.67% with 20.31% of miner UIDs, so the capture ratio is 0.427:
attackers are under-rewarded per UID. Yet the modeled attack ROI is 1.068, just
above break-even after the per-UID registration cost. A design can therefore
look "robust" on reward share while still paying attackers to show up.

The strict gate makes that visible:

```bash
python3 scripts/check_gate.py reports/case_subnet8/result.json \
  --max-attacker-share 0.10 \
  --max-capture-ratio 0.80 \
  --min-detection-rate 0.60 \
  --max-attack-roi 1.00
```

Output:

```text
[PASS] attacker_reward_share=0.0867 <= 0.1000
[PASS] capture_ratio=0.4267 <= 0.8000
[FAIL] detection_rate=0.3987 >= 0.6000
[FAIL] attack_roi=1.0680 <= 1.0000
2 gate(s) failed
```

The design passes the share and capture checks but fails detection and ROI. That
is a more useful review outcome than a single "pass" or "fail".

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

# 4. Run the simulation
python3 -m redteam run \
  --config examples/subnet8_calibrated.json \
  --out reports/case_subnet8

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
- The simulator normalizes miner stake and validator stake separately. It does not model alpha/TAO conversion, Yuma bonds, owner cut, or pending permit queues.
- The attack role assignment is deterministic given the seed, but it is not a claim about any specific UID's behavior.
- These numbers are a model output, not a prediction of mainnet emissions or a guarantee that a design is safe.

# Sensitivity sweep — demo-subnet-a

Rounds: 200 · seeds: 1 · CI scope: round-to-round

Each row changes one parameter while keeping the rest of the configuration fixed. The gate column uses the `balanced` preset.

Base: attacker share 45.19%, capture 1.112x, detection 39.15%, ROI 7.690x.

## registration_cost

One-time attacker registration cost per UID (amortized over the run).

| Value | Attacker share | Capture | Detection | Attack ROI | Gate |
|---:|---:|---:|---:|---:|:---:|
| 0.0 | 45.19% | 1.112x | 39.15% | 1.000x | FAIL |
| 0.001 | 45.19% | 1.112x | 39.15% | 16.379x | FAIL |
| 0.002 | 45.19% | 1.112x | 39.15% | 7.690x | FAIL |
| 0.004 | 45.19% | 1.112x | 39.15% | 3.345x | FAIL |
| 0.01 | 45.19% | 1.112x | 39.15% | 0.738x | FAIL |
| 0.02 | 45.19% | 1.112x | 39.15% | -0.131x | FAIL |
| 0.2 | 45.19% | 1.112x | 39.15% | -0.913x | FAIL |

## detector_sensitivity

Base probability that a detector flags a detectable attacker.

| Value | Attacker share | Capture | Detection | Attack ROI | Gate |
|---:|---:|---:|---:|---:|:---:|
| 0.0 | 60.75% | 1.495x | 0.00% | 10.683x | FAIL |
| 0.25 | 55.27% | 1.360x | 15.71% | 9.628x | FAIL |
| 0.5 | 50.60% | 1.245x | 27.75% | 8.730x | FAIL |
| 0.7 | 45.19% | 1.112x | 39.15% | 7.690x | FAIL |
| 1.0 | 34.28% | 0.844x | 56.08% | 5.592x | FAIL |

## attacker_share

Scale all attacker counts by this factor while keeping miner count fixed.

| Value | Attacker share | Capture | Detection | Attack ROI | Gate |
|---:|---:|---:|---:|---:|:---:|
| 0.5 | 42.87% | 2.111x | 40.12% | 15.488x | FAIL |
| 1.0 | 45.19% | 1.112x | 39.15% | 7.690x | FAIL |
| 1.5 | 46.53% | 0.764x | 39.12% | 4.966x | FAIL |
| 2.0 | 46.99% | 0.578x | 38.74% | 3.518x | FAIL |

## colluder_validator_fraction

Share of validators that boost their aligned colluder miners.

> Inactive in the base run: no `colluder` miner is configured, so changing the colluding-validator fraction has no effect.

| Value | Attacker share | Capture | Detection | Attack ROI | Gate |
|---:|---:|---:|---:|---:|:---:|
| 0.0 | 45.19% | 1.112x | 39.15% | 7.690x | FAIL |
| 0.1 | 45.19% | 1.112x | 39.15% | 7.690x | FAIL |
| 0.15 | 45.19% | 1.112x | 39.15% | 7.690x | FAIL |
| 0.2 | 45.19% | 1.112x | 39.15% | 7.690x | FAIL |
| 0.3 | 45.19% | 1.112x | 39.15% | 7.690x | FAIL |
| 0.4 | 45.19% | 1.112x | 39.15% | 7.690x | FAIL |

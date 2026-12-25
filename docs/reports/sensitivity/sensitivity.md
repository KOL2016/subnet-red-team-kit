# Sensitivity sweep — demo-subnet-a

Rounds: 200 · seeds: 1 · CI scope: round-to-round

Each row changes one parameter while keeping the rest of the configuration fixed. The gate column uses the `balanced` preset.

Base: attacker share 20.46%, capture 0.504x, detection 39.15%, ROI 2.935x.

## registration_cost

One-time attacker registration cost per UID (amortized over the run).

| Value | Attacker share | Capture | Detection | Attack ROI | Gate |
|---:|---:|---:|---:|---:|:---:|
| 0.0 | 20.46% | 0.504x | 39.15% | 1.000x | FAIL |
| 0.001 | 20.46% | 0.504x | 39.15% | 6.870x | FAIL |
| 0.002 | 20.46% | 0.504x | 39.15% | 2.935x | FAIL |
| 0.004 | 20.46% | 0.504x | 39.15% | 0.968x | FAIL |
| 0.01 | 20.46% | 0.504x | 39.15% | -0.213x | FAIL |
| 0.02 | 20.46% | 0.504x | 39.15% | -0.606x | FAIL |
| 0.2 | 20.46% | 0.504x | 39.15% | -0.961x | FAIL |

## detector_sensitivity

Base probability that a detector flags a detectable attacker.

| Value | Attacker share | Capture | Detection | Attack ROI | Gate |
|---:|---:|---:|---:|---:|:---:|
| 0.0 | 30.49% | 0.751x | 0.00% | 4.864x | FAIL |
| 0.25 | 26.73% | 0.658x | 15.71% | 4.141x | FAIL |
| 0.5 | 23.65% | 0.582x | 27.75% | 3.549x | FAIL |
| 0.7 | 20.46% | 0.504x | 39.15% | 2.935x | FAIL |
| 1.0 | 14.95% | 0.368x | 56.08% | 1.875x | PASS |

## attacker_share

Scale all attacker counts by this factor while keeping miner count fixed.

| Value | Attacker share | Capture | Detection | Attack ROI | Gate |
|---:|---:|---:|---:|---:|:---:|
| 0.5 | 8.73% | 0.430x | 40.12% | 2.359x | FAIL |
| 1.0 | 20.46% | 0.504x | 39.15% | 2.935x | FAIL |
| 1.5 | 38.19% | 0.627x | 39.12% | 3.896x | FAIL |
| 2.0 | 62.15% | 0.765x | 38.74% | 4.976x | FAIL |

## colluder_validator_fraction

Share of validators that boost their aligned colluder miners.

> Inactive in the base run: no `colluder` miner is configured, so changing the colluding-validator fraction has no effect.

| Value | Attacker share | Capture | Detection | Attack ROI | Gate |
|---:|---:|---:|---:|---:|:---:|
| 0.0 | 20.46% | 0.504x | 39.15% | 2.935x | FAIL |
| 0.1 | 20.46% | 0.504x | 39.15% | 2.935x | FAIL |
| 0.15 | 20.46% | 0.504x | 39.15% | 2.935x | FAIL |
| 0.2 | 20.46% | 0.504x | 39.15% | 2.935x | FAIL |
| 0.3 | 20.46% | 0.504x | 39.15% | 2.935x | FAIL |
| 0.4 | 20.46% | 0.504x | 39.15% | 2.935x | FAIL |

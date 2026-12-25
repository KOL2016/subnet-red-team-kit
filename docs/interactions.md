# Combined-Attack Interaction Lab

Config: `demo-subnet-a` · seed `42` · rounds `200` · model v0.3.1 (`miner_stake_weight = 1.0`).

Every scenario uses 12 attacker miners. Combined scenarios split the same 12 slots 6 + 6, so reward share per attacker is comparable. The numbers below were regenerated after the v0.3.1 miner-stake fix; the pre-fix table was produced by a model where miner stake had no effect and is not comparable.

## Scenarios

| Scenario | Attackers | Reward share | Per-attacker excess | Capture ratio | Detection | ROI |
|---|---:|---:|---:|---:|---:|---:|
| No attackers | 0 | 0.0000 | 0.0000 | 0.000 | 0.000 | 0.000 |
| Sybil only | 12 | 0.0244 | 0.0020 | 0.130 | 0.399 | 0.018 |
| Colluder only | 12 | 0.4228 | 0.0352 | 2.255 | 0.430 | 16.615 |
| Sybil + colluder | 12 | 0.4412 | 0.0368 | 2.353 | 0.406 | 17.385 |
| Plagiarist only | 12 | 0.3083 | 0.0257 | 1.644 | 0.472 | 11.845 |
| Spammer only | 12 | 0.1671 | 0.0139 | 0.891 | 0.327 | 5.964 |
| Plagiarist + spammer | 12 | 0.3862 | 0.0322 | 2.060 | 0.413 | 15.092 |

## Interaction verdicts

| Pair | Expected per attacker | Combined per attacker | Delta | Verdict |
|---|---:|---:|---:|---|
| Sybil + Colluder | 0.0186 | 0.0368 | +1.8136 pp | super-additive (clear) |
| Plagiarist + Spammer | 0.0198 | 0.0322 | +1.2375 pp | super-additive (clear) |

## Reading the verdicts

- **Sybil + Colluder — super-additive (clear).** The combined pair extracts 0.0368 per attacker versus an additive expectation of 0.0186. The colluder ring pulls its validator-backed score up while Sybil UIDs inherit stake-weighted rewards, so the two roles reinforce each other.
- **Plagiarist + Spammer — super-additive (clear).** The combined pair extracts 0.0322 per attacker versus 0.0198 additive. Under the miner-stake overlay, the two roles' combined presence extracts more than either alone.

## Method

Per-attacker excess is attacker reward share divided by attacker count. The expected additive value is the attacker-count-weighted mean of the two single-role scenarios. A +/-2% relative band is treated as additive; effects under 10% relative are labelled weak.

These are model results, not chain measurements. The value of the lab is the direction and relative size of the interaction, not the absolute numbers. ROI uses the v0.3.1 definition: one-time registration cost over a horizon whose total reward pool is 1 unit; `0` is break-even and `1.0` is a 100% return.
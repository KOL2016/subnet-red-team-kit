# Combined-Attack Interaction Lab

Config: `demo-subnet-a` · seed `42` · rounds `200`.

Every scenario uses 12 attacker miners. Combined scenarios split the same 12 slots 6 + 6, so reward share per attacker is comparable.

## Scenarios

| Scenario | Attackers | Reward share | Per-attacker excess | Capture ratio | Detection | ROI |
|---|---:|---:|---:|---:|---:|---:|
| No attackers | 0 | 0.0000 | 0.0000 | 0.000 | 0.000 | 0.000 |
| Sybil only | 12 | 0.0553 | 0.0046 | 0.295 | 0.485 | 1.302 |
| Colluder only | 12 | 0.0839 | 0.0070 | 0.447 | 0.524 | 2.496 |
| Sybil + colluder | 12 | 0.0695 | 0.0058 | 0.371 | 0.520 | 1.898 |
| Plagiarist only | 12 | 0.0980 | 0.0082 | 0.522 | 0.592 | 3.081 |
| Spammer only | 12 | 0.0355 | 0.0030 | 0.190 | 0.417 | 0.481 |
| Plagiarist + spammer | 12 | 0.0665 | 0.0055 | 0.355 | 0.505 | 1.772 |

## Interaction verdicts

| Pair | Expected per attacker | Combined per attacker | Delta | Verdict |
|---|---:|---:|---:|---|
| Sybil + Colluder | 0.0058 | 0.0058 | -0.0003 pp | additive (weak) |
| Plagiarist + Spammer | 0.0056 | 0.0055 | -0.0020 pp | additive (weak) |

## Reading the verdicts

- **Sybil + Colluder — additive (weak).** The combined attack is close to the weighted sum of the single-role runs. The roles compose without a large synergy or interference. The relative effect is under 10%, so treat the direction as a signal rather than a large structural effect.
- **Plagiarist + Spammer — additive (weak).** The combined attack is close to the weighted sum of the single-role runs. The roles compose without a large synergy or interference. The relative effect is under 10%, so treat the direction as a signal rather than a large structural effect.

## Method

Per-attacker excess is attacker reward share divided by attacker count. The expected additive value is the attacker-count-weighted mean of the two single-role scenarios. A +/-2% relative band is treated as additive; effects under 10% relative are labelled weak.

These are model results, not chain measurements. The value of the lab is the direction and relative size of the interaction, not the absolute numbers.

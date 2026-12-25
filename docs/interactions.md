# Combined-Attack Interaction Lab (v0.3.3)

Config: `demo-subnet-a` · default `miner_stake_weight = 0.0` · seed `42` · rounds `200`.

Every scenario uses 12 attacker miners. Combined scenarios split the same 12 slots 6 + 6, so reward share per attacker is comparable.

> **v0.3.3 note.** These numbers were recomputed under the stake-neutral default.
> The earlier v0.3.1 `miner_stake_weight = 1.0` run reported large super-additive
> effects (`+1.8136 pp` for Sybil + colluder, `+1.2375 pp` for plagiarist +
> spammer). Those were an artifact of the stake overlay and are retained only as
> an ablation; under the default both interactions are under the 10% relative
> threshold.

## Scenarios

| Scenario | Attackers | Reward share | Per-attacker excess | Capture ratio | Detection | ROI |
|---|---:|---:|---:|---:|---:|---:|
| No attackers | 0 | 0.0000 | 0.0000 | 0.000 | 0.000 | 0.000 |
| Sybil only | 12 | 0.0751 | 0.0063 | 0.401 | 0.399 | 2.130 |
| Colluder only | 12 | 0.1142 | 0.0095 | 0.609 | 0.430 | 3.757 |
| Sybil + colluder | 12 | 0.0984 | 0.0082 | 0.525 | 0.406 | 3.100 |
| Plagiarist only | 12 | 0.1056 | 0.0088 | 0.563 | 0.472 | 3.401 |
| Spammer only | 12 | 0.0489 | 0.0041 | 0.261 | 0.327 | 1.036 |
| Plagiarist + spammer | 12 | 0.0760 | 0.0063 | 0.406 | 0.413 | 2.169 |

## Interaction verdicts

| Pair | Expected per attacker | Combined per attacker | Delta | Verdict |
|---|---:|---:|---:|---|
| Sybil + Colluder | 0.0079 | 0.0082 | +0.0313 pp | super-additive (weak) |
| Plagiarist + Spammer | 0.0064 | 0.0063 | -0.0101 pp | additive (weak) |

## Reading the verdicts

- **Sybil + Colluder — super-additive (weak).** The combined attack extracts slightly more per attacker than the weighted sum of the single-role runs. The relative effect is under 10%, so treat the direction as a weak signal rather than a large structural effect.
- **Plagiarist + Spammer — additive (weak).** The combined attack is close to the weighted sum of the single-role runs. The roles compose without a large synergy or interference. The relative effect is under 10%.

## Method

Per-attacker excess is attacker reward share divided by attacker count. The expected additive value is the attacker-count-weighted mean of the two single-role scenarios. A +/-2% relative band is treated as additive; effects under 10% relative are labelled weak.

These are model results, not chain measurements. The value of the lab is the direction and relative size of the interaction, not the absolute numbers.

## Ablation reference (`miner_stake_weight = 1.0`, v0.3.1)

With the stake overlay explicitly enabled, the same demo config gave
`+1.8136 pp` (Sybil + colluder) and `+1.2375 pp` (plagiarist + spammer), both
labelled "super-additive (clear)" at the time. That comparison is kept in the
v0.3.1 report archive only to document how strongly the overlay changed the
interaction verdict. It is not a current result and must not be quoted without
the `w = 1.0` label.
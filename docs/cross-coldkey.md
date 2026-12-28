# Cross-coldkey duplicate-submission scenario

Requested by DREAM (@dreamchaser_eth) after AXIOM v2.3: a subnet that caps
emissions per coldkey still leaks when one submission is posted from several
coldkeys. Every copy sits on its own coldkey, so a coldkey-level cap never
fires, and the copies dilute the original author. DREAM's counterfactual had 8
duplicate submissions take about 80% of the pool.

## Reproduce

```bash
python3 scripts/run_cross_coldkey.py \
  --config examples/subnet_a.toml \
  --out reports/v050-cross-coldkey \
  --duplicates 8
```

The script writes `cross-coldkey.json` and `cross-coldkey.md`. All variants use
the same base config (`demo-subnet-a`: 64 miners, 16 validators, 200 rounds,
seed 42); the duplicate variants replace the attack list with 8 `plagiarist`
miners at strength 0.8. Every miner gets its own coldkey, and each plagiarist
copies the best honest miner's quality and submission fingerprint.

## Results (v0.5.0, seed 42, 200 rounds)

| Variant | Duplicates | Cap | Attacker share | Capture ratio | Detection | Attack ROI |
|---|---:|---|---:|---:|---:|---:|
| Single author (reference) | 0 | off | 0.0000 | 0.000 | 0.000 | 0.000 |
| Duplicate coldkeys (no cap) | 8 | off | 0.0630 | 0.504 | 0.613 | 2.940 |
| Duplicate coldkeys (content-addressed cap) | 8 | content_addressed | 0.0000 | 0.000 | 0.613 | -1.000 |

Invariant: with `submission_cap = "content_addressed"` the duplicate coldkeys
earn nothing (the equivalence class keeps one submission's share on its
lowest-UID canonical member); without the cap the same coldkeys earn a share of
the pool and would earn more if detection were weaker. In the demo config the
detector catches a plagiarist with probability `0.70 × 0.85 ≈ 0.60` per round,
so the copies are active only about 39% of the time and their 6.3% share is
close to the 12.5% UID share they hold. Setting `detector_sensitivity = 0.0`
to isolate the duplicate channel moves the undefended variant to `0.1489`
(14.89%); the capped variant stays at `0.0`.

These are model results, not chain measurements. The cap assumes the submission
fingerprint is already canonical (same content normalised, salt and metadata
ignored); computing that fingerprint is the subnet's job. A coldkey-level cap
is a separate layer and is not modeled here. See
[`model-boundaries.md`](model-boundaries.md).

## Credit

Scenario and the cross-coldkey finding: DREAM (@dreamchaser_eth, AXIOM v2.3,
https://github.com/jj199-lab/axiom).
# Cross-Coldkey Duplicate-Submission Scenario

Config: `demo-subnet-a` · seed `42` · rounds `200` · duplicates `8`.

| Variant | Duplicates | Cap | Attacker share | Capture ratio | Detection | ROI |
|---|---:|---|---:|---:|---:|---:|
| Single author (reference) | 0 | off | 0.0000 | 0.000 | 0.000 | 0.000 |
| Duplicate coldkeys (no cap) | 8 | off | 0.0630 | 0.504 | 0.613 | 2.940 |
| Duplicate coldkeys (content-addressed cap) | 8 | content_addressed | 0.0000 | 0.000 | 0.613 | -1.000 |

## Verdict

8 duplicate coldkeys take 6.30% of the reward pool without a cap and 0.00% with the content-addressed cap; the capped class keeps one submission's share on its canonical member.

Invariant holds: `True`.

## Method

All variants share the base config. Duplicate variants add 8 plagiarist miners (strength 0.8); every miner gets its own coldkey, and each plagiarist copies the best honest miner's quality and submission fingerprint. The capped variant sets submission_cap = "content_addressed": identical submission fingerprints form one equivalence class, the class keeps at most its strongest member's share on the lowest-UID canonical member, and the remaining weight is renormalized. A coldkey-level cap is a separate layer and is not modeled.

These are model results, not chain measurements.

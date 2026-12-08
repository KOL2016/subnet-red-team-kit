# Examples

| File | What it is | Expected use |
|---|---|---|
| `subnet_a.toml` | 64 miners, 16 validators, 26 attackers, synthetic power-law stake | Default demo and CI smoke run |
| `subnet_b.toml` | Smaller population with a different attack mix | Config variation and regression test |
| `snapshot_sample.json` | Synthetic 192-neuron snapshot | Snapshot parser test; not a real subnet claim |
| `snapshot_subnet8.json` | Real Bittensor mainnet subnet 8 export, block 9,678,454 | Real-data calibration |
| `subnet8_calibrated.json` | Config generated from the real snapshot | Primary case-study run |
| `subnet8_top_attackers.json` | Real snapshot, largest stakes assigned to attackers | Stress test |
| `subnet8_validator_capture.json` | Real snapshot, 50% validator collusion, 10% weight copiers, largest stakes to attackers | Stress test |
| `subnet8_synthetic.json` | Same-size synthetic control | Shows the result is not an artifact of the real stake curve |

Reproduce the case-study runs:

```bash
python3 -m redteam run --config examples/subnet8_calibrated.json --out reports/case_subnet8
python3 -m redteam run --config examples/subnet8_top_attackers.json --out reports/case_subnet8_top_attackers
python3 -m redteam run --config examples/subnet8_validator_capture.json --out reports/case_subnet8_validator_capture
python3 -m redteam run --config examples/subnet8_synthetic.json --out reports/case_subnet8_synthetic
```

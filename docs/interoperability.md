# Interoperability guide

Subnet Red Team Kit is designed to sit between a subnet's existing tooling and a
pull request. It does not replace a node, a wallet, or a chain indexer. It reads
one snapshot, writes one config and one report, and returns an exit code.

## Three ways to integrate

### 1. CLI

```bash
python3 -m redteam run --config subnet.toml --out reports/redteam
python3 scripts/check_gate.py reports/redteam/result.json --preset balanced

# One command: attach the verdict and fail the job.
python3 -m redteam run --config subnet.toml --out reports/redteam \
  --gate-preset balanced --fail-on-gate
```

The first command writes `result.json` and a self-contained `report.html`. The
second returns exit code 0 on pass and 1 on failure. That is the whole CI
contract. `--preset` can be combined with any of the four threshold flags.

### 2. Python API

```python
from redteam.config import load_config
from redteam.simulator import run_simulation

config = load_config("subnet.toml")
result = run_simulation(config, rounds=200, seed=42)
print(result.summary["attacker_reward_share"]["mean"])
```

`run_simulation` returns a `SimulationResult`. `result.to_dict()` is the same
JSON written by the CLI. No global state, no network, no hidden randomness
outside the seed.

### 3. GitHub Action

```yaml
- uses: KOL2016/subnet-red-team-kit@master
  with:
    config: ci/subnet.toml
    preset: balanced
    # Optional overrides:
    # max-attacker-share: "0.15"
    # max-capture-ratio: "1.00"
    # min-detection-rate: "0.50"
    # max-attack-roi: "2.00"
```

The composite action installs the package, runs the simulation, and calls the
gate. Pin a commit SHA if the policy must be frozen. This repository's CI
smoke-tests the action against `examples/subnet_a.toml` in the `action-smoke`
job.

## Snapshot contract

`redteam snapshot` and `redteam calibrate` accept JSON. Two shapes are
supported.

### Shape A: neuron list

```json
{
  "schema": "subnet-red-team-kit/metagraph-v1",
  "network": "finney",
  "netuid": 8,
  "block": 9678454,
  "tempo": 360,
  "neurons": [
    {
      "uid": 0,
      "stake": 5.572905775,
      "incentive": 0.0,
      "validator_permit": false,
      "active": false
    }
  ]
}
```

### Shape B: parallel arrays

```json
{
  "uids": [0, 1],
  "stake": [5.57, 1756799.28],
  "incentive": [0.0, 0.0],
  "validator_permit": [false, true],
  "active": [false, true]
}
```

### Field mapping

| Snapshot field | Type | Required | Used for |
|---|---|---|---|
| `neurons` | array | one of A/B | Per-neuron records |
| `uids` | array of int | B only | UID identity |
| `stake` | number or array | yes | Population split, stake vectors, concentration |
| `incentive` | number or array | no | Summary only; not used in the simulation |
| `emission` | number or array | no | Preserved per neuron; `emission_gini` and `emission_nonzero_count` in summary (per-block emission rate, less epoch-sensitive than `incentive`) |
| `stake_unit` | string (`"alpha"` or `"tao"`) | no | Top-level stake unit label (`"tao"` on root `netuid = 0`); echoed in summary, defaults to `"alpha"` when absent |
| `validator_permit` | bool or array | yes | Miner/validator split |
| `active` | bool or array | no | Summary count |
| `trust`, `rank`, `consensus`, `dividends` | number or array | no | Preserved in the normalized snapshot |
| `netuid`, `block`, `network`, `tempo` | scalar | no | Config name and metadata |
| `schema` | string | no | Defaults to `subnet-red-team-kit/metagraph-v1` |

Numbers may be plain JSON numbers, numeric strings, or objects with an `alpha`,
`tao`, `value`, `stake`, or `total_stake` key. That covers the common balance
shapes returned by SDK objects after serialization.

## What calibration preserves

`redteam calibrate` keeps:

- the count of nonzero-stake miners and validators;
- the observed miner stake vector and validator stake vector;
- the observed netuid, block, tempo, and source string;
- the default attack mix: 5% lazy, 3% plagiarist, 6% Sybil, 3% colluder, 3%
  spammer, rounded to at least one UID each.

By default, calibration only counts non-permit UIDs with `stake > 0` as miners
and requires at least 2 miners and at least 3 nonzero-stake permit validators.
For testnet subnets where registered non-permit UIDs carry zero on-chain stake,
pass `calibrate --include-zero-stake-miners` (with optional `--zero-stake-floor`)
to include them explicitly; provenance is written to `stake_source` and the
3-validator floor is never relaxed. See
[`case-study-testnet.md`](case-study-testnet.md) for live testnet evidence and
limits (including why `attack_roi` is relative to `registration_cost`).

It does not keep:

- UID identities in the output config (stakes are shuffled by seed);
- pending validator permits;
- alpha/TAO conversion, Yuma bonds, owner cut, or emission history.

That boundary is deliberate. The tool tests an incentive design, not a specific
operator's identity.

## Output contract

`result.json` contains:

- `config`: the resolved config, including stake source and assignment;
- `summary`: mean and 95% bootstrap interval for each metric;
- `rounds`: per-round metrics;
- `per_attack`: final-round share and detection by role;
- `miners`, `validators`: the generated population, including each miner's
  `final_reward`;
- `gate` (optional): preset name, pass/fail, failed count, thresholds, and one
  check per metric when `--gate-preset` is used.

The schema is plain JSON with no custom encoder. Downstream tools can read it
with any JSON parser. `report.html` embeds the same data and has no external
network dependency.

## Limits

- Read-only. The exporter calls the official SDK for public chain state. It does
  not sign, transfer, register, or set weights.
- No wallet and no testnet TAO. The core demo runs on a clean Python install.
- Not chain-exact. The model is a transparent approximation of Yuma-style
  stake-weighted consensus, not the runtime's integer arithmetic.
- Point-in-time. A snapshot is a single block. Re-export before making a claim
  about current mainnet behavior.

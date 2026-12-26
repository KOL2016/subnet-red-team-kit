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

# Design comparison: 20 seeds give a cross-seed range, not round noise.
python3 -m redteam run --config subnet.toml --out reports/redteam_20seeds --seeds 20

# One-at-a-time sensitivity sweep.
python3 -m redteam sensitivity --config subnet.toml --out reports/sensitivity --rounds 200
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
print(result.summary["ci_scope"])          # "round-to-round"

# Multi-seed: cross-seed uncertainty over seeds 42..61
multi = run_simulation(config, rounds=200, seed=42, seeds=20)
print(multi.summary["ci_scope"])           # "cross-seed"
print(multi.to_dict()["seed_summaries"][0])
```

`run_simulation` returns a `SimulationResult`. `result.to_dict()` is the same
JSON written by the CLI. No global state, no network, no hidden randomness
outside the seed.

### Measured per-attack parameters

The gap Issue #1 named is that the simulator never runs a subnet's scoring code.
`redteam calibrate --measured FILE` narrows it by importing per-attack parameters
measured elsewhere (for example, payouts produced by
[Incentive CI](https://github.com/swiftbotlabs/incentive-ci)). Accepted shapes:

```json
{"lazy": {"quality_multiplier": 0.40, "detectability": 0.30}}
```

```json
{"attacks": {"plagiarist": {"quality_multiplier": 0.90, "detectability": 0.80}}}
```

```json
[{"type": "sybil", "quality_multiplier": 0.50, "detectability": 0.35, "strength": 0.60}]
```

Rules:

- `quality_multiplier` must be finite and `>= 0`;
- `detectability` must be in `[0, 1]`;
- `strength` is optional and must be in `[0, 1]`;
- an unknown attack type is a config error (exit code `2`);
- values are merged onto the matching `[[attacks]]` entry after snapshot
  calibration and validated by `SubnetConfig.from_dict`;
- the calibration summary records the overridden attack types in
  `measured_overrides`.

The measured parameter is still an exogenous assumption. This mechanism makes
the assumption empirical; it does not turn the simulator into the subnet's own
scoring code.

### Incentive CI JSON adapter (v0.3.3)

Real [Incentive CI](https://github.com/swiftbotlabs/incentive-ci) run output can
be consumed directly, without hand-editing into the override shapes above.
Current Incentive CI 0.4.5 emits one row per strategy with `case`, `hotkeys`,
`share`, and `per_hotkey` (older exports used one row per hotkey with `role`
and `hotkey`; both are accepted). Two envelopes are accepted:

```json
[
  {"strategy": "field", "case": "baseline", "hotkeys": 1, "share": 1.0, "per_hotkey": 1.0},
  {"strategy": "copier", "case": "baseline", "hotkeys": 1, "share": 0.625, "per_hotkey": 0.625}
]
```

```json
{"schema": "incentive-ci/run-v1", "rows": [/* same row objects */]}
```

Convert explicitly:

```bash
python3 -m redteam convert-incentive-ci \
  --input sn13-run.json --out measured.json \
  --sybil-count 8
```

Or pass a raw Incentive CI file directly to `calibrate`; the loader detects it
automatically:

```bash
python3 -m redteam calibrate \
  --snapshot examples/snapshot_subnet8.json \
  --out examples/subnet8_measured.json \
  --measured tests/fixtures/incentive_ci_sn13.json
```

Conversion rules:

- each row is grouped by `case`; within a case, the attacker strategy's
  `per_hotkey` reward is divided by the `field` (honest baseline) `per_hotkey`
  reward;
- the highest ratio across cases is used as the case-conservative
  `quality_multiplier` for the mapped attack;
- for `sybil`, when the target sybil hotkey count is known, the ratio is scaled
  by `hotkeys / target_count`, so one operator spread over several hotkeys is
  not credited as several miners. Example on `sn13`: `0.5 * 2 / 8 = 0.125`.
  `calibrate --measured` passes the sybil count from the config automatically;
  `convert-incentive-ci --sybil-count N` sets it explicitly. Without a count the
  legacy unscaled ratio is retained for compatibility;
- default strategy map: `copier -> plagiarist`, `splitter -> sybil` (sybil case
  selection uses the highest **total** ratio);
- duplicate identical `honest`/`field` rows are skipped idempotently; duplicate
  rows with conflicting values raise an error;
- unmapped strategies (for example `inflater`) are listed in
  `unmapped_strategies` and detailed in `unmapped_details` with the highest
  ratio, its `case`, and `hotkeys`; they are not forced onto an SRTK archetype.
  Add `--map STRATEGY=ATTACK` to extend or override the map;
- unknown target attack names or bad map syntax fail with a usage error.

The adapter maps payouts, not behavior: Incentive CI strategies and SRTK's five
attack archetypes are not one-to-one, so a mapping is an analyst decision that
must be stated when reporting results. The real `sn13` fixture
(`tests/fixtures/incentive_ci_sn13.json`) yields `plagiarist` quality multiplier
`0.625027295` and `sybil` `0.125` when calibrated into a config with 8 sybil
hotkeys (`0.5` when no count is supplied), and lists `inflater` as unmapped with
its highest ratio and case.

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

By default, calibration counts non-permit UIDs with `stake > 0` as miners
and requires at least 2 miners and at least 1 nonzero-stake permit validator.
For testnet subnets where registered non-permit UIDs carry zero on-chain stake,
pass `calibrate --include-zero-stake-miners` (with optional `--zero-stake-floor`)
to include them explicitly; provenance is written to `stake_source`. The
validator floor is one so single-validator subnets (for example Assay, testnet
netuid 743) can be modeled as they are. See
[`case-study-testnet.md`](case-study-testnet.md) for live testnet evidence and
limits (including why `attack_roi` is relative to `registration_cost`).

It does not keep:

- UID identities in the output config (stakes are shuffled by seed);
- pending validator permits;
- alpha/TAO conversion, Yuma bonds, owner cut, or emission history.

That boundary is deliberate. The tool tests an incentive design, not a specific
operator's identity.

`calibrate` does not write an explicit `miner_stake_weight`; the generated
config therefore uses the v0.3.3 default `0.0` (stake-neutral). Add
`"miner_stake_weight": 1.0` by hand only for an explicit stake-overlay ablation.

## Output contract

`result.json` contains:

- `config`: the resolved config, including `miner_stake_weight`, stake source,
  assignment, and per-attack parameter overrides;
- `summary`: mean for each metric, `ci_scope` (`round-to-round` or
  `cross-seed`), `ci_method`, `seeds`, `seed_count`, and the matching 95% range;
  single-seed runs include `ci_scope = "round-to-round"`, multi-seed runs add
  `seed_min` / `seed_max` / `seed_std`;
- `rounds`: per-round metrics, each with `nobody_paid`;
- `seed_summaries` (multi-seed only): one entry per seed with per-seed means;
- `per_attack`: `uids`, `uid_share_of_attackers`, `mean_reward_share_of_attackers`,
  `mean_reward_share_of_subnet`, `mean_detection_rate` (means over all rounds
  and all seeds), `seed_count`, plus backward-compatible representative-seed
  final-round fields (`final_reward_share_of_subnet`, `final_detection_rate`,
  `final_attack_roi`, etc.);
- `miners`, `validators`: the generated population, including each miner's
  `detectability`, `quality_multiplier`, and `final_reward`;
- `payout_status` in `summary`: `"paid"` or `"nobody paid"`, with
  `nobody_paid_rounds` / `nobody_paid_seeds`;
- `gate` (optional): preset name, pass/fail, failed count, thresholds, and one
  check per metric when `--gate-preset` is used.

ROI semantics: `attack_roi` is horizon return on the one-time registration cost.
`0` = break-even, `1.0` = 100% return, negative = loss down to `-1.0`. Older
v0.3.0 results are not directly comparable because they clipped net reward at zero
and charged registration cost every round.

The schema is plain JSON with no custom encoder. Downstream tools can read it
with any JSON parser. `report.html` embeds the same data and has no external
network dependency.

## Limits

- Read-only. The exporter calls the official SDK for public chain state. It does
  not sign, transfer, register, or set weights.
- No wallet and no testnet TAO. The core demo runs on a clean Python install.
- Not chain-exact. The model is a transparent approximation of Yuma-style
  stake-weighted consensus, not the runtime's integer arithmetic.
- Not a scoring-code runner. Measured `--measured` parameters import an external
  harness's findings; they do not execute the subnet's scoring code inside the
  simulator.
- Point-in-time. A snapshot is a single block. Re-export before making a claim
  about current mainnet behavior.

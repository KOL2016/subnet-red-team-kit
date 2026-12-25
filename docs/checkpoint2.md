# Checkpoint #2 — working prototype

> **Historical v0.2.0 checkpoint record.** Numbers in this file (39 tests, demo
> attacker share 20.46%, ROI 3.326x, etc.) describe the v0.2.0 model and are kept
> as history. Current model results differ after the v0.3.1 correctness fixes and
> the v0.3.3 stake-neutral default; see [`CHANGELOG.md`](../CHANGELOG.md),
> [`external-trials.md`](external-trials.md), and the README for current numbers
> (86 tests; default `miner_stake_weight = 0.0`; demo attacker share 20.46%,
> ROI 2.935x; subnet 8 seed 42 share 8.67%).

This note records what changed after Checkpoint #1 and how to reproduce the
evidence. It is a submission aid, not a claim that the model is chain-exact.

## What changed

1. **Policy presets in one module.** `redteam/gate.py` now owns the three
   presets (`permissive`, `balanced`, `strict`), threshold evaluation, and human
   formatting. The CLI, the composite action, and the HTML report read the same
   values, so a policy change cannot drift between them.
2. **A presettable gate.** `scripts/check_gate.py` supports `--preset`,
   per-threshold overrides, `--json`, and `--list-presets`. `redteam run` and
   `redteam report` can attach a verdict with `--gate-preset`; `--fail-on-gate`
   returns exit code 1 after writing the artifacts.
3. **Combined-attack lab.** `redteam/interactions.py` and
   `scripts/run_interactions.py` run a fixed 12-attacker matrix, compare
   per-attacker reward extraction, and label each pair additive,
   super-additive, or sub-additive.
4. **Report polish.** The HTML report now has a gate verdict banner, a "what
   stands out" panel, a top leaking UID table, a "how to read this" section, a
   policy preset table, a method-and-limits section, responsive layout, and
   print-friendly page breaks. It remains self-contained.
5. **CI and action coverage.** The workflow now smoke-tests the preset list, the
   gate, the interaction matrix, and the composite action. The action accepts a
   `preset` input plus optional threshold overrides.

## Reproduce

```bash
cd subnet-red-team-kit
python3 -m unittest discover -s tests -v

python3 -m redteam run \
  --config examples/subnet_a.toml \
  --out /tmp/checkpoint2 \
  --gate-preset permissive

python3 scripts/check_gate.py /tmp/checkpoint2/result.json --preset permissive
python3 scripts/check_gate.py --list-presets

python3 scripts/run_interactions.py \
  --config examples/subnet_a.toml \
  --out /tmp/checkpoint2-interactions
```

The local run at the time of writing produced:

- `Ran 39 tests` — all passed, about 8.9 seconds.
- Gate `permissive` on the demo: attacker share `20.46%`, capture ratio
  `0.504x`, detection `39.15%`, attack ROI `3.326x`; four checks pass.
- Interaction matrix: Sybil + colluder `+0.0314 pp` per attacker versus the
  additive expectation, labelled super-additive (weak); plagiarist + spammer
  `-0.0103 pp`, labelled additive (weak).

## Gate presets

| Preset | Max attacker share | Max capture ratio | Min detection | Max attack ROI |
|---|---:|---:|---:|---:|
| `permissive` | 0.25 | 1.20 | 0.35 | 4.00 |
| `balanced` | 0.18 | 1.00 | 0.45 | 2.00 |
| `strict` | 0.10 | 0.80 | 0.60 | 1.00 |

A preset is a starting policy. The case study is intentionally leaky, so a
strict gate fails it; that is the review conversation the tool is meant to
start, not a bug.

## CI jobs

The workflow at `.github/workflows/ci.yml` contains:

- `test` — the unit suite, a CLI smoke run with `--gate-preset permissive`, a
  preset-list check, a gate check, and an interaction-matrix check.
- `action-smoke` — runs the composite action with `preset: permissive` and
  asserts that `result.json` contains a `gate` block.
- The existing Python 3.11/3.12 matrix and self-contained-report check.

The workflow ran on GitHub Actions after the push
([run 48228921740](https://github.com/KOL2016/subnet-red-team-kit/actions/runs/48228921740)):
the Python 3.11/3.12 test matrix, the gate preset smoke, the interaction
matrix smoke, and `action-smoke` all passed. The only annotation was the
upstream Node.js 20 deprecation warning for `actions/checkout@v4` and
`actions/setup-python@v5`; it does not affect the result.

## Report contents

The report answers four questions in order:

1. Did the design pass the chosen policy? — gate banner and four-row table.
2. What is the main leak? — largest role leak, top attacker UID, attack ROI.
3. Which identities carried it? — top leaking UIDs with stake share, reward
   share, reward/stake, and detection status.
4. How should the numbers be read? — metric definitions, preset table, model
   boundary.

## Limits

- The simulator is a transparent approximation of Yuma-style stake-weighted
  consensus, not a bit-exact replica of the runtime.
- The interaction lab holds the attacker count fixed at 12; it does not vary
  stake budgets, detector sensitivity, or registration cost across the matrix.
- The gate reads four aggregate means. It does not test for a new attack role,
  a chain-level exploit, or a validator outside the modeled population.
- No wallet, no testnet TAO, no chain writes.

# CI gate guide

The gate turns an incentive regression into a failed pull request. It is a
policy check, not a dashboard: read the mean metrics from `result.json`, compare
them with a named preset, and return an exit code.

## Presets

The presets live in `redteam/gate.py` so the CLI, the composite action, and the
HTML report use the same numbers.

| Preset | Max attacker reward share | Max capture ratio | Min detection rate | Max attack ROI |
|---|---:|---:|---:|---:|
| `permissive` | 0.25 | 1.20 | 0.35 | 4.00 |
| `balanced` | 0.18 | 1.00 | 0.45 | 2.00 |
| `strict` | 0.10 | 0.80 | 0.60 | 1.00 |

All comparisons are inclusive: a value exactly at the threshold passes. A
`capture_ratio` above 1.0 means attackers earn more reward per UID than their
UID share; `attack_roi` above 1.0 means the modeled attack pays after
registration cost.

These are starting policies, not universal safety standards. A small subnet
with a limited emission budget may need stricter thresholds; an early design
exploration may use `permissive` and tighten later.

## CLI

```bash
# Use a preset.
python3 scripts/check_gate.py reports/ci/result.json --preset balanced

# Override one threshold without abandoning the rest of the preset.
python3 scripts/check_gate.py reports/ci/result.json \
  --preset strict \
  --max-attack-roi 1.20

# Machine-readable verdict for another tool.
python3 scripts/check_gate.py reports/ci/result.json --preset balanced --json

# Print the built-in presets.
python3 scripts/check_gate.py --list-presets
```

Exit codes:

| Code | Meaning |
|---:|---|
| `0` | All checks passed |
| `1` | At least one check failed |
| `2` | Result file missing, unreadable, or invalid JSON |

`--json` prints a verdict with `preset`, `passed`, `failed`, `thresholds`, and
one object per check. Each check includes `metric`, `value`, `operator`,
`threshold`, `unit`, and `passed`.

## One-command report and gate

`redteam run` can attach the verdict to the same JSON and HTML artifacts:

```bash
python3 -m redteam run \
  --config ci/subnet.toml \
  --out reports/ci \
  --gate-preset balanced \
  --fail-on-gate
```

The artifacts are written before the exit code is returned. With
`--fail-on-gate`, a failed policy returns `1`; without it, the command still
returns `0` and leaves the verdict in the report. That distinction matters when
a team wants a report on every pull request but only blocks on a chosen branch.

`redteam report` accepts the same `--gate-preset` and `--fail-on-gate` flags to
render a new report from an existing `result.json` with a verdict, without
rerunning the simulation. It reads the input JSON and writes HTML; it does not
rewrite the input file.

## GitHub Action

```yaml
name: incentive-gate

on:
  pull_request:

jobs:
  redteam:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: KOL2016/subnet-red-team-kit@master
        with:
          config: ci/subnet.toml
          preset: balanced
          out: reports/redteam
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: redteam-report
          path: reports/redteam/
```

The action installs the package, runs the simulation, attaches the gate
verdict, and runs the gate check. Optional per-repository overrides:

```yaml
        with:
          config: ci/subnet.toml
          preset: strict
          max-attacker-share: "0.08"
          max-capture-ratio: "0.75"
```

Pin a tag or commit SHA rather than `master` when the policy must be frozen.
The repository's own CI runs the action with `preset: permissive` against the
demo config; under the v0.3.3 stake-neutral default that gate passes. CI then
separately runs the unoverridden `balanced` gate and asserts it exits 1, and
keeps an explicit threshold-override pass check to exercise that path.

## Adoption checklist

1. Put a reviewed config in `ci/subnet.toml`. Keep it small enough to run on
   every pull request; 200 rounds is usually under a second for 64 miners.
2. Pick a preset, then run the gate once on the current design and record the
   observed values. Do not choose a threshold without seeing the baseline.
3. Add the action to the pull-request workflow. Upload `reports/redteam/` with
   `if: always()` so a failed gate still leaves a report.
4. When a threshold changes, change it in a reviewed commit. The policy is part
   of the design, not an untracked CI variable.
5. Re-run the gate after any change to scoring, emission, registration cost, or
   immunity. Those are the inputs most likely to move the leak.

## What the gate does not do

- It does not prove a subnet is safe. It checks four aggregate metrics against a
  policy.
- It does not replace a testnet run or a chain-exact simulator.
- It does not detect a new attack role that is not in the config.
- It does not model alpha/TAO conversion, permits, owner cut, or Yuma bonds.

Use the gate to catch regressions and to make the policy explicit. Use a
testnet and the official SDK when chain-exact behavior matters.

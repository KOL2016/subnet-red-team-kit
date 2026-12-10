# Changelog

All notable changes to Subnet Red Team Kit are recorded here. The project uses
semantic versions for public releases and keeps the CLI and JSON schema
backward-compatible within a minor line unless a change is called out.

## 0.2.0 — 2026-12-10

Checkpoint #2 working prototype. The core simulation is unchanged; this release
adds a policy layer, a combined-attack lab, a hardened report, and CI coverage.

### Added

- `redteam/gate.py` with three named gate presets: `permissive`, `balanced`,
  and `strict`.
- `scripts/check_gate.py` options for `--preset`, per-threshold overrides,
  `--json`, and `--list-presets`.
- `redteam run --gate-preset` and `redteam report --gate-preset` attach a gate
  verdict to the report; `--fail-on-gate` returns exit code 1 after writing the
  artifacts.
- `redteam/interactions.py` and `scripts/run_interactions.py`: a fixed
  12-attacker matrix for Sybil + colluder and plagiarist + spammer, with
  additive, super-additive, and sub-additive verdicts.
- HTML report sections for the gate verdict, "What stands out", Top leaking
  UIDs, "How to read this", the preset policy table, and method limits.
- `Miner.final_reward` in `result.json` so the report can rank UIDs by the
  final-round reward.
- `docs/ci-gate.md`, `docs/interactions.md`, and `docs/checkpoint2.md`.
- CI smoke jobs for the preset list, the gate, the interaction matrix, and the
  composite action with `preset: permissive`.

### Changed

- `action.yml` now accepts a `preset` input (default `balanced`) plus optional
  threshold overrides.
- The `balanced` preset caps capture ratio at `1.00`; `permissive` remains
  `1.20`, and `strict` remains `0.80`.
- The report is responsive at 390 px and keeps tables scrollable inside their
  own containers.
- README, PITCH, architecture, and the 7-day plan are synchronized with the
  Checkpoint #2 feature set.

### Verification

- `python3 -m unittest discover -s tests -v`: 39 tests pass.
- GitHub Actions run
  [48229052475](https://github.com/KOL2016/subnet-red-team-kit/actions/runs/48229052475):
  Python 3.11 and 3.12 test jobs and `action-smoke` pass.
- The demo gate under `permissive` reports attacker share 20.46%, capture ratio
  0.504x, detection rate 39.15%, and attack ROI 3.326x.

### Limits

- The simulator remains a transparent approximation of Yuma-style consensus,
  not a chain-exact replica.
- The interaction lab holds the attacker count at 12 and does not vary stake,
  detector sensitivity, or registration cost across the matrix.
- A sensitivity panel is deferred to v0.3.

## 0.1.0 — 2026-12-08

Checkpoint #1 MVP: deterministic adversarial simulation, six attacker roles,
JSON + self-contained HTML reports, a CLI, config validation, snapshot
calibration, and the first GitHub Actions smoke test.

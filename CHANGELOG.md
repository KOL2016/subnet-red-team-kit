# Changelog

All notable changes to Subnet Red Team Kit are recorded here. The project uses
semantic versions for public releases and keeps the CLI and JSON schema
backward-compatible within a minor line unless a change is called out.

## 0.3.0 — 2026-12-24

Live testnet readiness and root-subnet bridge fixes, verified against real
`test` and `finney` endpoints with `bittensor 11.3.17`. Core simulator logic and
existing snapshot schema keys are unchanged.

### Fixed

- `scripts/export_metagraph.py` no longer crashes with `UnitMismatchError` when
  exporting root subnet `netuid = 0` (TAO-denominated balances on both `test` and
  `finney`). Balances are converted via native `Balance.amount` with guarded
  `.alpha` / `.tao` fallbacks, and snapshots record top-level `stake_unit`.
- Exporter chain/serialization failures now exit cleanly with code `1` and a
  single-line `error: ...` message on stderr instead of an uncaught traceback;
  missing `bittensor` still exits `2`.

### Added

- Per-neuron `emission` in exporter snapshots, plus `emission_gini`,
  `emission_nonzero_count`, and `stake_unit` in `redteam snapshot` summaries so
  validator emission concentration remains visible when `incentive` is `0.0`
  at inter-epoch blocks on testnet.
- Opt-in `redteam calibrate --include-zero-stake-miners` and `--zero-stake-floor`
  (default `1.0`, API `include_zero_stake_miners` / `zero_stake_floor` in
  `calibrate_config`) for testnet subnets with zero-stake non-permit UIDs.
  Provenance is recorded in `stake_source`; exported on-chain stakes are never
  modified and the `>= 3` nonzero-stake validator floor is never relaxed.
- Clearer diagnostic messages on calibration population errors (reports
  nonzero-stake vs registered non-permit counts and next-step hints).
- `docs/case-study-testnet.md`, four new read-only `test` metagraph snapshots
  (netuid `0` root, `1`, `4`, `6`), and four self-contained HTML reports in
  `docs/reports/` from live testnet/finney calibrations (200 rounds, seed 42).
- 13 offline unit tests (`tests/test_live_bridge.py`) covering Balance unit
  handling with mocked `bittensor`, root export, error exit codes, emission
  summaries, and zero-stake calibration via API and CLI. Suite total: 52 tests.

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

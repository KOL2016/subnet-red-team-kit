# Changelog

All notable changes to Subnet Red Team Kit are recorded here. The project uses
semantic versions for public releases and keeps the CLI and JSON schema
backward-compatible within a minor line unless a change is called out.

## Unreleased

### Fixed

- **Zero-score canonical under the content-addressed cap (Issue #10, Angel / Apodikt).** `_apply_submission_cap` used to hand a duplicate submission group's capped share to its lowest-UID member even when that member scored zero. The canonical member is now the lowest-UID member with a positive score, so a zero-score UID cannot be resurrected by sharing a fingerprint with a paying miner.

### Tests

- Added a regression test for the `[0, 0.35, 0.35, 0.30]` case with UIDs 0, 1, 2 sharing one submission; total suite now 139 tests.

## 0.5.0 — 2026-12-28

Model-semantics release. Closes the remaining semantic gaps from [Issue #2 — OoJae / Clearance](https://github.com/KOL2016/subnet-red-team-kit/issues/2) (#4 copier quality, #5 immunity, #6 strength, and the multi-round "attacks with a memory" list), the paid-once rule from [Issue #4 — mryavascann / Loophole](https://github.com/KOL2016/subnet-red-team-kit/issues/4), and adds the cross-coldkey duplicate-submission scenario requested by DREAM (@dreamchaser_eth, AXIOM v2.3).

### Changed — model semantics

- **Plagiarists copy the best honest miner (Issue #2, #4).** `build_miners()` no longer draws a fresh honest-quality sample for a plagiarist. Each plagiarist takes the highest-quality honest miner (ties to the lowest UID) as its base quality and copies that miner's submission fingerprint, then applies `quality_multiplier × strength_factor`. Every miner now carries a `coldkey` (`coldkey-<uid>`) and a `submission` fingerprint so copy identity can be checked from the output.
- **Immunity is provenance metadata (Issue #2, #5).** `immunity_rounds` no longer suppresses detection. Detection probability is `detector_sensitivity × detectability`, which matches on-chain behavior where immunity protects a new UID from deregistration while validators can still score it zero; the simulator has no deregistration, so the field no longer changes any result. Existing configs that set `immunity_rounds` keep parsing; only the numbers move.
- **`strength` is attack power on quality, not a detection multiplier (Issue #2, #6).** Attack quality is `quality_multiplier × (0.5 + 0.5 × strength)`; detection depends only on `detectability`. A stronger attack now earns more and is no easier to catch.
- **Multi-round attacker state machine (Issue #2, "attacks with a memory").** Attack blocks accept optional `entry_round` (first active round, 0-based), `exit_round` (inclusive last active round), and `pause_after_detection` (rounds an attacker sits out after each detection). Inactive attackers score zero for every validator, cannot be detected, and drop out of the `detection_rate` denominator. Defaults (entry 0, no exit, no pause) reproduce the old stateless behavior.
- **Per-flaw paid-once payout (Issue #4).** New `payout = "per_flaw_once"` with `flaw_pool` (default 8) and `flaw_discovery_rate` (default 0.25). `FlawLedger` tracks unique flaws; a round pays the top-consensus miner the whole pool only when a new flaw is surfaced (`new_flaw=True`), otherwise every miner gets zero and the round share is burned. `compute_rewards(..., new_flaw=...)` raises `ValueError` if the flag is missing under this mode. `summary.flaws_claimed`, `summary.nobody_paid_rounds`, and the per-round `nobody_paid` flag expose the ledger state.
- **Content-addressed duplicate-submission cap.** New `submission_cap = "off" | "content_addressed"`. Under `content_addressed`, miners sharing one submission fingerprint form an equivalence class that keeps at most its strongest member's share, assigned to the lowest-UID canonical member among positive-score members; other members are zeroed and the remaining weight is renormalized. The cap runs before the payout rule, so `winner_take_all` and `per_flaw_once` see the capped distribution.
- **Report text.** The "Method and limits" section of the HTML report was rewritten for the new semantics (immunity, strength, copy-best plagiarist, state machine, per-flaw payout, submission cap).

### Added

- **Cross-coldkey duplicate-submission scenario** (`redteam/coldkey.py`, `scripts/run_cross_coldkey.py`). Runs three variants on one base config — single author (reference), `k` duplicate coldkeys with no cap, and `k` duplicate coldkeys with `submission_cap = "content_addressed"` — and records whether the duplicate coldkeys are distinct, share no coldkey with the copied author, and post an identical submission. Saved output: `reports/v050-cross-coldkey/cross-coldkey.json` and `.md`. Docs: [`docs/cross-coldkey.md`](docs/cross-coldkey.md). Credit to DREAM / AXIOM for the scenario.
- **21 new regression tests (total 138).** `tests/test_model_v050.py`: copy-best plagiarist quality and submission, immunity rounds not changing results, immunity not suppressing detection, strength raising share without changing detection, strength scaling the quality multiplier, late entry, inclusive exit deadline, post-detection pause state machine, lifecycle config round-trip and validation, per-flaw paid-once winner/burn, zero discovery rate, `new_flaw` requirement, `FlawLedger` claims, new config validation; `tests/test_cross_coldkey.py`: equivalence-class cap unit tests (cap invariant, unique submissions untouched, cap before payout rule) and scenario tests (distinct coldkeys, identical submission, cap invariant, determinism, Markdown).

### Documented

- [`docs/model-boundaries.md`](docs/model-boundaries.md) rewritten: immunity joins the metadata-only list, the old six semantic gaps are marked closed with what replaced them, and the remaining boundaries are stated (no deregistration, exogenous detection, scalar quality, approximate flaw-discovery hazard, coldkey-level cap not modeled).
- [`docs/cross-coldkey.md`](docs/cross-coldkey.md) records the scenario, numbers, invariant, and DREAM's finding.

## 0.4.2 — 2026-12-27

Follow-up to ClearNet's v0.4.1 retest (two non-blocking edge cases reported in Telegram DM).

### Fixed

- **`tempo` validation.** `SubnetConfig.validate()` now requires `tempo` to be a positive integer (not a bool); negative, zero, fractional, or bool values raise `ConfigError`. `from_dict()` inherits the same check.
- **`gini()` input validation.** `gini()` now rejects `NaN`, `Infinity`, `-Infinity`, and negative values with `ValueError` instead of clamping or returning `nan`.

### Tests

- **2 new regression tests (total 117):** invalid `tempo` values through both `from_dict()` and direct `SubnetConfig.validate()`, and non-finite/negative `gini()` inputs.

## 0.4.1 — 2026-12-26

Validation hardening in response to ClearNet's reciprocal audit of v0.4.0: [Issue #5](https://github.com/KOL2016/subnet-red-team-kit/issues/5), [Issue #6](https://github.com/KOL2016/subnet-red-team-kit/issues/6), [Issue #7](https://github.com/KOL2016/subnet-red-team-kit/issues/7), and [Issue #8](https://github.com/KOL2016/subnet-red-team-kit/issues/8). All four reproductions are fixed and covered by regression tests.

### Fixed

- **Gate fails closed on malformed results (Issues #5, #6).** `evaluate_result()` now requires all four summary metrics with a finite `mean`, validates ranges (`share` in `[0, 1]`, `capture_ratio >= 0`, `attack_roi >= -1`), rejects non-integer/negative `attacker_count`, rejects an `attacker_count` of 0 with positive attacker share, and rejects negative `registration_cost`. `check_gate.py` exits `2` and prints `invalid result: ...` instead of tracebacking or passing. Only `registration_cost == 0` skips the ROI check.
- **Finite config validation (Issue #7).** Every scalar numeric config field is checked with `math.isfinite` in `SubnetConfig.validate()` and `from_dict()`: `stake_alpha`, `quality_mean`, `quality_std`, `validator_noise`, `detector_sensitivity`, `registration_cost`, `miner_stake_weight`, `winner_margin`, `collusion_boost`, fractions, and `honest_false_positive_rate`. `NaN`/`Infinity` now raise `ConfigError`; attack `count` is a positive integer and `strength` is finite.
- **Consensus helper validation (Issue #8).** `yuma_consensus()` rejects non-finite/negative validator stakes; `weighted_median()` rejects negative, non-finite, or all-zero weights; `consensus_deviation()` validates matrix row lengths, stake length, consensus length, and finite non-negative stakes. All-zero validator stakes fall back to an equal-weight mean rather than a median fallback.

### Tests

- **13 new regression tests (total 115):** missing/partial summary metrics, non-finite and out-of-range gate metrics, fractional/conflicting `attacker_count`, negative registration cost, `-1.0` ROI boundary, non-finite config fields, direct `SubnetConfig.validate()`, consensus invalid weights/stakes/shapes, and zero-stake fallback.

## 0.4.0 — 2026-12-26

Response to the second round of external trials: [Issue #1 retest — Swift Bot Labs](https://github.com/KOL2016/subnet-red-team-kit/issues/1), [Issue #3 — AncungAulia / Assay](https://github.com/KOL2016/subnet-red-team-kit/issues/3), and [Issue #4 — mryavascann / Loophole](https://github.com/KOL2016/subnet-red-team-kit/issues/4). The release fixes reporting-semantic bugs, adds winner-take-all payout and independent honest false-positive control, and aligns the Incentive CI adapter with multi-hotkey splitter measurements.

### Fixed

- **Zero-reward attacks no longer fail detection.** When attackers earn zero reward share (`attacker_reward_share <= 1e-12`), `evaluate_result` marks the detection-rate check `skipped: true` instead of failing the gate. A subnet whose consensus already blocks the attack now passes on the applicable checks (Issue #4).
- **Zero registration cost skips ROI.** When `registration_cost <= 0`, the attack-ROI check is skipped with an explicit reason instead of reporting an artificial `1.0` multiplier (Issue #1 retest). Positive costs still enforce the threshold, including extreme-cost negative ROI.
- **Per-attack rows are means over all rounds and all seeds.** `per_attack` now reports `mean_reward_share_of_subnet`, `mean_reward_share_of_attackers`, `mean_detection_rate`, and related means across every round and every seed (`seed_count`). The old `final_*` fields remain for backward compatibility and are labelled as representative-seed final-round values. CLI per-role lines, the HTML table, and the bar chart now use the means; multi-seed output labels the scope (`mean over N seeds`) instead of silently printing the first seed (Issues #3 and #4).
- **Incentive CI splitter scaling.** `splitter -> sybil` now scales each case's ratio by `hotkeys / target_count`: `quality_multiplier = per_hotkey_ratio * hotkeys / sybil_count`. On the real `sn13` fixture with 8 configured sybil hotkeys, `0.5 * 2 / 8 = 0.125` instead of `0.5`. Scaling applies when an attack count is known (`calibrate --measured` passes counts from the config; `convert-incentive-ci --sybil-count N` sets it explicitly); without a count the legacy `0.5` is retained for compatibility. Sybil case selection and `unmapped_details` use the highest total ratio and record `case`, highest ratio, and `hotkeys` (Issue #1 retest).
- **Single-validator subnets are modelable.** `num_validators` minimum relaxed from 3 to 1 (at least one honest validator still required); `snapshot calibrate` accepts one nonzero-stake validator (Issue #3).

### Added

- **Winner-take-all payout.** New `payout = "proportional" | "winner_take_all"` (default `proportional`) and `winner_margin` (default `0.10`). Under winner-take-all the highest-consensus miner takes the full round pool; exact ties go to the lower UID; if the leader's margin over the runner-up is at or below `winner_margin`, the whole round is burned (Issue #3). The standing-champion state and per-flaw paid-once rule remain unimplemented boundaries.
- **Independent honest false-positive rate.** `honest_false_positive_rate` (0–1, optional) separates honest detection probability from `detector_sensitivity`; when omitted the previous `detector_sensitivity * 0.01` behavior is preserved (Issue #3).
- **16 new tests (total 102):** gate skip semantics, all-round and multi-seed per-attack means, winner-take-all payout/tie/burn, honest false-positive independence, single-validator runs and snapshot calibration, Incentive CI splitter scaling and unmapped details, CLI `--sybil-count`, and configuration validation.

### Documented

- [`docs/model-boundaries.md`](docs/model-boundaries.md) is updated: proportional/winner-take-all payout is now modeled, the fixed `1`-unit reward pool and horizon invariance are stated as intentional, and remaining gaps are limited to plagiarist quality copying, per-flaw paid-once, standing-champion state, immunity semantics, `strength` payoff separation, and multi-round memory.
- [`docs/external-trials.md`](docs/external-trials.md) records the Issue #1 retest and Trials 3–4.

## 0.3.3 — 2026-12-26

Follow-up correction to the first external trial: Swift Bot Labs confirmed on
chain that a miner's own stake does not change its payout, and that many paid
miners carry zero stake. This patch makes the default model stake-neutral,
connects real Incentive CI JSON, and regenerates all evidence. Primary numbers
from v0.3.1/v0.3.2 used the explicit `miner_stake_weight = 1.0` overlay and are
retained only as labelled ablations.

### Changed

- **Default `miner_stake_weight` is now `0.0`.** `SubnetConfig.miner_stake_weight`,
  `from_dict`, and the generated TOML default to `0.0` (stake-neutral;
  `gross_j = w_j`). Nonzero values are an explicit opt-in experiment; `1.0`
  reproduces the former linear miner-stake overlay. Configs that omit the field
  silently move to the corrected default; configs that set it are unchanged.
- **Documentation and evidence recalibrated.** Demo, subnet 8, testnet 1/4/6,
  sensitivity, and interaction outputs were regenerated under the default
  `w = 0.0`. Former v0.3.1 numbers (`45.19%` demo share, `28.92%` subnet 8 share,
  `92.06%` stress share, `+1.8136 pp` interaction, etc.) are labelled as the
  `w = 1.0` ablation in README, case studies, PITCH, and report text.
- **Report wording.** `redteam/report.py` states the default miner stake overlay
  as `0.0 / stake-neutral` and mentions Incentive CI conversion as a measured
  input.
- **CI demo gate.** Because the default demo now passes `permissive`, the CI
  workflow asserts permissive passes, then asserts `balanced` fails with exit
  code 1, and keeps an explicit threshold-override pass path. The action smoke
  job no longer needs share/ROI overrides.

### Added

- **`redteam/incentive_ci.py` and `redteam convert-incentive-ci`.** Converts
  Incentive CI JSON to `--measured` overrides. Accepts the current plain list of
  rows and the future `{"schema": "incentive-ci/run-v1", "rows": [...]}` wrapper.
  Default strategy map is `copier -> plagiarist` and `splitter -> sybil`;
  `--map STRATEGY=ATTACK` extends or overrides it. For each case the adapter
  divides the attacker `per_hotkey` reward by that case's `field` `per_hotkey`
  reward and takes the highest ratio across cases as a conservative
  `quality_multiplier`. Unmapped strategies (for example `inflater`) are
  reported, not force-mapped. `--measured` auto-detects Incentive CI input.
- **Real fixture and tests.** `tests/fixtures/incentive_ci_sn13.json` is the real
  `incentive-ci run examples/sn13 --json` output (79 rows, duplicate identical
  `honest`/`field` rows handled idempotently; conflicting duplicates raise).
  `tests/test_incentive_ci.py` covers real-fixture conversion, schema wrapper,
  conflict rejection, unknown strategy handling, and CLI/calibrate integration.
- 7 new tests (total **86**): five Incentive CI adapter tests plus default
  stake-neutral config and simulation tests.
- New reports: `docs/reports/v033-*.html` for demo, subnet 8, testnet 1/4/6 and
  20-seed runs; updated `docs/reports/sensitivity/`;
  `docs/case-subnet8-metrics-v033.html` and `.png`;
  `docs/report-preview-v033.png`.

### Notes

- `incentive-ci` attacker strategies and SRTK's five attack archetypes are not
  one-to-one. The default adapter maps only `copier` and `splitter`; teams using
  other strategies must supply `--map` explicitly.
- The `w = 1.0` subnet 8 20-seed range `[0.41%, 34.87%]` reflects the old
  stake-overlay formula and is no longer the default behavior.

## 0.3.2 — 2026-12-25

Response to the second external trial: [Issue #2 — OoJae](https://github.com/KOL2016/subnet-red-team-kit/issues/2), run against v0.3.0 (`bd138a1`, 52 tests). This patch fixes the three quick defects and makes the remaining model boundaries explicit. At the time of release, existing v0.3.1 numbers remained valid unless `consensus = "mean"` was selected or a zero-attacker subnet was gated; v0.3.3 later changed the default `miner_stake_weight` to `0.0` and regenerated all primary numbers.

### Fixed

- **`consensus = "mean"` is now implemented.** `yuma_consensus` accepts `consensus_mode`; `weighted_median` (default) keeps the existing Yuma-style median clipping, while `mean` computes the stake-weighted mean of normalized validator rows and normalizes without clipping. The simulator passes `config.consensus` through. Unknown modes raise `ValueError`; config loading still rejects them with `ConfigError`.
- **Zero-attacker gate.** When `summary.attacker_count == 0`, `evaluate_result` marks the detection-rate check as `skipped: true` (`passed: true`, with a reason) instead of failing every preset. Human output prints `[SKIP]`, and the HTML report shows a `SKIP` pill and an "applicable checks" detail line. The other three checks still apply.
- **Configured seed/rounds provenance regression test.** CLI `--seed 7 --rounds 50` already wrote `config.seed = 7`, `config.rounds = 50`, and the matching report line after the v0.3.1 fix; a CLI regression test now pins JSON and HTML provenance so the v0.3.0 defect reported in Issue #2 cannot recur.

### Documented (not changed in this patch)

- Added [`docs/model-boundaries.md`](docs/model-boundaries.md) and report "Known simplifications" text covering the remaining Issue #2 design gaps: plagiarist quality is not copied from the best honest miner, payout is proportional rather than winner-takes-all, immunity suppresses detection rather than protecting only against deregistration, `strength` raises detection probability instead of payoff, rounds reset state, and `tempo` is metadata only.
- README configuration and model sections now label `tempo` as provenance metadata and describe the immunity/`strength` semantics explicitly.
- Added external-trial record for Issue #2 in `docs/external-trials.md`.

### Added

- 7 new tests (total **79**): mean-mode stake weighting, mean vs median difference, unknown consensus mode rejection, consensus mode changing a simulation, CLI seed/rounds provenance in JSON and report, and zero-attacker gate/report behavior.

## 0.3.1 — 2026-12-25

Response to the first external trial: [Issue #1 — external trial, Swift Bot
Labs](https://github.com/KOL2016/subnet-red-team-kit/issues/1), run against
v0.3.0 (`bd138a1`, 52 tests). This release changes model semantics; results
produced by 0.3.0 are not directly comparable (notably `attack_roi` and every
stake-dependent number). **Historical note:** this release's `miner_stake_weight`
default was `1.0`; v0.3.3 changed the default to `0.0` and all v0.3.1 numbers
shown in docs are retained as `w = 1.0` ablation references only.

### Fixed (model correctness, Issue #1)

- **Validator-row normalization.** `yuma_consensus` clamps negative scores and
  normalizes each validator row to sum to 1 before the stake-weighted median.
  Issue example `[0.9, 0.1]` + `[0.01, 0.09]` with equal stake now yields
  `[0.5, 0.5]`. Negative validator stake is rejected.
- **All-zero consensus / "nobody paid".** An all-zero matrix returns zeros
  instead of uniform shares. `RoundMetrics.nobody_paid` is set when total gross
  rewards are zero or less; `summary.payout_status` is `"nobody paid"` for a run
  with no paid round; the console and report print a payout banner.
- **Miner stake now affects rewards (historical; default changed to `0.0` in
  v0.3.3).** New `miner_stake_weight` config field
  (v0.3.1 default `1.0`, range `[0, 1]`). `compute_rewards` applies
  `factor_j = (1 − w) + w · n · stake_j / Σ stake` and renormalizes. `w = 0`
  recovers pure validator-consensus accounting; equal miner stakes are neutral.
  v0.3.3 flips the default to `0.0` (stake-neutral).
- **Honest ROI.** Registration cost is charged once and amortized over the
  horizon; the total reward pool over the horizon is 1 abstract unit (each round
  allocates `1 / rounds`). `net_attacker` is no longer clipped at zero, so ROI
  can be negative down to `-1.0`. ROI semantics: `0` = break-even, `1.0` = 100%
  return. The old report's "1.0 = break-even" wording was wrong and is fixed.
- **Uncertainty labelling and multi-seed runs.** Single-seed bootstrap is
  labelled `ci_scope = "round-to-round"` with `ci_method` and `seeds`. `redteam
  run --seeds N` runs consecutive seeds and reports the cross-seed 2.5%–97.5%
  percentile range of per-seed means plus `seed_min` / `seed_max` / `seed_std`;
  `result.json` adds `seed_summaries`.
- **Per-attack measured parameters.** `AttackSpec` accepts optional
  `quality_multiplier` (`>= 0`, finite) and `detectability` (`[0, 1]`); `Miner`
  carries both; `strength` is documented and tested as detection-only. Added
  `redteam calibrate --measured FILE` accepting three JSON shapes, rejecting
  unknown attack types with exit code 2, and listing `measured_overrides`.
- **Console detection reporting.** Per-attack `detected=` now prints
  `mean_detection_rate` over all rounds, not the last round, and is labelled
  `(mean over all rounds)`. The final-round value remains in JSON.
- **Alpha direction documentation.** Corrected "higher alpha means more
  concentration" to lower alpha = more concentration, with a test guarding the
  Gini direction.

### Added

- `redteam/sensitivity.py` and `redteam sensitivity --config ... [--rounds]
  [--seed] [--seeds] [--out]`: one-at-a-time sweeps of `registration_cost`,
  `detector_sensitivity`, `attacker_share`, and `colluder_validator_fraction`,
  each with metrics, 95% CI, and balanced-gate status; writes
  `sensitivity.json` and `sensitivity.md`; marks inapplicable axes (e.g. no
  colluder miners).
- 20 new offline tests (total **72**): consensus zero/row-normalization/Gini
  direction, miner-stake weighting, negative ROI and one-time cost, nobody paid,
  per-attack overrides, measured calibration, multi-seed determinism and CI
  labelling, sensitivity sweep and CLI, version consistency.
- `docs/external-trials.md`, `docs/case-study-glassbox.md`,
  `docs/reports/sensitivity/sensitivity.json`, and
  `docs/reports/sensitivity/sensitivity.md`.
- Regenerated v0.3.1 evidence in README, `docs/case-study-subnet8.md`,
  `docs/interactions.md`, `PITCH.md`, `PITCH-2MIN.md`, `docs/architecture.md`,
  `docs/interoperability.md`, and `docs/index.html`.

### Changed

- Version is `0.3.1` in `redteam/__init__.py`, `pyproject.toml`, and
  `redteam --version` (now read from `__version__`).
- `README.md` now states 72 tests, new demo numbers, cross-seed subnet 8 range
  `[0.41%, 34.87%]`, measured-import format, sensitivity section, external
  trial record, GlassBox boundary, and updated limitations.
- Subnet 8 case study rewritten: v0.3.1 primary seed 42 gives attacker share
  28.92%, capture 1.424, ROI 4.561; across 20 seeds mean 10.81% with range
  `[0.41%, 34.87%]`; `miner_stake_weight = 0.0` ablation reproduces the old
  8.67% share and shows the old model was consensus-only.
- Interaction lab regenerated: both Sybil+colluder and plagiarist+spammer are
  now super-additive (clear) under the stake-aware model.
- Old video recordings remain v0.2-era and are labelled as such.

### Verification

- `python -m unittest discover -s tests`: Ran 72 tests, OK (Python 3.13,
  Windows, offline; CI targets Python 3.11/3.12).
- `python -m redteam --version`: `subnet-red-team-kit 0.3.1`.
- `python -m redteam run --config examples/subnet_a.toml` and
  `examples/subnet8_calibrated.json` succeed; `--seeds 20` succeeds.
- `python -m redteam sensitivity --config examples/subnet_a.toml` writes JSON
  and Markdown.

### Not included / limitations

- The simulator still does not execute a subnet's own scoring code. Measured
  overrides narrow the gap; they do not close it.
- No real Incentive CI output has yet been converted to the `--measured` JSON
  shape; only the three documented shapes and synthetic values are tested.
- Drafting happened before repository authentication was available; the commit,
  public Issue reply, release tag, and Pages update were published afterward on
  2026-12-25.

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

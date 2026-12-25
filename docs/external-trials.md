# External trials and Issue #1 resolution

This page records external testing of Subnet Red Team Kit, what was found, and
what changed. It is intentionally separate from marketing claims: an external
trial is useful because it finds defects the author missed.

## Trial 1 — Swift Bot Labs, 25 December 2026

- **Tester:** Swift Bot Labs (`swiftbotlabs@gmail.com`, GitHub
  `swiftbotlabs`), author of the scoring harness
  [Incentive CI](https://github.com/swiftbotlabs/incentive-ci).
- **Artifact tested:** `main` at commit `bd138a1` (24 December 2026), which is
  v0.3.0 with 52 tests.
- **Public report:** https://github.com/KOL2016/subnet-red-team-kit/issues/1
  (title: `external trial — Swift Bot Labs`).
- **Environment:** Linux, Python 3.14, offline; they read the repo in full and
  re-ran each number with our own functions.

### What they confirmed working

- Quickstart works as written with no install; three configs, snapshot, and
  calibrate run without errors.
- 52 of 52 tests passed; the same config and seed produced byte-identical
  `result.json`.
- Wrong input exits with one clear line and exit code 2.
- The README states openly what the model is not.

### Defects reported and resolution in v0.3.1

| # | Reported defect (Issue #1) | Root cause in v0.3.0 | Fix in v0.3.1 | Regression tests |
|---:|---|---|---|---|
| 1 | Simulator never runs the subnet's scoring code; every attacker is two constants, so a design that pays copiers and one that stops them get the same report | `QUALITY_MULTIPLIER` / `DETECTABILITY` were module constants; no per-attack config | `AttackSpec` accepts optional `quality_multiplier` and `detectability`; `Miner` carries both; `redteam calibrate --measured FILE` imports measured values (three accepted JSON shapes, unknown type exits 2) | `test_per_attack_overrides_quality_and_detectability`, `test_attack_measured_overrides_are_parsed`, `test_invalid_attack_override_is_rejected`, `tests/test_sensitivity.py` calibrate `--measured` tests |
| 2 | If every miner gets 0, everybody is paid equally (`yuma_consensus` returns equal shares) | Zero total consensus fell into a uniform fallback | All-zero matrix returns zeros; `RoundMetrics.nobody_paid`; `payout_status = "nobody paid"`; report banner; console line `Payout: nobody paid (all miner rewards are zero)` | `test_all_zero_scores_return_zeros_not_uniform`, `test_all_zero_consensus_reports_nobody_paid` |
| 3 | Validator rows were not normalized to sum to 1 before the median; `[0.9, 0.1]` vs `[0.01, 0.09]` gave `[0.1, 0.9]` instead of `[0.5, 0.5]` | Weighted median used raw validator outputs | Each row clamps negatives and normalizes to sum 1 (all-zero row stays zero) before the median; resulting consensus still normalized; equal stake on the Issue example returns `[0.5, 0.5]` | `test_rows_are_normalized_before_median`, `test_single_zero_row_is_handled`, `test_lower_alpha_means_higher_stake_concentration` |
| 4 | Miner stake changes nothing; sybil's 0.08 and colluder's 1.5 stake factors have no effect | Rewards used consensus weights only; miner stakes never entered `compute_rewards` | v0.3.1 added `miner_stake_weight` (then default 1.0, range [0, 1]); `factor_j = (1-w) + w * n * stake_j / sum(stake)` renormalized. **v0.3.3 follow-up:** after on-chain confirmation that miner stake does not change payout, the default is now `0.0` (stake-neutral); `1.0` is an explicit ablation | `test_miner_stake_changes_simulation_rewards`, `test_miner_stake_weight_zero_ignores_miner_stakes`, `test_invalid_miner_stake_weight_is_rejected`, `test_default_miner_stake_weight_is_stake_neutral` |
| 5 | 95% interval covers only one drawn population; only 18/40 (demo) and 23/40 (subnet 8) other-seed results fell inside it | Bootstrap resampled rounds of a single seed and was not labelled | Single-seed CI now labelled `round-to-round`; `--seeds N` runs consecutive seeds and reports cross-seed 2.5%–97.5% percentile range with `seed_min`/`seed_max`/`seed_std`; `result.json` includes `seed_summaries` | `test_multi_seed_reports_cross_seed_ci_and_is_deterministic`, `test_single_seed_labels_round_to_round_ci`, `test_cli_seeds_writes_cross_seed_result` |
| 6 | Attack ROI clipped at 0; cost charged every round though registration is one-time; 100x fee still printed 0.0 instead of negative | `max(0, gross - cost)` per attacker; per-round cost; ROI did not distinguish loss | One-time cost amortized over horizon; net not clipped; ROI = `(horizon gross − total cost) / total cost`, down to `-1.0`; `0` = break-even, `1.0` = 100% return; report wording corrected | `test_roi_supports_negative_values_and_one_time_cost`, `tests/test_sensitivity.py::test_sweep_shows_negative_roi_at_high_registration_cost` |
| 7 (small) | `docs/architecture.md` said higher alpha means more concentration; measured Gini 0.61 at alpha 1.2 vs 0.20 at alpha 3.0 | Wording error | Architecture and configuration comments corrected: lower alpha means more concentration; README comment fixed | `test_lower_alpha_means_higher_stake_concentration` guards the direction |
| 8 (small) | Console `detected=` was last round only; with 199 rounds lazy detection changed from 37.5% to 25% | Per-attack printer read `final_detection_rate` | Added `mean_detection_rate` over all rounds; console prints it with `(mean over all rounds)`; report column renamed; final detection remains in JSON | covered by per-attack and CLI tests; report test checks content |

### Independent confirmation of our own review of Incentive CI

While preparing the response, our separate trial of Incentive CI 0.4.3 found
three of its own rough edges: the test suite is not Windows-clean without
symlink privilege, wall time from China is 50–115 s rather than "about 10 s",
and `--json` contains raw inputs rather than the computed verdict. Details are
in the local working notes under `srtk-work/external-trials/`; not included in
the public repo. These are feedback for the partner tool, not defects in this
repository.

### The interoperability answer

Swift Bot Labs asked: "Those measured numbers could replace your constants from
point 1. If that is useful to you, tell us the format."

Our answer: yes, and the format is the `--measured` JSON documented in
[`interoperability.md`](interoperability.md). The simplest bridge is a mapping
from our attack type to measured `quality_multiplier` and `detectability` (with
optional `strength`):

```json
{
  "lazy": {"quality_multiplier": 0.40, "detectability": 0.30},
  "plagiarist": {"quality_multiplier": 0.90, "detectability": 0.80}
}
```

The division of labor stays honest: Incentive CI runs the subnet's real scoring
code and measures what each cheat earns; Subnet Red Team Kit turns those numbers
into pre-deployment what-if simulations, policy gates, cross-seed ranges, and
sensitivity sweeps. Neither claims to replace the other. The simulator still
does not execute a subnet's scoring code; the gap is narrowed, not closed.

### Verification on v0.3.1

The following commands were run locally on 25 December 2026 (Windows, Python
3.13, offline):

```text
python -m redteam --version                  -> subnet-red-team-kit 0.3.1
python -m unittest discover -s tests         -> Ran 72 tests ... OK
python -m redteam run --config examples/subnet_a.toml --out ...  -> succeeds, numbers in README
python -m redteam run --config examples/subnet8_calibrated.json --out ... --seeds 20 -> succeeds
python -m redteam sensitivity --config examples/subnet_a.toml --out docs/reports/sensitivity -> succeeds
```

Status as of 2026-12-25: code fixes, tests, docs, and regenerated numbers are
published on `master` (commit `c027cb6`). The public reply on
[Issue #1](https://github.com/KOL2016/subnet-red-team-kit/issues/1) and the
`v0.3.1` release are the public response to this trial.

### Follow-up trial and resolution in v0.3.3 (26 December 2026)

After reading the v0.3.1 reply, Swift Bot Labs clarified the mainnet behavior
behind point 4: on Bittensor a miner's own stake does not change what it is
paid, and many paid miners carry zero stake. They also attached a real
Incentive CI JSON export (`incentive-ci-json.zip`, containing
`sn13-run.json`, generated with Incentive CI 0.4.4 from
`incentive-ci run examples/sn13 --json`) to show the actual output shape: a
plain JSON list of rows with `strategy`, `role`, `case`, `hotkey`, and
`per_hotkey` fields, with a future schema-wrapped
`{"schema": "incentive-ci/run-v1", "rows": [...]}` form documented upstream.

Resolution in v0.3.3:

- **Stake-neutral default.** `miner_stake_weight` now defaults to `0.0` in
  `SubnetConfig`, `from_dict`, and the generated TOML. Configs that omit the
  field adopt `0.0`; `1.0` remains available only as an explicit stake-overlay
  ablation.
- **Real Incentive CI adapter.** `redteam/incentive_ci.py` and
  `redteam convert-incentive-ci --input --out [--map STRATEGY=ATTACK]` convert
  both plain-list and schema-wrapped output. `calibrate --measured` auto-detects
  Incentive CI files. Default map is `copier -> plagiarist`, `splitter -> sybil`;
  per case the attacker `per_hotkey` is divided by the `field` baseline, and the
  highest ratio across cases becomes the conservative `quality_multiplier`.
  Unmapped strategies such as `inflater` are reported, not force-mapped.
- **Real fixture.** `tests/fixtures/incentive_ci_sn13.json` is the real
  `sn13-run.json` from the ZIP (79 rows). Conversion yields `plagiarist`
  quality multiplier `0.625027295` and `sybil` `0.5`; duplicate identical
  `honest`/`field` rows are skipped idempotently, conflicting duplicates raise.
- **Evidence regenerated.** README, demo/subnet 8/testnet case studies,
  sensitivity, interactions, PITCH, and report text now use the v0.3.3 default.
  Former `w = 1.0` numbers are labelled as ablations.
- **Tests.** `python -m unittest discover -s tests` reports `Ran 86 tests ...
  OK`; `python -m redteam --version` reports `subnet-red-team-kit 0.3.3`.
- **Release.** Tag and release `v0.3.3` and a public reply on Issue #1 record
  this resolution.

Remaining boundary: the adapter maps payouts to SRTK's attack archetypes; it
still does not execute a subnet's scoring code, and `inflater` and other
Incentive CI strategies outside the default map require an explicit analyst
mapping.

## Trial 2 — OoJae (Clearance, netuid 756), 25 December 2026

- **Tester:** OoJae, operator of Clearance (Track 1 subnet on testnet netuid
  756), GitHub [`OoJae`](https://github.com/OoJae), repo
  [`OoJae/clearance-subnet`](https://github.com/OoJae/clearance-subnet).
- **Artifact tested:** `main` at commit `bd138a1` (v0.3.0, 52 tests), macOS,
  Python 3.13.
- **Public report:** https://github.com/KOL2016/subnet-red-team-kit/issues/2
  (title: `external trial — OoJae (Clearance, netuid 756)`).

### What they confirmed working

- Quickstart ran as written; 52 of 52 tests passed.
- `scripts/export_metagraph.py` read their subnet on the first try in about
  4 seconds with bittensor 11.3.11.
- `calibrate` rejects netuid 756 with a clear message because the subnet has
  one validator and the kit requires at least three.

### Defects and resolution

| # | Reported issue (Issue #2) | Resolution | Regression tests |
|---:|---|---|---|
| 1 | `consensus = "mean"` was never read; every result was identical to `weighted_median`; `tempo` also had no effect | v0.3.2 implements stake-weighted mean without median clipping; unknown modes rejected; `tempo` documented as metadata only | `test_mean_mode_uses_stake_weighted_mean_without_median_clipping`, `test_mean_mode_differs_from_weighted_median_when_weight_is_concentrated`, `test_unknown_consensus_mode_is_rejected`, `test_consensus_mode_mean_changes_simulation` |
| 2 | `run --seed 7 --rounds 50` still reported "Seed 42 · 200 rounds" | Already fixed in v0.3.1; v0.3.2 adds a CLI regression test pinning JSON and HTML provenance | `test_cli_seed_and_rounds_override_are_saved_in_json_and_report` |
| 3 | Clean subnet with zero attackers failed all presets on Detection rate | v0.3.2 marks the detection check `skipped: true`, passes the gate on applicable checks, and renders `[SKIP]` / `SKIP` in console and report | `test_zero_attacker_subnet_passes_all_gate_presets`, `test_zero_attackers_skips_detection_check` |
| 4 | Plagiarists copy 0.98 of their own random quality, not the best honest miner; winner-takes-all payout is absent | Documented as known gaps in [`model-boundaries.md`](model-boundaries.md) and in every report; planned for next minor line | — |
| 5 | Immunity suppresses detection for `immunity_rounds`, while chain immunity only protects against deregistration | Documented as a known semantic gap; planned alignment with deregistration or metadata-only treatment | — |
| 6 | `strength` raises detection probability, so stronger attacks earn less | Documented as detection-only and not attack power; planned separation of payoff from detectability | — |

OoJae also requested memory-based, multi-week attacks (a second hotkey joining
late, pausing after a bad week, submitting a seal after the deadline). The
current simulator resets state every round; this is listed as a planned feature
in [`model-boundaries.md`](model-boundaries.md), not an implemented feature.

### Verification on v0.3.2

```text
python -m unittest discover -s tests       -> Ran 79 tests ... OK
python -m redteam --version                -> subnet-red-team-kit 0.3.2
python -m redteam run --config examples/subnet_a.toml --seed 7 --rounds 50
  -> config.seed=7, config.rounds=50, report "Seed 7 · 50 rounds"
```

Status as of 2026-12-25: v0.3.2 code, tests, and docs are on `master`; the
public reply on Issue #2 and the `v0.3.2` release are the response to this
trial.

## Other conversations (not submission evidence)

- **OoJae / Clearance:** an exchange about the Clearance subnet's audit and
  miner documentation (`https://github.com/OoJae/clearance-subnet`). It is a
  collaboration lead at most; no Clearance claim, code, or dataset is part of
  this submission.
- **OoJae / GlassBox:** see [`case-study-glassbox.md`](case-study-glassbox.md).
  The GlassBox audit is about our testnet miner build, not this simulator.

## Open items

- Swift Bot Labs has not yet re-run v0.3.3; their retest is the next external
  check. v0.3.3 already applies their `miner_stake_weight = 0.0` correction and
  consumes their real `sn13` Incentive CI JSON as a committed fixture.
- The adapter currently auto-maps only `copier -> plagiarist` and
  `splitter -> sybil`. Other Incentive CI strategies (`inflater`, etc.) require
  an explicit `--map` decision; no default mapping is claimed.
- OoJae's Issue #2 design gaps (plagiarist copying the best honest miner,
  winner-takes-all payout, immunity semantics, `strength` payoff separation,
  multi-round memory) remain documented in [`model-boundaries.md`](model-boundaries.md)
  and are scheduled for the next minor line, not v0.3.3.
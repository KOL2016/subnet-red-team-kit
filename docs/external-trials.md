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
| 4 | Miner stake changes nothing; sybil's 0.08 and colluder's 1.5 stake factors have no effect | Rewards used consensus weights only; miner stakes never entered `compute_rewards` | New `miner_stake_weight` (default 1.0, range [0, 1]); `factor_j = (1-w) + w * n * stake_j / sum(stake)` renormalized; `w = 0` recovers pure consensus; equal stakes are neutral; all-zero effective weight gives zero | `test_miner_stake_changes_simulation_rewards`, `test_miner_stake_weight_zero_ignores_miner_stakes`, `test_invalid_miner_stake_weight_is_rejected` |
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

## Other conversations (not submission evidence)

- **OoJae / Clearance:** an exchange about the Clearance subnet's audit and
  miner documentation (`https://github.com/OoJae/clearance-subnet`). It is a
  collaboration lead at most; no Clearance claim, code, or dataset is part of
  this submission.
- **OoJae / GlassBox:** see [`case-study-glassbox.md`](case-study-glassbox.md).
  The GlassBox audit is about our testnet miner build, not this simulator.

## Open items

- Swift Bot Labs has not yet re-run v0.3.1; their retest is the next external
  check.
- The measured import has been tested with synthetic JSON and the documented
  three shapes, not with a real Incentive CI output file (Incentive CI does not
  yet emit this schema). A small adapter or a joint format decision is the next
  step if the partnership continues.
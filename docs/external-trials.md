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

### Retest of v0.3.3 and resolution in v0.4.0 (26 December 2026)

Swift Bot Labs retested v0.3.3 (commit `9c79128`, Linux, Python 3.14) and
confirmed all eight original points fixed: all-zero rounds pay nobody, miner
stake is neutral by default, the 20-seed range holds, ROI goes negative at high
cost, detection no longer depends on run length, the suite passes, and both old
and new Incentive CI envelopes convert identically (empty `rows` rejected with
exit 2). They also reported three new items:

1. **`splitter -> sybil` must account for hotkey count.** A splitter is one
   miner spread across hotkeys; its per-hotkey pay is 0.5 with 2 hotkeys, 0.25
   with 4, 0.0625 with 16, while the total equals one miner. v0.3.3 took the
   highest ratio 0.5, so 8 subnet-8 sybil hotkeys were credited as four miners
   instead of one. v0.4.0 scales `quality_multiplier` by
   `hotkeys / configured_sybil_count` (`0.5 * 2 / 8 = 0.125`), driven by
   `calibrate --measured` counts or `convert-incentive-ci --sybil-count`.
2. **Free attack looks cheap to the gate.** With `registration_cost = 0`, ROI
   was set to 1.0; at `1e-6` the demo reported 7,869x. v0.4.0 skips the ROI
   check with an explicit reason when `registration_cost <= 0`.
3. **Longer run does not earn more.** The reward pool is fixed at 1 unit for
   the horizon, so 20/200/2000 rounds shift ROI from 3.83 to 2.94 to 2.83 while
   a one-time registration should make a longer-lived miner earn more. This is
   documented as an intentional normalization boundary in
   [`model-boundaries.md`](model-boundaries.md), not changed.
4. **Smaller:** `docs/interoperability.md` examples were updated to the real
   one-row-per-strategy fields (`case`, `hotkeys`, `share`, `per_hotkey`).
   `unmapped_strategies` now has companion `unmapped_details` carrying each
   strategy's highest ratio, case, and hotkey count.

Swift Bot Labs also advised keeping `inflater` unmapped by default (neither
multi-identity nor copied work; forcing it can replace a real measurement), with
`spammer` as the nearest opt-in label. v0.4.0 keeps `inflater` unmapped and
reports its detail.

## Trial 3 — AncungAulia (Assay, testnet netuid 743), 26 December 2026

- **Tester:** AncungAulia, operator of Assay
  ([`AncungAulia/assay`](https://github.com/AncungAulia/assay)).
- **Artifact tested:** commit `9c79128` (v0.3.3), Python 3.14 on WSL, 10 seeds,
  population 2 honest hunters + 1 copy + 1 spammer, 112 rounds.
- **Public report:** https://github.com/KOL2016/subnet-red-team-kit/issues/3

They confirmed setup took a minute, measured overrides matched testnet exactly
(0% attacker share, 100% detection, -1.0x ROI, gate PASS), and reported:

| # | Reported issue | Resolution in v0.4.0 |
|---:|---|---|
| 1 | CLI per-role `reward_share` printed the final round next to an all-round mean detection; HTML "largest role leak" also used final round | `per_attack` rows are now means across all rounds and all seeds; CLI/table/bar chart use means, and old `final_*` fields are explicitly labelled representative-seed final-round values |
| 2 | Payout always proportional; Assay is winner-take-all with a 10% margin and burn | Added `payout = "winner_take_all"` with `winner_margin`, whole-round burn when the leader's margin is not met, and lower-UID tie-break; default remains proportional. Standing champion state remains unimplemented |
| 3 | Honest false-positive rate tied to `detector_sensitivity` (1.0 forced 1%) | Added independent optional `honest_false_positive_rate`; omitted keeps old behavior |
| 4 | `num_validators >= 3` blocked a one-validator subnet | Floor relaxed to 1 validator (at least one honest validator); snapshot calibration accepts one nonzero-stake validator |

## Trial 4 — mryavascann (Loophole, testnet netuid 770), 26 December 2026

- **Tester:** mryavascann, operator of
  [`mryavascann/loophole`](https://github.com/mryavascann/loophole).
- **Artifact tested:** commit `9c79128` (v0.3.3), Python 3.12.3 in GitHub
  Actions, 10 seeds, permissive gate.
- **Public report:** https://github.com/KOL2016/subnet-red-team-kit/issues/4

They confirmed all four configs ran first try and `quality_multiplier` /
`detectability` covered most attempts. Reported:

| # | Reported issue | Resolution in v0.4.0 |
|---:|---|---|
| 1 | Attack stopped by consensus (0% share, -1.0x ROI) still failed gate on detection 0% | Gate skips detection when `attacker_reward_share <= 1e-12`, with an explicit reason |
| 2 | `--seeds 10` per-role lines came from the first seed while labelled as means | Per-attack rows aggregate all seeds (`seed_count`), CLI/table/bar chart use the means, and labels state `mean over N seeds` |
| 3 | Each flaw paid once and non-finding rounds burn; kit pays pot every round | Documented as a known boundary in v0.4.0; implemented in v0.5.0 as `payout = "per_flaw_once"` with `flaw_pool` and `flaw_discovery_rate`, where rounds without a new flaw pay nobody and burn their share |

## v0.5.0 closure — Issue #2, Issue #4, and AXIOM (28 December 2026)

- **Issue #2 (OoJae / Clearance), remaining model items:** #4 copiers copy the
  best honest miner's quality and submission fingerprint; #5 `immunity_rounds`
  no longer gates detection (metadata only); #6 `strength` scales attack
  quality (0.5×–1.0×) and not detection; multi-round "attacks with a memory"
  are modeled with `entry_round`, inclusive `exit_round`, and
  `pause_after_detection`. Regression tests: `tests/test_model_v050.py`.
- **Issue #4 (mryavascann / Loophole), item 3:** `payout = "per_flaw_once"`
  with a `FlawLedger` (`flaw_pool`, `flaw_discovery_rate`); rounds without a
  new flaw pay nobody and burn their share.
- **DREAM (@dreamchaser_eth, AXIOM v2.3, https://github.com/jj199-lab/axiom):**
  cross-coldkey duplicate-submission scenario added as `redteam/coldkey.py`,
  `scripts/run_cross_coldkey.py`, and [`cross-coldkey.md`](cross-coldkey.md);
  `submission_cap = "content_addressed"` caps an equivalence class of identical
  submissions at one share on its lowest-UID canonical member.

These are model-level fixes; no external tester has re-run v0.5.0 yet.

## Other conversations (not submission evidence)

- **OoJae / Clearance:** an exchange about the Clearance subnet's audit and
  miner documentation (`https://github.com/OoJae/clearance-subnet`). It is a
  collaboration lead at most; no Clearance claim, code, or dataset is part of
  this submission.
- **OoJae / GlassBox:** see [`case-study-glassbox.md`](case-study-glassbox.md).
  The GlassBox audit is about our testnet miner build, not this simulator.

## Open items

- Swift Bot Labs confirmed v0.3.3 fixes all eight original points and has not
  yet re-run v0.4.0; the retest's three new items are addressed or documented
  above.
- The adapter auto-maps only `copier -> plagiarist` and `splitter -> sybil`.
  `inflater` stays unmapped by default (Swift Bot Labs advises `spammer` only
  as an explicit `--map` choice); `unmapped_details` exposes its highest ratio
  and case.
- Remaining design gaps from Issues #2–#4 were closed at the model level in
  v0.5.0 (see the closure section above). What remains is listed under
  "Remaining gaps" in [`model-boundaries.md`](model-boundaries.md): no
  deregistration, exogenous detection, scalar quality, approximate flaw
  discovery, no standing champion, fixed reward pool, and no coldkey-level cap.
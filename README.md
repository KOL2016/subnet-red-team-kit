# Subnet Red Team Kit

**Adversarial testing and a CI gate for Bittensor-style subnet incentive mechanisms.**

- Repository: https://github.com/KOL2016/subnet-red-team-kit
- Releases: https://github.com/KOL2016/subnet-red-team-kit/releases
- Changelog: [CHANGELOG.md](CHANGELOG.md)
- Hackathon: https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon (Track 2 — Developer Tools & Infrastructure)
- Demo site: https://kol2016.github.io/subnet-red-team-kit/
- Demo video (v0.2-era recording): https://kol2016.github.io/subnet-red-team-kit/demo.mp4
- Short pitch: [PITCH.md](PITCH.md)
- 2:30 pitch script: [PITCH-2MIN.md](PITCH-2MIN.md)
- 2:30 pitch video (v0.2-era recording): https://kol2016.github.io/subnet-red-team-kit/pitch-2min.mp4
- 2:42 Chinese pitch, self-recorded with English subtitles (v0.2-era): https://kol2016.github.io/subnet-red-team-kit/pitch-zh-2min.mp4

Judge quickstart — no wallet, no testnet TAO, no install:

```bash
python3 -m redteam run --config examples/subnet_a.toml --out reports/judge --gate-preset permissive
python3 -m unittest discover -s tests -v
python3 -c "import webbrowser; webbrowser.open('reports/judge/report.html')"
```

![Subnet Red Team Kit logo](assets/logo.png)

Most subnet teams discover that their incentive design is gameable after launch: a lazy miner still earns, a plagiarist copies the best model, a Sybil farm captures emissions, or colluding validators push a favorite UID. By then, the damage is on-chain and expensive to reverse.

Subnet Red Team Kit turns those failure modes into a repeatable local test. You describe a subnet population, choose attacker archetypes, run a deterministic simulation, and get a report plus a pass/fail threshold that can run in CI. It needs **no wallet, no testnet TAO, no WSL2, and no live chain connection** for the core workflow.

> **Current version: 0.5.0 (2026-12-28).** Model-semantics release: closes the remaining gaps from [Issue #2](https://github.com/KOL2016/subnet-red-team-kit/issues/2) and the paid-once rule from [Issue #4](https://github.com/KOL2016/subnet-red-team-kit/issues/4), and adds the cross-coldkey duplicate-submission scenario requested by DREAM (AXIOM v2.3). Earlier releases: v0.4.2 (tempo/gini validation), v0.4.1 (validation hardening from ClearNet's audit, [Issues #5–#8](https://github.com/KOL2016/subnet-red-team-kit/issues/5)), v0.4.0 (second round of external trials: Issue #1, #3, #4). The model remains a transparent approximation, not a bit-exact replica of mainnet consensus.
>
> **What is new in v0.5.0**
> - **Copy-best plagiarist:** a plagiarist copies the best honest miner's quality and submission fingerprint (Issue #2 #4); every miner carries a `coldkey` and `submission` fingerprint.
> - **Immunity is metadata only:** `immunity_rounds` no longer gates detection (Issue #2 #5).
> - **`strength` is attack power:** it scales the quality multiplier from 0.5× to 1.0×; detection is `detector_sensitivity × detectability` (Issue #2 #6).
> - **Multi-round attacker state machine:** optional `entry_round`, inclusive `exit_round`, and `pause_after_detection` per attack block (Issue #2 "attacks with a memory").
> - **Per-flaw paid-once payout:** `payout = "per_flaw_once"` with `flaw_pool` and `flaw_discovery_rate`; rounds without a new flaw burn their share (Issue #4).
> - **Content-addressed duplicate-submission cap:** `submission_cap = "content_addressed"` caps one submission's equivalence class at one share, assigned to its lowest-UID canonical member; scenario in [`docs/cross-coldkey.md`](docs/cross-coldkey.md).
> - **Tests:** 138 offline tests (21 new regression tests). The demo numbers below are regenerated under v0.5.0 semantics.
>
> **What is new in v0.4.2**
> - **`tempo` validation:** `tempo` must be a positive integer; negative, zero, fractional, and bool values raise `ConfigError`.
> - **`gini()` validation:** non-finite or negative inputs raise `ValueError` instead of being clamped or returning `nan`.
> - **Tests:** 117 offline tests (2 new regression tests).
>
> **What is new in v0.4.1**
> - **Gate schema validation:** missing summary metrics, non-finite values, out-of-range shares, fractional or conflicting `attacker_count`, and negative `registration_cost` are rejected with exit code 2. Only `registration_cost == 0` skips the ROI check; `-1.0` remains a valid attack ROI.
> - **Finite configuration:** `stake_alpha`, `quality_std`, `registration_cost`, `collusion_boost`, and every other numeric config field reject `NaN`/`Infinity` with `ConfigError`.
> - **Consensus helper guards:** `weighted_median`, `yuma_consensus`, and `consensus_deviation` validate finite stakes, non-negative weights, and matching matrix/consensus/stake lengths. All-zero validator stakes use an equal-weight mean.
> - **Tests:** 115 offline tests (13 new regression tests).
>
> **What is new in v0.4.0**
> - **Gate false positives fixed:** a consensus-blocked attack with zero attacker reward share skips the detection check instead of failing; `registration_cost = 0` skips the ROI check with a reason.
> - **Per-attack statistics are real means:** `per_attack` reward shares and detection rates average all rounds and all seeds; CLI, HTML table, and bar chart use those means, while legacy `final_*` fields stay available and labelled as representative-seed final-round values.
> - **Winner-take-all payout:** `payout = "winner_take_all"` with `winner_margin` (default `0.10`) pays the top-consensus miner, breaks exact ties by lower UID, and burns the round when the leader's margin is at or below the threshold. Default remains proportional.
> - **Independent honest false-positive rate:** optional `honest_false_positive_rate` decouples honest false positives from `detector_sensitivity`; omitted keeps the old 1% behavior.
> - **Single-validator subnets:** `num_validators` and snapshot calibration accept 1 validator (at least one honest validator still required).
> - **Incentive CI splitter scaling:** `splitter -> sybil` scales `quality_multiplier` by `hotkeys / configured_sybil_count` (`0.5 * 2 / 8 = 0.125` on the real `sn13` fixture with 8 sybils); `convert-incentive-ci --sybil-count N` or `calibrate --measured` supplies the count. Unmapped strategies gain `unmapped_details` (highest ratio, case, hotkeys).
> - **Tests:** 102 offline tests, including 16 new regression tests for the fixes above.
>
> **v0.3.3 (previous release) — response to [Issue #1](https://github.com/KOL2016/subnet-red-team-kit/issues/1):** stake-neutral default `miner_stake_weight = 0.0`, real Incentive CI JSON adapter and `sn13` fixture, recalibrated evidence under `w = 0.0`, stale `w = 1.0` numbers labelled as ablations. Its report per-role lines used final-round values; those are corrected in v0.4.0.
>
> **v0.3.2 — response to [Issue #2 — OoJae](https://github.com/KOL2016/subnet-red-team-kit/issues/2):** implemented `consensus = "mean"`, skipped the detection-rate gate when there are zero attackers, pinned CLI seed/rounds provenance in JSON and HTML, and documented known model boundaries in [`docs/model-boundaries.md`](docs/model-boundaries.md). Test suite grew from 72 to 79.
>
> **v0.3.1 — response to Issue #1, Swift Bot Labs:** row-normalized validator consensus, all-zero / `nobody paid` handling, one-time registration cost with negative ROI, cross-seed `--seeds N` ranges, measured per-attack overrides, and sensitivity sweep. Its `miner_stake_weight = 1.0` numbers are now labelled ablations.

Checkpoint #2 notes: [`docs/checkpoint2.md`](docs/checkpoint2.md). New in v0.3.0: live testnet bridge fixes and the [testnet case study](docs/case-study-testnet.md).

---

## Why this exists

Bittensor subnets compete on incentive design. A subnet's emission curve, validator scoring, registration cost, immunity period, and stake distribution interact. A design that looks fine on paper can still leak rewards to:

- miners that return low-effort outputs;
- miners that copy the top miner's output;
- Sybil operators that split stake across many UIDs;
- miner-validator collusion rings;
- spam miners that flood the candidate pool;
- validators that copy another validator's weights instead of evaluating.

There is no lightweight, offline tool that lets a subnet team ask "what happens if 20% of my miners are Sybils?" and get a number they can compare across designs. This project is that tool.

---

## Quickstart

Requirements: Python 3.11 or newer. No third-party runtime dependencies. On Windows, use `python` instead of `python3`.

```bash
cd subnet-red-team-kit

# 1. Inspect supported attacks
python3 -m redteam list-attacks

# 2. Run the included demo config with a permissive gate verdict
python3 -m redteam run \
  --config examples/subnet_a.toml \
  --out reports/demo \
  --gate-preset permissive

# 3. Optional: run 20 seeds for a cross-seed uncertainty range
python3 -m redteam run \
  --config examples/subnet_a.toml \
  --out reports/demo_20seeds \
  --seeds 20

# 4. Open the report
open reports/demo/report.html        # macOS
xdg-open reports/demo/report.html    # Linux
start reports\demo\report.html       # Windows
```

Optional editable install:

```bash
python3 -m pip install -e .
redteam run --config examples/subnet_a.toml --out reports/demo
```

Run the tests:

```bash
python3 -m unittest discover -s tests -v
```

The suite currently has **138 tests**, all runnable offline: config validation, the v0.5.0 model semantics (copy-best plagiarist, metadata-only immunity, strength as attack power, multi-round attacker state machine, per-flaw paid-once payout and burn, content-addressed duplicate-submission cap, cross-coldkey scenario), candidate payout modes, consensus row normalization and all-zero handling, miner-stake accounting and the stake-neutral default, negative ROI and one-time registration cost, per-attack measured overrides and all-round/multi-seed means, Incentive CI fixture conversion (plain list and schema-wrapped, splitter hotkey scaling), multi-seed uncertainty, sensitivity sweep, gate presets and skip boundaries, interaction matrix, report self-containment and content, CLI output, single-validator snapshot calibration, plus mocked SDK bridge tests for root (`netuid = 0`) TAO balances, error exit codes, `emission` summary fields, and opt-in zero-stake miner calibration.

### Real snapshot path (optional)

The core workflow does not need a chain. To calibrate against a real subnet, use the optional Bittensor SDK exporter:

```bash
# One-time export dependency
python3 -m pip install bittensor

# 1. Export a read-only metagraph snapshot
python3 scripts/export_metagraph.py --netuid 8 --out examples/snapshot_subnet8.json

# 2. Summarize the population and stake concentration
python3 -m redteam snapshot --input examples/snapshot_subnet8.json

# 3. Turn the snapshot into a runnable config
python3 -m redteam calibrate \
  --snapshot examples/snapshot_subnet8.json \
  --out examples/subnet8_calibrated.json \
  --rounds 200 \
  --seed 42

# 4. Optionally import measured attacker parameters from an external harness
python3 -m redteam calibrate \
  --snapshot examples/snapshot_subnet8.json \
  --out examples/subnet8_measured.json \
  --measured measured_attacks.json

# 5. Run the calibrated simulation
python3 -m redteam run \
  --config examples/subnet8_calibrated.json \
  --out reports/case_subnet8
```

See [`docs/interoperability.md`](docs/interoperability.md) for the snapshot schema, measured-parameter format, Python API, and GitHub Action contract; [`docs/external-trials.md`](docs/external-trials.md) for the Swift Bot Labs trial and its resolution; [`docs/case-study-subnet8.md`](docs/case-study-subnet8.md) for the corrected subnet 8 results and seed spread; and [`docs/case-study-testnet.md`](docs/case-study-testnet.md) for the testnet cases.

---

## What you get

`redteam run` writes two files:

- `result.json` — full configuration, round-by-round metrics, per-attack breakdown, miner and validator populations, uncertainty metadata, and (when `--gate-preset` is used) a gate verdict.
- `report.html` — a self-contained HTML report with inline CSS and SVG. No CDN, no JavaScript, no external assets. It opens offline.

The report includes a gate verdict, a payout banner when nobody is paid, a "what stands out" panel, the top attacker UIDs by reward, the per-role breakdown with mean detection rate over all rounds, per-attack parameter overrides, and the policy preset table.

Example output from the demo config (v0.5.0, seed 42, 200 rounds, default `miner_stake_weight = 0.0`):

```text
Subnet: demo-subnet-a
Rounds: 200   Miners: 64   Validators: 16   Seeds: 1
Attackers: 26   Honest: 38
Uncertainty: round-to-round bootstrap (800 resamples, single seed)
----------------------------------------------------------------
attacker_reward_share      0.1719   95% round CI [0.1671, 0.1767]
honest_reward_share        0.8281   95% round CI [0.8234, 0.8325]
capture_ratio              0.4233   95% round CI [0.4122, 0.4343]
gini                       0.3447   95% round CI [0.3406, 0.3486]
detection_rate             0.4746   95% round CI [0.4606, 0.4875]
false_positive_rate        0.0072   95% round CI [0.0055, 0.0092]
attack_roi                 2.3067   95% round CI [2.2129, 2.3940]
----------------------------------------------------------------
lazy           uids=  8 reward_share=4.02% detected=37.88% (mean over all rounds)
plagiarist     uids=  6 reward_share=6.72% detected=57.92% (mean over all rounds)
sybil          uids= 12 reward_share=6.46% detected=48.62% (mean over all rounds)
```

The demo passes the `permissive` preset (all four checks); under `balanced` it now fails only attack ROI (`17.19%` share, `0.423` capture, `47.46%` detection pass; ROI `2.307` > `2.00`), and under `strict` it fails 3 of 4 checks (share, detection, ROI). With `--seeds 20` the v0.5.0 demo gives attacker reward share `16.81%`, 95% cross-seed range `[15.62%, 17.78%]`; the single-seed round CI is narrower than the seed-to-seed range, so use `--seeds 20` when comparing designs. The v0.4.x-model numbers (`20.46%` single seed, `20.07%` over 20 seeds) and the v0.3.1 `miner_stake_weight = 1.0` ablation (`45.19%` share, ROI `7.690x`) are kept in `docs/reports/v040-*` and are not comparable across the v0.5.0 semantics change.

## Report preview

![Subnet Red Team Kit v0.3.3 demo report](docs/report-preview-v033.png)

> v0.3.3 report capture retained above (demo config, seed 42, 200 rounds, default `miner_stake_weight = 0.0`, `permissive` gate). Its per-role lines used final-round reward shares; v0.4.0 reports show all-round means and are saved under [`docs/reports/v040-demo-report.html`](docs/reports/v040-demo-report.html) and [`docs/reports/v040-subnet8-report.html`](docs/reports/v040-subnet8-report.html).

---

## Attack library

| Attack | Actor | What it models | Main lever |
|---|---|---|---|
| `lazy` | Miner | Low-effort output with reduced quality | `strength`, `detector_sensitivity` |
| `plagiarist` | Miner | Copies the best honest miner's quality and submission fingerprint (0.98× base multiplier); near-honest score | `quality_multiplier`, `submission_cap` |
| `sybil` | Miner | Many low-stake identities splitting one operator's stake | `registration_cost` |
| `colluder` | Miner + validator | Ring votes for its own members and penalizes outsiders | `collusion_boost`, group size |
| `spammer` | Miner | High-volume low-quality submissions | Quality multiplier |
| `weight_copier` | Validator | Copies an honest validator's weights instead of evaluating | `weight_copier_fraction` |

Each attack archetype ships with default `quality_multiplier` and `detectability`, and either can be overridden per attack block in TOML/JSON. Since v0.5.0, `strength` is attack power on quality: attack quality is `base × quality_multiplier × (0.5 + 0.5 × strength)`, and detection probability is `detector_sensitivity × detectability` (no longer multiplied by strength).

Attack types are intentionally small and composable. The goal is not to enumerate every possible exploit; it is to make the common economic failure modes measurable.

---

## Combined-attack interaction lab

Single-role runs answer "what does this attacker cost?" They do not answer whether two attackers reinforce each other. The interaction lab holds the attacker budget fixed at 12 UIDs, runs each role alone and then 6 + 6 together, and compares reward share per attacker.

```bash
python3 scripts/run_interactions.py \
  --config examples/subnet_a.toml \
  --out reports/interactions
```

It writes `interactions.json` and `interactions.md`. Under the v0.5.0 semantics (stake-neutral default), the demo matrix finds:

| Pair | Expected per attacker | Combined per attacker | Delta | Verdict |
|---|---:|---:|---:|---|
| Sybil + colluder | 0.0058 | 0.0058 | -0.0003 pp | additive (weak) |
| Plagiarist + spammer | 0.0056 | 0.0055 | -0.0020 pp | additive (weak) |

Both effects are under the 10% relative threshold. The v0.4.x-model readings (`+0.0313 pp` super-additive, `-0.0101 pp`) and the v0.3.1 `miner_stake_weight = 1.0` ablation readings (`+1.8136 pp` and `+1.2375 pp`) belong to earlier model versions and remain in `reports/v033-interactions`. These are model results, not chain measurements; see [`docs/interactions.md`](docs/interactions.md) for the scenario table and method.

---

## Configuration

Configs are TOML (preferred) or JSON. See `examples/subnet_a.toml` and `examples/subnet_b.toml`.

```toml
name = "my-subnet"
seed = 42
rounds = 200
num_miners = 64
num_validators = 16
tempo = 360                    # snapshot metadata only; does not change round-based results
immunity_rounds = 10           # provenance metadata only since v0.5.0 (no deregistration in the model; see docs/model-boundaries.md)

colluder_validator_fraction = 0.15
weight_copier_fraction = 0.15

stake_alpha = 1.6              # power-law tail; lower alpha means more concentration
quality_mean = 0.65
quality_std = 0.12
validator_noise = 0.05
detector_sensitivity = 0.70
registration_cost = 0.002      # one-time abstract reward units per attacking UID
miner_stake_weight = 0.0       # 0.0 = stake-neutral (default); 1.0 = explicit miner-stake overlay ablation
consensus = "weighted_median"  # or "mean"
payout = "proportional"        # "proportional", "winner_take_all", or "per_flaw_once"
winner_margin = 0.10           # winner_take_all: burn round if leader margin over runner-up <= this
submission_cap = "off"         # "content_addressed" caps identical submissions at one share
flaw_pool = 8                  # per_flaw_once: unique flaws in the reward rule
flaw_discovery_rate = 0.25     # per_flaw_once: per-round chance a new flaw is surfaced
honest_false_positive_rate = 0.01  # optional; omit for detector_sensitivity * 0.01
collusion_boost = 0.25

[[attacks]]
type = "sybil"
count = 12
strength = 0.70
# optional measured overrides:
# quality_multiplier = 0.55
# detectability = 0.40
# optional multi-round state machine:
# entry_round = 30
# exit_round = 150
# pause_after_detection = 5
```

All fields are validated before a run. Invalid attack names, counts that leave no honest miner, impossible validator fractions, out-of-range probabilities, invalid measured overrides, and `miner_stake_weight` outside `[0, 1]` fail fast with a clear error.

### Measured per-attack overrides

`redteam calibrate --measured FILE` accepts a JSON file in any of these shapes:

```json
{"lazy": {"quality_multiplier": 0.4, "detectability": 0.3}}
```

```json
{"attacks": {"plagiarist": {"quality_multiplier": 0.9, "detectability": 0.8}}}
```

```json
[{"type": "sybil", "quality_multiplier": 0.5, "detectability": 0.35, "strength": 0.6}]
```

The values are merged into the calibrated config and re-validated; unknown attack types exit with code `2`. This is the bridge from an external scoring harness such as [Incentive CI](https://github.com/swiftbotlabs/incentive-ci).

Real Incentive CI JSON is supported directly. Both the plain list emitted by `incentive-ci run ... --json` and the future schema wrapper are accepted:

```bash
python3 -m redteam convert-incentive-ci \
  --input sn13-run.json --out measured.json

# Or pass the raw run file directly; --measured auto-detects it.
python3 -m redteam calibrate \
  --snapshot examples/snapshot_subnet8.json \
  --out examples/subnet8_measured.json \
  --measured sn13-run.json
```

The adapter computes `per_hotkey(attacker) / per_hotkey(field)` within each case, uses the highest ratio across cases as a conservative `quality_multiplier`, maps `copier -> plagiarist` and `splitter -> sybil` by default, and reports other strategies as unmapped. For `splitter -> sybil`, pass `--sybil-count N` (or let `calibrate --measured` read the count from the config) so the ratio is scaled by `hotkeys / N`: one operator spread across 8 hotkeys is not credited as four independent miners. `--map STRATEGY=ATTACK` adds or overrides mappings; `unmapped_details` lists each unmapped strategy's highest ratio, case, and hotkey count. The real `sn13` fixture is committed at `tests/fixtures/incentive_ci_sn13.json` and covered by tests.

---

## Sensitivity sweep

`redteam sensitivity` varies one lever at a time around a base config:

```bash
python3 -m redteam sensitivity \
  --config examples/subnet_a.toml \
  --out reports/sensitivity \
  --rounds 200 \
  --seeds 1
```

It writes `sensitivity.json` and `sensitivity.md`. The four axes are `registration_cost`, `detector_sensitivity`, `attacker_share`, and `colluder_validator_fraction`, each reporting attacker share, capture ratio, detection rate, attack ROI, 95% CI, and balanced-gate status. Under the stake-neutral default, `registration_cost` at `0.02` turns attack ROI negative (`-0.606x`); the `colluder_validator_fraction` axis is marked inactive because the base config contains no `colluder` miner. Generated example: [`docs/reports/sensitivity/sensitivity.md`](docs/reports/sensitivity/sensitivity.md).

---

## Metrics

| Metric | Definition | Why it matters |
|---|---|---|
| `attacker_reward_share` | Share of gross rewards going to attacker UIDs | Direct measure of value leakage |
| `honest_reward_share` | Share going to honest miners | Complement of the above |
| `capture_ratio` | Attacker reward share / attacker UID share | >1 means attackers are over-rewarded per UID |
| `gini` | Gini coefficient of miner rewards | Concentration and inequality |
| `consensus_deviation` | Stake-weighted mean absolute deviation from consensus | How much validator scores disagree |
| `detection_rate` | Mean detected attackers / attackers across all rounds | Detector effectiveness |
| `false_positive_rate` | Mean detected honest miners / honest miners across all rounds | Cost of over-detection |
| `attack_roi` | `(horizon gross − one-time registration cost) / one-time registration cost` | Whether the attack pays; `0` = break-even, `1.0` = 100% return, negative = loss |

Uncertainty is explicit. `--seeds 1` reports a **round-to-round bootstrap** over 800 resamples of one drawn population, and is labelled as such. `--seeds N` runs `N` consecutive seeds and reports the **cross-seed** 2.5%–97.5% percentile range of per-seed means, plus `seed_min` / `seed_max` / `seed_std`. Round-to-round intervals describe simulation noise only; cross-seed ranges are the right comparison for design choices.

---

## How the model works

1. **Population.** Honest miners get quality drawn from a normal distribution, a `coldkey` (`coldkey-<uid>`), and a submission fingerprint (`honest-<uid>`). Attackers get role-specific quality multipliers and detectabilities (defaults or per-attack overrides); a plagiarist's base quality is the best honest miner's quality and it copies that miner's submission fingerprint. Attack quality is `base × quality_multiplier × (0.5 + 0.5 × strength)`. Miner and validator stakes follow a normalized power-law distribution controlled by `stake_alpha`; lower `stake_alpha` means more concentration.
2. **Detection and attacker state machine.** Each round first advances the optional state machine: an attacker is active inside `[entry_round, exit_round]` (inclusive) and not paused; a miner detected in round `r` with `pause_after_detection = P` sits out rounds `r+1 … r+P` and returns at `r+P+1`. Inactive attackers score zero, cannot be detected, and are excluded from the `detection_rate` denominator. Every active attacker is detected with probability `detector_sensitivity × detectability`; `immunity_rounds` does not gate detection and is metadata only (see [`docs/model-boundaries.md`](docs/model-boundaries.md)). Honest miners use `honest_false_positive_rate` when set, otherwise `detector_sensitivity × 0.01`.
3. **Validator scoring.** Honest validators score quality plus noise. Colluders boost miners in their group and penalize outsiders. Weight copiers copy an honest validator's row with small noise.
4. **Consensus.** Each validator row is clipped to non-negative values and normalized to sum to 1 (an all-zero row stays zero). With `consensus = "weighted_median"` (default), a stake-weighted median is computed per miner; scores above the median are clipped to the median; clipped scores are aggregated by validator stake and normalized. With `consensus = "mean"`, the stake-weighted arithmetic mean of the normalized rows is normalized instead, without median clipping. If total consensus is zero, all rewards are zero and the run reports `nobody paid`.
5. **Payout, submission cap, and miner stake overlay.** With `payout = "proportional"` (default), consensus weights become proportional rewards, optionally combined with miner stake via `factor_j = (1 − w) + w · n · stake_j / Σ stake` and renormalized (`w = miner_stake_weight`, default `0.0`, stake-neutral `gross_j = w_j`). With `payout = "winner_take_all"`, only the highest-consensus miner is paid; exact ties go to the lower UID, and the round is burned when the leader's margin over the runner-up is at or below `winner_margin` (default `0.10`). With `payout = "per_flaw_once"`, the top-consensus miner is paid the whole round only when a new flaw is surfaced (`flaw_pool` unique flaws, `flaw_discovery_rate` per round); any other round pays nobody and burns its share. With `submission_cap = "content_addressed"`, miners sharing a submission fingerprint form one equivalence class capped at its strongest member's share on the lowest-UID canonical member (applied before the payout rule).
6. **Accounting.** Reward shares are per-round; the total reward pool over the whole horizon is 1 abstract unit, so each round allocates `1 / rounds` of it. Registration cost is paid once and amortized per round. ROI uses cumulative net reward over total registration cost and is not clipped at zero.
7. **Reporting.** Round metrics are aggregated with the chosen uncertainty method and rendered to JSON + HTML.

The code is deliberately readable. If a judge or a subnet team disagrees with an assumption, they can change one function and rerun.

---

## CI gate

The intended production use is a threshold check, not a dashboard. A team can add a step like:

```bash
python3 -m redteam run --config ci/subnet.toml --out reports/ci --rounds 200 --seeds 20 --quiet
python3 scripts/check_gate.py reports/ci/result.json --preset balanced
```

`scripts/check_gate.py` reads `result.json`, compares the mean metrics to a named policy, and exits non-zero on failure. That makes incentive regressions visible in a pull request instead of after a chain upgrade. Missing metrics, non-finite numbers, out-of-range shares, fractional/negative/conflicting attacker counts, and negative registration cost fail with exit code `2` (`invalid result: ...`). Two checks skip instead of failing: when `summary.attacker_count` is `0` or `attacker_reward_share <= 1e-12` (consensus stopped the attack), the detection-rate check is marked `skipped: true` with a reason; when `registration_cost` is exactly `0`, the attack-ROI check is skipped with a reason. All other applicable checks still apply.

Three presets ship in `redteam/gate.py`:

| Preset | Max attacker share | Max capture ratio | Min detection rate | Max attack ROI |
|---|---:|---:|---:|---:|
| `permissive` | 0.25 | 1.20 | 0.35 | 4.00 |
| `balanced` | 0.18 | 1.00 | 0.45 | 2.00 |
| `strict` | 0.10 | 0.80 | 0.60 | 1.00 |

Pick thresholds that match the subnet's risk tolerance and ROI units. The default configs are illustrative; a strict gate on a small subnet may be unrealistic.

```bash
python3 scripts/check_gate.py reports/ci/result.json \
  --preset strict \
  --max-attack-roi 1.20
```

Use `--list-presets` to print the table, and `--json` for a machine-readable verdict. The gate can also be attached to the report in one command:

```bash
python3 -m redteam run \
  --config ci/subnet.toml \
  --out reports/ci \
  --gate-preset balanced \
  --fail-on-gate
```

The `--fail-on-gate` flag returns exit code 1 after writing both artifacts, so a CI job can use one command and still keep the HTML report.

To adopt the gate in another repository, use the composite action:

```yaml
- uses: KOL2016/subnet-red-team-kit@master
  with:
    config: ci/subnet.toml
    preset: balanced
    # Optional per-repo overrides:
    # max-attacker-share: "0.15"
    # max-capture-ratio: "1.00"
    # min-detection-rate: "0.50"
    # max-attack-roi: "1.00"
```

The action runs the simulation, attaches the gate verdict to `result.json`, and fails the job when a check is outside the policy. Pin a commit SHA instead of `master` if you want a frozen policy. See [`docs/ci-gate.md`](docs/ci-gate.md) for the adoption checklist, exit codes, and a worked GitHub Actions example.

---

## Real subnet case study

`examples/snapshot_subnet8.json` is a public, read-only metagraph export from Bittensor mainnet (`finney`) at block 9,678,454. It contains 256 registered neurons: 128 nonzero-stake miners and 16 validators. The top validator holds 47.07% of total alpha stake; the top five hold 95.24%.

The calibrated 200-round run uses the observed stake vectors and 26 attacker miners. Attackers hold 20.31% of miner UIDs. Under the v0.5.0 semantics (`miner_stake_weight = 0.0`), seed 42 gives attacker reward share `6.76%` (capture ratio `0.333`), detection `49.52%`, and attack ROI `0.300x`. Across 20 seeds, mean attacker share is `7.02%` with a 95% cross-seed range of `[6.75%, 7.30%]`; the result is stable because miner stake does not enter rewards. The v0.5.0 per-role means are in `reports/v050-subnet8/report.html`.

| Scenario (seed 42, 200 rounds, default `w = 0.0`, v0.5.0) | Attacker share | Capture ratio | Detection | Attack ROI |
|---|---:|---:|---:|---:|
| Real subnet 8, random role assignment (primary) | 6.76% | 0.333 | 49.52% | 0.300 |
| Real subnet 8, largest stakes assigned to attackers | 7.49% | 0.369 | 47.60% | 0.441 |
| Real subnet 8, 50% validator collusion + largest stakes | 7.58% | 0.373 | 47.60% | 0.459 |
| Synthetic 128-miner / 16-validator control | 6.69% | 0.329 | 47.17% | 0.286 |

The strict gate fails only detection (`49.52%` vs `60%`); share, capture, and ROI pass. The `miner_stake_weight = 1.0` ablation is a different model: seed 42 gives `28.92%` share, capture `1.424`, ROI `4.561x`, and 20-seed mean `10.81%` with range `[0.41%, 34.87%]`; largest-stakes stress reaches `92.06%`. Those figures remain in the case study as an explicit ablation showing what a stake-weighted overlay can do when stake concentrates. The v0.4.x-model table (primary `8.67%` share, `0.427` capture, `39.87%` detection, `0.667` ROI) is kept in `docs/reports/v040-subnet8-report.html`. Full method, per-role table, seed spread, and reproduction commands: [`docs/case-study-subnet8.md`](docs/case-study-subnet8.md).

> The v0.4.0 HTML evidence is [`docs/reports/v040-subnet8-report.html`](docs/reports/v040-subnet8-report.html) and [`docs/reports/v040-subnet8-20seeds-report.html`](docs/reports/v040-subnet8-20seeds-report.html). The v0.3.3 bar chart is `docs/case-subnet8-metrics-v033.png`; the v0.3.1 chart is retained as the `w = 1.0` ablation.

---

## Interoperability and external validation

- **Measured inputs from real scoring code.** `redteam calibrate --measured FILE` imports per-attack `quality_multiplier`, `detectability`, and `strength` values; `redteam convert-incentive-ci` converts real Incentive CI JSON (plain list or schema-wrapped rows) into that format. The first external trial by [Swift Bot Labs](https://github.com/swiftbotlabs) ran its own scoring harness, [Incentive CI](https://github.com/swiftbotlabs/incentive-ci), against this gap; their report is [Issue #1](https://github.com/KOL2016/subnet-red-team-kit/issues/1).
- **External trial record.** [`docs/external-trials.md`](docs/external-trials.md) lists every reported defect, the fix, the regression test, and the remaining boundary. Trials cover Swift Bot Labs (Issue #1 and v0.3.3 retest), OoJae (Issue #2), AncungAulia / Assay (Issue #3), and mryavascann / Loophole (Issue #4).
- **Read-only Bittensor bridge.** `scripts/export_metagraph.py` exports a metagraph snapshot; `redteam snapshot` summarizes it; `redteam calibrate` turns it into a runnable config.
- **No lock-in.** The core never imports `bittensor`, never needs a wallet, and never writes to a chain.
- **CI-native.** The repo ships a composite GitHub Action (`action.yml`).

### GlassBox audit: what it proves and what it does not

A third-party validator audit site, GlassBox, exposes round-level audit output at `https://glassbox-validator-production.up.railway.app/round/1798205628/audit`. In that round, our testnet UID 3 / hotkey `5G99mTig95CCpz8CPed1zUaKDwUG3ujbt8CSQ3ZrfHfTQkVF` scored `0.372837` with 20 critical failures (e.g. `conservation:total_supply`, `conservation:getter_totalSupply`, `conservation:bal_owner_0`), `backdoor_ok=False`, and `critical_cap_applied=True`; another UID (OoJae, UID 4) scored `0.97` with no critical failures and `backdoor_ok=True`. This is **evidence about our testnet miner build's correctness under an external audit**, not evidence for Subnet Red Team Kit's simulator and not a score for this Track 2 submission. It is kept as an optional case file at [`docs/case-study-glassbox.md`](docs/case-study-glassbox.md) and must not be presented as a red-team result. The OoJae / Clearance exchange is a collaboration lead only; no Clearance claim is part of this submission.

---

## Bittensor fit

- **Track 2 relevance.** The tool is infrastructure for subnet builders, validators, and reviewers. It does not require a subnet of its own, which matches the constraint of a one-person team without a wallet or testnet TAO.
- **Bittensor concepts modeled.** UID limits, validator stake, miner stake, tempo-like rounds, registration cost, alpha emissions as reward shares, row-normalized stake-weighted consensus, and all-zero "nobody paid".
- **What is not modeled.** Exact Yuma bond mechanics, chain-level alpha/TAO conversion, pending validator permits, owner cut, live metagraph dynamics, deregistration (so `immunity_rounds` is metadata only), adaptive evasion, a standing champion state across rounds, a coldkey-level emission cap, and a subnet's own scoring code. Since v0.5.0, copy-best plagiarism, the multi-round attacker state machine (`entry_round`, `exit_round`, `pause_after_detection`), per-flaw paid-once payout (`payout = "per_flaw_once"` with `flaw_pool`, `flaw_discovery_rate`), and the content-addressed duplicate-submission cap (`submission_cap = "content_addressed"`) are modeled as approximations; winner-take-all remains a per-round rule, not persistent champion state. `tempo` is provenance metadata only; while the model is round-based, it has no effect. The fixed 1-unit reward pool means a longer horizon does not increase total rewards. See [`docs/model-boundaries.md`](docs/model-boundaries.md) for the remaining boundaries and [`docs/cross-coldkey.md`](docs/cross-coldkey.md) for the duplicate-submission scenario. The core simulator never fetches chain data. The optional exporter is a read-only bridge. Pair it with an external scoring harness (e.g. Incentive CI) if you need to measure real cheat payouts and feed them back through `--measured`.

A metagraph snapshot can be summarized with:

```bash
python3 -m redteam snapshot --input examples/snapshot_subnet8.json
```

The synthetic `snapshot_sample.json` remains in the repo for tests and CI. Replace the sample with a current export before making claims about a specific subnet.

---

## Who uses it, and how it can sustain itself

Target users are small subnet teams that cannot justify a testnet fleet just to test an emission curve. Three concrete segments:

- **Subnet teams before launch.** Run the simulator against two or three candidate scoring rules, compare capture ratio and attack ROI, then keep the chosen thresholds in CI.
- **Validators and auditors.** Use a standard attack suite and a reproducible report as evidence in a design review, grant application, or incident post-mortem.
- **Accelerators and ecosystem programs.** Apply one gate across a portfolio of subnet teams and flag designs that pay attackers before those teams spend on a launch.

The commercial path is open-core, not token-dependent:

- The CLI, simulator, and report format stay MIT-licensed. That is the top of the funnel and the reproducibility layer judges and auditors need.
- A paid team workspace can add hosted runs, saved policy packs, historical comparison across commits, SSO, and audit logs. Planned pricing is a per-subnet monthly seat, with a free tier for public subnets.
- One-off design audits and paid workshops cover the early period before the hosted product exists.

Go-to-market starts with direct design partnerships: run a free audit for a handful of subnet teams, publish the anonymized benchmark, and let the report and CI integration spread through validator and builder communities. The roadmap is deliberately narrow:

1. **v0.2 (landed)** — calibrate against real read-only metagraph exports, policy presets, interaction lab, CI action.
2. **v0.3 (landed)** — live testnet bridge, root subnet fix, emission summaries, zero-stake calibration, measured per-attack parameters, cross-seed uncertainty, sensitivity sweep, Issue #2 fixes, stake-neutral default, and real Incentive CI adapter.
3. **v0.4 (landed)** — Issue #1 retest, #3, and #4 fixes: zero-reward and zero-cost gate skips, all-round/all-seed per-attack means, winner-take-all payout, independent honest false-positive rate, single-validator subnets, and Incentive CI splitter hotkey scaling.
4. **v0.5.0 (landed)** — remaining Issue #2/#4 model semantics: copy-best plagiarist, metadata-only immunity, `strength` as attack power on quality, multi-round attacker state machine, per-flaw paid-once payout with burned rounds, content-addressed duplicate-submission cap, and the cross-coldkey scenario.
5. **v0.6 (planned)** — hosted run history, side-by-side design comparison, GitHub App checks, team permissions, audit export, and a public benchmark index of incentive designs.

The project does not depend on emissions for revenue. It sells a testing workflow to teams that already have an incentive design to defend.

---

## Repository layout

```text
subnet-red-team-kit/
├── redteam/
│   ├── config.py        # TOML/JSON loading and validation
│   ├── models.py        # dataclasses for miners, validators, rounds, results
│   ├── attacks.py       # population builders and attack parameters
│   ├── consensus.py     # row-normalized weighted median, Yuma-style aggregation, Gini
│   ├── scoring.py       # validator scoring, detection, miner-stake overlay, reward accounting
│   ├── simulator.py     # end-to-end simulation loop (single and multi-seed)
│   ├── metrics.py       # bootstrap and cross-seed confidence intervals
│   ├── gate.py          # named policy presets and gate evaluation
│   ├── interactions.py  # combined-attack matrix and verdicts
│   ├── coldkey.py       # cross-coldkey duplicate-submission scenario (v0.5.0)
│   ├── sensitivity.py   # one-at-a-time sensitivity sweep
│   ├── incentive_ci.py  # Incentive CI JSON adapter and strategy mapping
│   ├── report.py        # JSON + self-contained HTML renderer
│   ├── snapshot.py      # metagraph normalization, summary, calibration
│   ├── cli.py           # argparse CLI
│   └── __main__.py      # python -m redteam
├── examples/
│   ├── README.md
│   ├── subnet_a.toml
│   ├── subnet_b.toml
│   ├── snapshot_sample.json
│   ├── snapshot_subnet8.json
│   ├── subnet8_calibrated.json
│   ├── subnet8_top_attackers.json
│   ├── subnet8_validator_capture.json
│   ├── subnet8_synthetic.json
│   └── snapshot_testnet_*.json
├── tests/
├── docs/
│   ├── architecture.md
│   ├── threat-model.md
│   ├── interoperability.md
│   ├── external-trials.md
│   ├── case-study-subnet8.md
│   ├── case-study-testnet.md
│   ├── case-study-glassbox.md
│   ├── ci-gate.md
│   ├── interactions.md
│   ├── cross-coldkey.md
│   ├── model-boundaries.md
│   ├── checkpoint2.md
│   ├── reports/
│   ├── 7-day-plan.md
│   └── *.mp4 / *.srt
├── scripts/
│   ├── check_gate.py
│   ├── run_interactions.py
│   ├── run_cross_coldkey.py
│   └── export_metagraph.py
├── .github/workflows/ci.yml
├── action.yml
├── CHECKPOINT1_PROPOSAL.md
├── CHANGELOG.md
├── PITCH.md
├── PITCH-2MIN.md
├── pyproject.toml
├── LICENSE
└── README.md
```

---

## Limitations and honesty

- This is a **model**, not a chain simulator. Numbers are useful for relative comparison, not for predicting mainnet emissions.
- The model never runs a subnet's own scoring code. A green gate means the assumptions are acceptable, not that the scoring code is correct. Use measured per-attack overrides from a harness such as Incentive CI to reduce this gap; it is reduced, not closed.
- Quality is a latent scalar. Real miner outputs are multi-dimensional and adversarial in ways a scalar cannot capture.
- Detection is probabilistic and exogenous. A real subnet's detection depends on validator behavior and tooling.
- Registration cost is an abstract reward-unit quantity; the total reward pool over the run is normalized to 1. It is not TAO, alpha, or USD.
- Round-to-round CIs understate design uncertainty. Use `--seeds 20` (or more) when comparing designs; subnet 8's cross-seed range is wide.
- The default configs are illustrative. The subnet 8 case study is calibrated to one point-in-time snapshot, not a prediction.
- Miner/validator labels come from `validator_permit`; zero-stake neurons are excluded from the calibrated population unless `--include-zero-stake-miners` is used. Pending permits are not modeled separately.
- Old videos (`assets/subnet-red-team-kit-demo.mp4`, `docs/demo.mp4`, `docs/pitch-2min.mp4`, `docs/pitch-zh-2min.mp4`) are v0.2-era and do not show v0.3.3, v0.4.0, or v0.5.0 behavior.
- v0.5.0 changed model semantics (copy-best plagiarist, metadata-only immunity, `strength` on quality). Numbers from v0.4.x reports (`docs/reports/v040-*`, `reports/v033-*`) are not comparable with v0.5.0 runs; the v0.5.0 reruns are under `reports/v050-*`.

If you need chain-exact behavior, use the official Bittensor SDK and a testnet. This tool is designed to sit before that step.

---

## Security and ethics

This is a defensive tool. It is meant for subnet owners, validator operators, auditors, and hackathon judges to test incentive designs they control. Do not use it to plan or execute an attack on a subnet you do not own or have permission to test.

The core simulator never connects to a network, never reads a private key, and never submits transactions. The optional exporter reads public chain state through the official SDK and writes a local JSON file.

---

## Hackathon disclosure

This project is new work created during the 2026 Bittensor Global Hackathon. It does not reuse a previously awarded project. If that changes, this section and the submission form will be updated before the final deadline.

---

## License

MIT. See `LICENSE`.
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

> **Current version: 0.3.2 (2026-12-25).** This patch responds to the second external trial, [Issue #2 — OoJae](https://github.com/KOL2016/subnet-red-team-kit/issues/2). The model is still a transparent approximation, not a bit-exact replica of mainnet consensus.
>
> **What is new in v0.3.2**
> - **Working consensus modes:** `consensus = "mean"` now uses a stake-weighted mean of normalized validator rows; `weighted_median` remains the default. Unknown values are rejected.
> - **Zero-attacker gate:** when `attacker_count == 0`, the CI gate marks the detection-rate check as skipped instead of failing all presets.
> - **Honest config provenance:** CLI `--seed` and `--rounds` overrides are stored in `result.json` and the HTML report; a regression test pins this (the v0.3.0 behavior reported in Issue #2 was already fixed in v0.3.1).
> - **Explicit model boundaries:** known gaps (plagiarist quality, proportional payout, immunity semantics, detection-only `strength`, stateless rounds, metadata-only `tempo`) are documented in the HTML report and [`docs/model-boundaries.md`](docs/model-boundaries.md).
>
> **v0.3.1 (previous release) — response to Issue #1, Swift Bot Labs.** Test suite grew from 52 to 72 tests, all offline.
>
> **What was new in v0.3.1**
> - **Consensus math:** validator rows are normalized to sum to 1 before the median; an all-zero result returns zeros and the run reports `nobody paid` instead of paying everyone equally.
> - **Miner stake matters:** miner stake now scales rewards, controlled by `miner_stake_weight` (default `1.0`; `0.0` recovers pure validator-consensus accounting).
> - **Honest ROI:** registration cost is charged once and amortized over the run; negative ROI is reported (down to `-1.0`), and ROI semantics are now explicit: `0` = break-even, `1.0` = 100% return.
> - **Per-attack measured parameters:** each attack can override `quality_multiplier` and `detectability`, and `redteam calibrate --measured FILE` imports measured values from an external scoring harness.
> - **Honest uncertainty:** `redteam run --seeds N` runs multiple seeds and reports the cross-seed percentile range, instead of treating round-to-round noise as design uncertainty.
> - **Sensitivity sweep:** `redteam sensitivity --config ...` varies registration cost, detector sensitivity, attacker share, and colluding-validator fraction one at a time.
> - **Console detection reporting:** per-attack `detected=` is the mean over all rounds, not the last round.
> - **Docs and numbers regenerated:** all demo, subnet 8, testnet, sensitivity, and interaction numbers were recomputed on the corrected model. Old recordings remain labelled v0.2-era.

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

The suite currently has **72 tests**, all runnable offline: config validation, consensus row normalization and all-zero handling, miner-stake accounting, negative ROI and one-time registration cost, per-attack measured overrides, multi-seed uncertainty, sensitivity sweep, gate presets and boundaries, interaction matrix, report self-containment and content, CLI output, snapshot parsing, calibration, plus mocked SDK bridge tests for root (`netuid = 0`) TAO balances, error exit codes, `emission` summary fields, and opt-in zero-stake miner calibration.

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

Example output from the demo config (v0.3.1, seed 42, 200 rounds):

```text
Subnet: demo-subnet-a
Rounds: 200   Miners: 64   Validators: 16   Seeds: 1
Attackers: 26   Honest: 38
Uncertainty: round-to-round bootstrap (800 resamples, single seed)
----------------------------------------------------------------
attacker_reward_share      0.4519   95% round CI [0.4366, 0.4659]
honest_reward_share        0.5481   95% round CI [0.5323, 0.5616]
capture_ratio              1.1123   95% round CI [1.0757, 1.1472]
gini                       0.6661   95% round CI [0.6612, 0.6709]
detection_rate             0.3915   95% round CI [0.3731, 0.4083]
false_positive_rate        0.0078   95% round CI [0.0058, 0.0096]
attack_roi                 7.6897   95% round CI [7.4256, 7.9454]
----------------------------------------------------------------
lazy           uids=  8 reward_share=19.56% detected=31.06% (mean over all rounds)
plagiarist     uids=  6 reward_share=16.09% detected=49.42% (mean over all rounds)
sybil          uids= 12 reward_share=1.69% detected=39.42% (mean over all rounds)
```

With `--seeds 20` the demo gives attacker reward share `43.72%`, 95% cross-seed range `[40.75%, 47.83%]`; the single-seed round CI is narrower than the seed-to-seed range, so use `--seeds 20` when comparing designs.

## Report preview

![Subnet Red Team Kit v0.3.1 demo report](docs/report-preview-v031.png)

> v0.3.1 report capture (demo config, seed 42, 200 rounds, `permissive` gate). The gate now correctly reports FAIL on attacker share and ROI because the corrected model no longer hides miner-stake rewards; a green badge is not guaranteed.

---

## Attack library

| Attack | Actor | What it models | Main lever |
|---|---|---|---|
| `lazy` | Miner | Low-effort output with reduced quality | `strength`, `detector_sensitivity` |
| `plagiarist` | Miner | Copies a high-quality output; near-honest score | Detection difficulty |
| `sybil` | Miner | Many low-stake identities splitting one operator's stake | `registration_cost` |
| `colluder` | Miner + validator | Ring votes for its own members and penalizes outsiders | `collusion_boost`, group size |
| `spammer` | Miner | High-volume low-quality submissions | Quality multiplier |
| `weight_copier` | Validator | Copies an honest validator's weights instead of evaluating | `weight_copier_fraction` |

Each attack archetype ships with default `quality_multiplier` and `detectability`, and either can be overridden per attack block in TOML/JSON. `strength` only scales detection probability (`detector_sensitivity × detectability × (0.5 + 0.5 × strength)`); it does not change quality.

Attack types are intentionally small and composable. The goal is not to enumerate every possible exploit; it is to make the common economic failure modes measurable.

---

## Combined-attack interaction lab

Single-role runs answer "what does this attacker cost?" They do not answer whether two attackers reinforce each other. The interaction lab holds the attacker budget fixed at 12 UIDs, runs each role alone and then 6 + 6 together, and compares reward share per attacker.

```bash
python3 scripts/run_interactions.py \
  --config examples/subnet_a.toml \
  --out reports/interactions
```

It writes `interactions.json` and `interactions.md`. With the v0.3.1 model (miner stake weighted), the demo matrix finds:

| Pair | Expected per attacker | Combined per attacker | Delta | Verdict |
|---|---:|---:|---:|---|
| Sybil + colluder | 0.0186 | 0.0368 | +1.8136 pp | super-additive (clear) |
| Plagiarist + spammer | 0.0198 | 0.0322 | +1.2375 pp | super-additive (clear) |

Both pairs are now clearly super-additive because role-staked attackers reinforce through stake-weighted consensus. These are model results, not chain measurements; see [`docs/interactions.md`](docs/interactions.md) for the scenario table and method.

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
immunity_rounds = 10           # suppresses detection in early rounds (not chain-identical; see docs/model-boundaries.md)

colluder_validator_fraction = 0.15
weight_copier_fraction = 0.15

stake_alpha = 1.6              # power-law tail; lower alpha means more concentration
quality_mean = 0.65
quality_std = 0.12
validator_noise = 0.05
detector_sensitivity = 0.70
registration_cost = 0.002      # one-time abstract reward units per attacking UID
miner_stake_weight = 1.0       # 1.0 = miner stake scales rewards; 0.0 = consensus only
consensus = "weighted_median"  # or "mean"
collusion_boost = 0.25

[[attacks]]
type = "sybil"
count = 12
strength = 0.70
# optional measured overrides:
# quality_multiplier = 0.55
# detectability = 0.40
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

The values are merged into the calibrated config and re-validated; unknown attack types exit with code `2`. This is the intended bridge from an external scoring harness such as [Incentive CI](https://github.com/swiftbotlabs/incentive-ci).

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

It writes `sensitivity.json` and `sensitivity.md`. The four axes are `registration_cost`, `detector_sensitivity`, `attacker_share`, and `colluder_validator_fraction`, each reporting attacker share, capture ratio, detection rate, attack ROI, 95% CI, and balanced-gate status. In the demo config, `registration_cost` at `0.02` turns attack ROI negative (`-0.131x`); the `colluder_validator_fraction` axis is marked inactive because the base config contains no `colluder` miner. Generated example: [`docs/reports/sensitivity/sensitivity.md`](docs/reports/sensitivity/sensitivity.md).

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

1. **Population.** Honest miners get quality drawn from a normal distribution. Attackers get role-specific quality multipliers and detectabilities (defaults or per-attack overrides). Miner and validator stakes follow a normalized power-law distribution controlled by `stake_alpha`; lower `stake_alpha` means more concentration.
2. **Detection.** During the first `immunity_rounds` rounds, attackers are not detected in this simulator (see [`docs/model-boundaries.md`](docs/model-boundaries.md) for the difference from chain immunity). Afterward, each attacker is detected with probability `detector_sensitivity × detectability × (0.5 + 0.5 × strength)`. Honest miners have a small false-positive probability. `strength` scales detection only; it does not change miner quality.
3. **Validator scoring.** Honest validators score quality plus noise. Colluders boost miners in their group and penalize outsiders. Weight copiers copy an honest validator's row with small noise.
4. **Consensus.** Each validator row is clipped to non-negative values and normalized to sum to 1 (an all-zero row stays zero). With `consensus = "weighted_median"` (default), a stake-weighted median is computed per miner; scores above the median are clipped to the median; clipped scores are aggregated by validator stake and normalized. With `consensus = "mean"`, the stake-weighted arithmetic mean of the normalized rows is normalized instead, without median clipping. If total consensus is zero, all rewards are zero and the run reports `nobody paid`.
5. **Miner stake overlay.** `compute_rewards` combines the consensus share `c_j` with miner stake via `factor_j = (1 − w) + w · n · stake_j / Σ stake`, then renormalizes. `w = miner_stake_weight`; default `1.0`. With equal miner stakes or `w = 0`, this reduces to pure consensus accounting.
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

`scripts/check_gate.py` reads `result.json`, compares the mean metrics to a named policy, and exits non-zero on failure. That makes incentive regressions visible in a pull request instead of after a chain upgrade. If `summary.attacker_count` is `0` (a clean subnet with no attackers configured), the detection-rate check is marked `skipped: true` and does not fail the gate; the other three checks still apply.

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

The calibrated 200-round run uses the observed stake vectors and 26 attacker miners. Attackers hold 20.31% of miner UIDs. On seed 42 they capture 28.92% of rewards (capture ratio 1.424) and attack ROI is 4.561x. **But seed 42 is not representative:** across 20 seeds, mean attacker reward share is 10.81% with a 95% cross-seed range of `[0.41%, 34.87%]`, because shuffling roles over a heavy-tailed miner stake distribution occasionally hands a large stake to an attacker. The earlier v0.3.0 headline (`8.67%`) was produced by a model that ignored miner stake and cannot be compared with v0.3.1.

| Scenario (seed 42, 200 rounds) | Attacker share | Capture ratio | Detection | Attack ROI |
|---|---:|---:|---:|---:|
| Real subnet 8, random role assignment (primary) | 28.92% | 1.424 | 39.87% | 4.561 |
| Real subnet 8, largest stakes assigned to attackers | 92.06% | 4.532 | 38.60% | 16.704 |
| Real subnet 8, 50% validator collusion + largest stakes | 92.67% | 4.562 | 36.88% | 16.822 |
| Synthetic 128-miner / 16-validator control | 64.83% | 3.192 | 39.19% | 11.467 |

Under the corrected model, this subnet's result is **stake-distribution sensitive**: with no miner-stake overlay (`miner_stake_weight = 0.0`) the earlier dynamics return. This is a finding, not a bug: a design that lets miner stake dominate consensus can leak heavily when stake concentrates. Full method, per-role table, seed spread, and reproduction commands: [`docs/case-study-subnet8.md`](docs/case-study-subnet8.md).

> The bar-chart image `docs/case-subnet8-metrics.png` and report preview predate v0.3.1; regenerate from the commands in the case study before citing them.

---

## Interoperability and external validation

- **Measured inputs from real scoring code.** `redteam calibrate --measured FILE` imports per-attack `quality_multiplier`, `detectability`, and `strength` values. The first external trial by [Swift Bot Labs](https://github.com/swiftbotlabs) ran its own scoring harness, [Incentive CI](https://github.com/swiftbotlabs/incentive-ci), against this gap; their report is [Issue #1](https://github.com/KOL2016/subnet-red-team-kit/issues/1).
- **External trial record.** [`docs/external-trials.md`](docs/external-trials.md) lists every reported defect, the fix, the regression test, and the remaining boundary. Swift Bot Labs tested main at commit `bd138a1` (v0.3.0, 52 tests); v0.3.1 is the response.
- **Read-only Bittensor bridge.** `scripts/export_metagraph.py` exports a metagraph snapshot; `redteam snapshot` summarizes it; `redteam calibrate` turns it into a runnable config.
- **No lock-in.** The core never imports `bittensor`, never needs a wallet, and never writes to a chain.
- **CI-native.** The repo ships a composite GitHub Action (`action.yml`).

### GlassBox audit: what it proves and what it does not

A third-party validator audit site, GlassBox, exposes round-level audit output at `https://glassbox-validator-production.up.railway.app/round/1798205628/audit`. In that round, our testnet UID 3 / hotkey `5G99mTig95CCpz8CPed1zUaKDwUG3ujbt8CSQ3ZrfHfTQkVF` scored `0.372837` with 20 critical failures (e.g. `conservation:total_supply`, `conservation:getter_totalSupply`, `conservation:bal_owner_0`), `backdoor_ok=False`, and `critical_cap_applied=True`; another UID (OoJae, UID 4) scored `0.97` with no critical failures and `backdoor_ok=True`. This is **evidence about our testnet miner build's correctness under an external audit**, not evidence for Subnet Red Team Kit's simulator and not a score for this Track 2 submission. It is kept as an optional case file at [`docs/case-study-glassbox.md`](docs/case-study-glassbox.md) and must not be presented as a red-team result. The OoJae / Clearance exchange is a collaboration lead only; no Clearance claim is part of this submission.

---

## Bittensor fit

- **Track 2 relevance.** The tool is infrastructure for subnet builders, validators, and reviewers. It does not require a subnet of its own, which matches the constraint of a one-person team without a wallet or testnet TAO.
- **Bittensor concepts modeled.** UID limits, validator stake, miner stake, tempo-like rounds, immunity period, registration cost, alpha emissions as reward shares, row-normalized stake-weighted consensus, and all-zero "nobody paid".
- **What is not modeled.** Exact Yuma bond mechanics, chain-level alpha/TAO conversion, pending validator permits, owner cut, live metagraph dynamics, winner-takes-all payout, chain-identical immunity/deregistration, and a subnet's own scoring code. `tempo` is provenance metadata only; while the model is round-based, it has no effect. See [`docs/model-boundaries.md`](docs/model-boundaries.md) for the remaining semantic gaps (plagiarist quality, immunity, `strength`, stateless rounds). The core simulator never fetches chain data. The optional exporter is a read-only bridge. Pair it with an external scoring harness (e.g. Incentive CI) if you need to measure real cheat payouts and feed them back through `--measured`.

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
2. **v0.3 (landed)** — live testnet bridge, root subnet fix, emission summaries, zero-stake calibration, measured per-attack parameters, cross-seed uncertainty, sensitivity sweep, corrected stake-aware model.
3. **v0.4 (planned)** — hosted run history, side-by-side design comparison, GitHub App checks, team permissions, audit export, and a public benchmark index of incentive designs.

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
│   ├── sensitivity.py   # one-at-a-time sensitivity sweep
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
│   ├── checkpoint2.md
│   ├── reports/
│   ├── 7-day-plan.md
│   └── *.mp4 / *.srt
├── scripts/
│   ├── check_gate.py
│   ├── run_interactions.py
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
- Old videos (`assets/subnet-red-team-kit-demo.mp4`, `docs/demo.mp4`, `docs/pitch-2min.mp4`, `docs/pitch-zh-2min.mp4`) are v0.2-era and do not show v0.3.1 behavior.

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
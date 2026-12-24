# Subnet Red Team Kit

**Adversarial testing and a CI gate for Bittensor-style subnet incentive mechanisms.**

- Repository: https://github.com/KOL2016/subnet-red-team-kit
- Release: https://github.com/KOL2016/subnet-red-team-kit/releases/tag/v0.2.0
- Changelog: [CHANGELOG.md](CHANGELOG.md)
- Demo site: https://kol2016.github.io/subnet-red-team-kit/
- Demo video: https://kol2016.github.io/subnet-red-team-kit/demo.mp4
- Short pitch: https://github.com/KOL2016/subnet-red-team-kit/blob/master/PITCH.md
- 2:30 pitch script: [PITCH-2MIN.md](PITCH-2MIN.md)
- 2:30 pitch video: https://kol2016.github.io/subnet-red-team-kit/pitch-2min.mp4
- 2:42 Chinese pitch, self-recorded with English subtitles: https://kol2016.github.io/subnet-red-team-kit/pitch-zh-2min.mp4

Judge quickstart — no wallet, no testnet TAO:

```bash
python3 -m redteam run --config examples/subnet_a.toml --out reports/judge --gate-preset permissive
python3 -m unittest discover -s tests -v
python3 -c "import webbrowser; webbrowser.open('reports/judge/report.html')"
```

![Subnet Red Team Kit logo](assets/logo.png)

Most subnet teams discover that their incentive design is gameable after launch: a lazy miner still earns, a plagiarist copies the best model, a Sybil farm captures emissions, or colluding validators push a favorite UID. By then, the damage is on-chain and expensive to reverse.

Subnet Red Team Kit turns those failure modes into a repeatable local test. You describe a subnet population, choose attacker archetypes, run a deterministic simulation, and get a report plus a pass/fail threshold that can run in CI. It needs **no wallet, no testnet TAO, no WSL2, and no live chain connection** for the core workflow.

> Status: v0.3 (2026-12-24 update) for the 2026 Bittensor Global Hackathon, Track 2 (Developer Tools & Infrastructure). The core simulator stays dependency-free; an optional exporter reads a real metagraph snapshot (verified on `bittensor 11.3.17`, including root `netuid = 0` and live `test` subnets), and public subnet 8 + testnet case studies are included. Checkpoint #2 delivered three CI gate presets, a 12-attacker interaction lab, a composite GitHub Action, and a report with a gate verdict and top leaking UIDs. The model is a transparent approximation, not a bit-exact replica of mainnet consensus.
>
> **What is new in v0.3 (2026-12-24):** fixed a root-subnet `netuid = 0` `UnitMismatchError` crash in `scripts/export_metagraph.py`; added `emission` export plus `emission_gini` / `emission_nonzero_count` summary fields (reveals validator emission concentration when `incentive` is `0.0` at inter-epoch blocks); added opt-in `redteam calibrate --include-zero-stake-miners` for testnet subnets whose non-permit UIDs carry zero on-chain stake (clearly labeled in `stake_source`; `>= 3` staked-validator floor preserved); added a live multi-subnet testnet case study ([`docs/case-study-testnet.md`](docs/case-study-testnet.md)) with browser-openable HTML reports, and grew the offline test suite from 39 to **52 tests**.

Checkpoint #2 notes: [`docs/checkpoint2.md`](docs/checkpoint2.md).

---

## Why this exists

Bittensor subnets compete on incentive design. A subnet's emission curve, validator scoring, registration cost, immunity period, and stake distribution interact. A design that looks fine on paper can still leak rewards to:

- miners that return low-effort outputs;
- miners that copy the top miner's output;
- Sybil operators that split stake across many UIDs;
- miner-validator collusion rings;
- spam miners that flood the candidate pool;
- validators that copy another validator's weights instead of evaluating.

There is currently no lightweight, offline tool that lets a subnet team ask "what happens if 20% of my miners are Sybils?" and get a number they can compare across designs. This project is that tool.

---

## Quickstart

Requirements: Python 3.11 or newer. No third-party runtime dependencies. On Windows, use `python` instead of `python3`.

```bash
cd subnet-red-team-kit

# 1. Inspect supported attacks
python3 -m redteam list-attacks

# 2. Run the included demo config and attach a permissive gate verdict
python3 -m redteam run \
  --config examples/subnet_a.toml \
  --out reports/demo \
  --gate-preset permissive

# 3. Open the report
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

The suite currently has 52 tests: config validation, consensus, determinism,
bounded metrics, gate presets and boundaries, interaction matrix, report
self-containment and content, CLI output, snapshot parsing, calibration, plus
mocked SDK bridge tests for root (`netuid = 0`) TAO balances, error exit codes,
`emission` summary fields, and opt-in zero-stake miner calibration (all runnable
offline without `bittensor` installed).

### Real snapshot path (optional)

The core workflow does not need a chain. To calibrate against a real subnet, use
the optional Bittensor SDK exporter:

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

# 4. Run the calibrated simulation
python3 -m redteam run \
  --config examples/subnet8_calibrated.json \
  --out reports/case_subnet8
```

See [`docs/interoperability.md`](docs/interoperability.md) for the snapshot
schema, Python API, and GitHub Action contract,
[`docs/case-study-subnet8.md`](docs/case-study-subnet8.md) for the 2026-12-08 mainnet
subnet 8 result and sensitivity checks, and
[`docs/case-study-testnet.md`](docs/case-study-testnet.md) for the 2026-12-24 live
`test` netuid 0/1/4/6 + `finney` root 0/8-1 cases (with zero-stake miner mode and
`emission_gini` findings).

---

## What you get

`redteam run` writes two files:

- `result.json` — full configuration, round-by-round metrics, per-attack breakdown, miner and validator populations, and (when `--gate-preset` is used) a gate verdict.
- `report.html` — a self-contained HTML report with inline CSS and SVG. No CDN, no JavaScript, no external assets. It opens offline.

The report includes a gate verdict, a "what stands out" panel, the top attacker
UIDs by reward, the per-role breakdown, and the policy preset table. The console
also prints a summary with 95% bootstrap confidence intervals.

Example output from the demo config:

```
Subnet: demo-subnet-a
Rounds: 200   Miners: 64   Validators: 16
Attackers: 26   Honest: 38
----------------------------------------------------------------
attacker_reward_share      0.2046   95% CI [0.1993, 0.2095]
honest_reward_share        0.7954   95% CI [0.7898, 0.8002]
capture_ratio              0.5036   95% CI [0.4898, 0.5152]
gini                       0.2997   95% CI [0.2935, 0.3050]
detection_rate             0.3915   95% CI [0.3731, 0.4083]
false_positive_rate        0.0078   95% CI [0.0058, 0.0096]
attack_roi                 3.3261   95% CI [3.2401, 3.4048]
----------------------------------------------------------------
lazy           uids=  8 reward_share=5.36% detected=37.50%
plagiarist     uids=  6 reward_share=5.06% detected=66.67%
sybil          uids= 12 reward_share=9.07% detected=41.67%
```

## Report preview

![Subnet Red Team Kit demo report](docs/report-preview.png)

The important reading: in this configuration, attackers hold about 41% of miner UIDs but capture only about 20% of rewards. The `capture_ratio` of 0.50 says they are under-rewarded relative to their UID share. `attack_roi` of 3.33 says the attack is still profitable after the modeled registration cost. That is the kind of tension a subnet designer needs to see.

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

Attack types are intentionally small and composable. The goal is not to enumerate every possible exploit; it is to make the common economic failure modes measurable.

---

## Combined-attack interaction lab

Single-role runs answer "what does this attacker cost?" They do not answer
whether two attackers reinforce each other. The interaction lab holds the
attacker budget fixed at 12 UIDs, runs each role alone and then 6 + 6 together,
and compares reward share per attacker.

```bash
python3 scripts/run_interactions.py \
  --config examples/subnet_a.toml \
  --out reports/interactions
```

It writes `interactions.json` and `interactions.md`. The default matrix on the
demo config finds:

| Pair | Expected per attacker | Combined per attacker | Delta | Verdict |
|---|---:|---:|---:|---|
| Sybil + colluder | 0.0079 | 0.0082 | +0.0314 pp | super-additive (weak) |
| Plagiarist + spammer | 0.0064 | 0.0063 | -0.0103 pp | additive (weak) |

The Sybil + colluder pair extracts slightly more per attacker than the weighted
sum of the single-role runs; the plagiarist + spammer pair is close to additive.
Both effects are under 10% relative, so treat them as directional signals, not
large structural effects. See [`docs/interactions.md`](docs/interactions.md).

---

## Configuration

Configs are TOML (preferred) or JSON. See `examples/subnet_a.toml` and `examples/subnet_b.toml`.

```toml
name = "my-subnet"
seed = 42
rounds = 200
num_miners = 64
num_validators = 16
tempo = 360
immunity_rounds = 10

colluder_validator_fraction = 0.15
weight_copier_fraction = 0.15

stake_alpha = 1.6              # heavy-tailed stake distribution
quality_mean = 0.65
quality_std = 0.12
validator_noise = 0.05
detector_sensitivity = 0.70
registration_cost = 0.002      # abstract reward units per attacking UID
consensus = "weighted_median"  # or "mean"
collusion_boost = 0.25

[[attacks]]
type = "sybil"
count = 12
strength = 0.70
```

All fields are validated before a run. Invalid attack names, counts that leave no honest miner, impossible validator fractions, and out-of-range probabilities fail fast with a clear error.

---

## Metrics

| Metric | Definition | Why it matters |
|---|---|---|
| `attacker_reward_share` | Share of gross rewards going to attacker UIDs | Direct measure of value leakage |
| `honest_reward_share` | Share going to honest miners | Complement of the above |
| `capture_ratio` | Attacker reward share / attacker UID share | >1 means attackers are over-rewarded per UID |
| `gini` | Gini coefficient of miner rewards | Concentration and inequality |
| `consensus_deviation` | Stake-weighted mean absolute deviation from consensus | How much validator scores disagree |
| `detection_rate` | Detected attackers / all attackers | Detector effectiveness |
| `false_positive_rate` | Detected honest miners / all honest miners | Cost of over-detection |
| `attack_roi` | Net attacker reward / modeled registration cost | Whether the attack pays |

Confidence intervals are bootstrap estimates over rounds. They describe simulation noise, not real-world uncertainty.

---

## How the model works

1. **Population.** Honest miners get quality drawn from a normal distribution. Attackers get role-specific quality multipliers. Miner and validator stakes follow a normalized power-law distribution controlled by `stake_alpha`.
2. **Detection.** After the immunity window, each attacker is detected with probability `detector_sensitivity × detectability × (0.5 + 0.5 × strength)`. Honest miners have a small false-positive probability.
3. **Validator scoring.** Honest validators score quality plus noise. Colluders boost miners in their group and penalize outsiders. Weight copiers copy an honest validator's row with small noise.
4. **Consensus.** A stake-weighted median is computed per miner; scores above the median are clipped to the median; clipped scores are aggregated by validator stake and normalized. This is the Yuma-style idea, simplified.
5. **Accounting.** Gross rewards are the normalized consensus weights. Attackers pay `registration_cost` per UID; `attack_roi` uses net reward over total cost.
6. **Reporting.** Round metrics are aggregated with bootstrap confidence intervals and rendered to JSON + HTML.

The code is deliberately readable. If a judge or a subnet team disagrees with an assumption, they can change one function and rerun.

---

## CI gate

The intended production use is a threshold check, not a dashboard. A team can
add a step like:

```bash
python3 -m redteam run --config ci/subnet.toml --out reports/ci --rounds 200 --quiet
python3 scripts/check_gate.py reports/ci/result.json --preset balanced
```

`scripts/check_gate.py` reads `result.json`, compares the mean metrics to a
named policy, and exits non-zero on failure. That makes incentive regressions
visible in a pull request instead of after a chain upgrade.

Three presets ship in `redteam/gate.py`:

| Preset | Max attacker share | Max capture ratio | Min detection rate | Max attack ROI |
|---|---:|---:|---:|---:|
| `permissive` | 0.25 | 1.20 | 0.35 | 4.00 |
| `balanced` | 0.18 | 1.00 | 0.45 | 2.00 |
| `strict` | 0.10 | 0.80 | 0.60 | 1.00 |

Pick thresholds that match the subnet's risk tolerance. A strict gate on a
small subnet may be unrealistic; a permissive gate on a high-emission subnet
may hide a real leak. Individual flags override a preset:

```bash
python3 scripts/check_gate.py reports/ci/result.json \
  --preset strict \
  --max-attack-roi 1.20
```

Use `--list-presets` to print the table, and `--json` for a machine-readable
verdict. The gate can also be attached to the report in one command:

```bash
python3 -m redteam run \
  --config ci/subnet.toml \
  --out reports/ci \
  --gate-preset balanced \
  --fail-on-gate
```

The `--fail-on-gate` flag returns exit code 1 after writing both artifacts, so
a CI job can use one command and still keep the HTML report.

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

The action runs the simulation, attaches the gate verdict to `result.json`, and
fails the job when a check is outside the policy. Pin a commit SHA instead of
`master` if you want a frozen policy. See [`docs/ci-gate.md`](docs/ci-gate.md)
for the adoption checklist, exit codes, and a worked GitHub Actions example.

---

## Real subnet case study

`examples/snapshot_subnet8.json` is a public, read-only metagraph export from
Bittensor mainnet (`finney`) at block 9,678,454. It contains 256 registered
neurons: 128 nonzero-stake miners and 16 validators. The top validator holds
47.07% of total alpha stake; the top five hold 95.24%.

The calibrated 200-round run uses the observed stake vectors and 26 attacker
miners. Attackers hold 20.31% of miner UIDs but capture 8.67% of rewards
(capture ratio 0.427). The modeled attack ROI is 1.068, just above break-even.
A strict gate passes the share and capture checks but fails detection (39.87%
vs 60%) and ROI (1.068 vs 1.00). That is the intended output: a design can look
robust on reward share and still pay attackers to show up.

| Scenario | Attacker share | Capture ratio | Detection | Attack ROI |
|---|---:|---:|---:|---:|
| Real subnet 8, randomized role assignment | 8.67% | 0.427 | 39.87% | 1.068 |
| Real subnet 8, largest stakes to attackers | 9.15% | 0.451 | 38.60% | 1.142 |
| Real subnet 8, 50% validator collusion + largest stakes | 9.20% | 0.453 | 36.88% | 1.138 |
| Synthetic 128-miner / 16-validator control | 8.62% | 0.424 | 39.19% | 1.049 |

![Attack pressure across four subnet 8 scenarios](docs/case-subnet8-metrics.png)

Full method, per-role table, caveats, and reproduction commands:
[`docs/case-study-subnet8.md`](docs/case-study-subnet8.md).

---

## Bittensor fit

- **Track 2 relevance.** The tool is infrastructure for subnet builders, validators, and reviewers. It does not require a subnet of its own, which matches the constraint of a one-person team without a wallet or testnet TAO.
- **Bittensor concepts modeled.** UID limits, validator stake, tempo-like rounds, immunity period, registration cost, alpha emissions as reward shares, and stake-weighted consensus.
- **What is not modeled.** Exact Yuma bond mechanics, chain-level alpha/TAO conversion, pending validator permits, owner cut, and live metagraph dynamics. The core simulator never fetches chain data. `scripts/export_metagraph.py` is an optional, read-only bridge that uses the official Bittensor SDK to write a JSON snapshot; `redteam calibrate` turns that snapshot into a runnable config.

A metagraph snapshot can be summarized with:

```bash
python3 -m redteam snapshot --input examples/snapshot_subnet8.json
```

The real snapshot reports 256 neurons, 128 nonzero-stake miners, and 16
validators. Calibration adds 26 attacker miners, 2 colluding validators, and 2
weight-copying validators.
The synthetic `snapshot_sample.json` remains in the repo for tests and CI.
Replace the sample with a current export before making claims about a specific
subnet.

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

1. **v0.2** — calibrate against real read-only metagraph exports and add a policy-pack format for common subnet families.
2. **v0.3** — hosted run history, side-by-side design comparison, and GitHub App checks.
3. **v0.4** — team permissions, audit export, and a public benchmark index of incentive designs.

The project does not depend on emissions for revenue. It sells a testing workflow to teams that already have an incentive design to defend.

---

## Repository layout

```text
subnet-red-team-kit/
├── redteam/
│   ├── config.py        # TOML/JSON loading and validation
│   ├── models.py        # dataclasses for miners, validators, rounds, results
│   ├── attacks.py       # population builders and attack parameters
│   ├── consensus.py     # weighted median, Yuma-style aggregation, Gini
│   ├── scoring.py       # validator scoring, detection, reward accounting
│   ├── simulator.py     # end-to-end simulation loop
│   ├── metrics.py       # bootstrap confidence intervals
│   ├── gate.py          # named policy presets and gate evaluation
│   ├── interactions.py  # combined-attack matrix and verdicts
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
│   └── subnet8_calibrated.json
├── tests/
├── docs/
│   ├── architecture.md
│   ├── threat-model.md
│   ├── interoperability.md
│   ├── ci-gate.md
│   ├── interactions.md
│   ├── checkpoint2.md
│   ├── case-study-subnet8.md
│   ├── case-subnet8-metrics.png
│   ├── pitch-2min.mp4
│   ├── pitch-zh-2min.mp4
│   ├── pitch-zh-2min.srt
│   └── 7-day-plan.md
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
- Quality is a latent scalar. Real miner outputs are multi-dimensional and adversarial in ways a scalar cannot capture.
- Detection is probabilistic and exogenous. A real subnet's detection depends on validator behavior and tooling.
- Registration cost is an abstract reward unit. It is not TAO, alpha, or USD.
- The core simulator does not sign transactions, hold keys, or touch a live chain. The optional exporter performs a read-only chain query.
- The default configs are illustrative. The subnet 8 case study is calibrated to one point-in-time snapshot, not to a prediction.
- Miner/validator labels come from `validator_permit`. A validator with a permit but zero stake is excluded from the calibrated population; pending permits are not modeled separately.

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

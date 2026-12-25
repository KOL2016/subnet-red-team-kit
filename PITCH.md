# Subnet Red Team Kit — Short Pitch

**Track 2 — Bittensor Developer Tools & Infrastructure**

---

## One line

A local, deterministic red-team simulator that tells a subnet team how much emission leaks to lazy miners, plagiarists, Sybils, colluders, spammers, and weight-copying validators — before they deploy.

---

## The problem

A Bittensor subnet is an incentive system, not just a piece of software. The emission curve, validator scoring, registration cost, immunity period, and stake distribution all interact. A design can look reasonable in a spec and still pay the wrong behavior.

Today, testing those failure modes usually means deploying to testnet, registering UIDs, running miners and validators, and waiting. That is slow and expensive for a small team. There is no lightweight, offline tool that answers "what happens if 20% of my miners are Sybils?" in one command.

The people with this problem are subnet owners designing emissions, validator operators reviewing scoring rules, auditors reviewing incentive design, and accelerators comparing teams.

---

## The product

The kit takes a subnet description and a set of attacker archetypes, runs a deterministic local simulation, and produces:

- a console summary with 95% bootstrap confidence intervals;
- `result.json` with round-by-round data and per-attack breakdowns;
- `report.html`, a self-contained report with inline CSS and SVG;
- a CI gate with named policy presets that fails when attacker reward share,
  capture ratio, detection rate, or attack ROI crosses a threshold.

The core workflow has zero third-party runtime dependencies and runs on Python 3.11+ on Windows, macOS, and Linux. It needs no wallet, no testnet TAO, no WSL2, and no live chain connection.

```bash
python3 -m redteam run --config examples/subnet_a.toml --out reports/demo
python3 scripts/check_gate.py reports/demo/result.json --preset permissive
```

---

## Why this is Track 2

Track 2 asks for developer tools and infrastructure. This is testing infrastructure for the part of a subnet that ordinary code tests miss: the economics.

- **Attack archetypes as first-class config.** `lazy`, `plagiarist`, `sybil`, `colluder`, `spammer`, and `weight_copier` compose in one TOML file. No node setup.
- **Economics, not just accuracy.** The report measures reward share, capture ratio, Gini, detection rate, false-positive rate, and attack ROI. A design can be accurate and still pay attackers.
- **CI-native.** The gate ships with three named presets and supports
  per-threshold overrides. A failed policy becomes a failed pull request, not a
  dashboard someone has to remember to open.
- **Combined-attack lab.** A fixed 12-attacker matrix tests whether two roles
  reinforce each other, not just whether each role pays on its own.
- **Deterministic and auditable.** One seed and one config produce the same `result.json`. A judge or auditor can reproduce every number.
- **Measured-input bridge.** Per-attack `quality_multiplier` and
  `detectability` can be overridden, and `redteam calibrate --measured FILE`
  imports values measured by an external scoring harness such as Incentive CI.
  `redteam convert-incentive-ci` (new in v0.3.3) converts real Incentive CI JSON,
  both the plain list and the schema-wrapped form, into that override file.
- **Cross-seed uncertainty.** `redteam run --seeds N` reports the cross-seed
  range instead of pretending a round-to-round bootstrap is design uncertainty.
- **Sensitivity sweep.** One command varies registration cost, detector
  sensitivity, attacker share, and colluding-validator fraction one at a time.
- **Zero-dependency core.** The simulator runs on a clean Python install, which matters for reviewers who do not want to set up a Bittensor environment. The optional exporter is the only component that imports the official SDK.

The model is a transparent approximation, not a bit-exact replica of mainnet consensus. The README and `docs/architecture.md` state exactly what is and is not modeled. Its limits were tested externally: [Issue #1 — Swift Bot Labs](https://github.com/KOL2016/subnet-red-team-kit/issues/1) found six model defects; v0.3.1 fixed all six, and v0.3.3 applied the follow-up correction that `miner_stake_weight` defaults to `0.0` while adding a real Incentive CI JSON adapter. The outcome is recorded in `docs/external-trials.md`.

---

## Interoperability

- **Plain inputs and outputs.** Configs are TOML or JSON. Results are JSON. Reports are standalone HTML with no external assets. A team can inspect, diff, archive, or feed every artifact into another tool.
- **Read-only Bittensor bridge.** `scripts/export_metagraph.py` uses the official SDK to export a metagraph snapshot. `redteam snapshot` summarizes it. `redteam calibrate` turns it into a runnable config with the observed miner and validator stake vectors.
- **No lock-in.** The core never imports `bittensor`, never needs a wallet, and never writes to a chain. A judge can run the entire demo offline.
- **CI-native packaging.** The repo ships a composite GitHub Action (`action.yml`) so another project can run the simulation and enforce the gate in one step.
- **Extension points.** New attack roles, consensus rules, report panels, and gate presets are isolated modules, documented in `docs/architecture.md`.

---

## Evidence

- **86 unit and integration tests** pass locally (Python 3.13, offline); CI targets Python 3.11 and 3.12. The suite grew from 52 to 72 in v0.3.1, to 79 in v0.3.2, and to 86 in v0.3.3.
- An independent external trial — [Swift Bot Labs, Issue #1](https://github.com/KOL2016/subnet-red-team-kit/issues/1) — ran v0.3.0 and reported six concrete model defects with reproducible numbers. All six are fixed, and a second trial (OoJae, [Issue #2](https://github.com/KOL2016/subnet-red-team-kit/issues/2)) added the v0.3.2 fixes:
  1. validator rows are normalized to sum 1 before consensus;
  2. all-zero rewards return zeros and report `nobody paid`;
  3. `miner_stake_weight` defaults to `0.0` (stake-neutral), with nonzero values as explicit opt-in ablation;
  4. registration cost is charged once and negative ROI is reported;
  5. multi-seed runs report cross-seed uncertainty;
  6. per-attack quality and detectability can be overridden from measured values, including conversion from real Incentive CI JSON.
- The composite GitHub Action is exercised in CI (`action-smoke`). Under the v0.3.3 stake-neutral default the demo config passes the stock `permissive` preset; CI asserts that pass, then asserts that `balanced` fails with exit code 1. The smoke job exercises action plumbing and threshold behavior, not a guaranteed green badge.
- The gate has three presets (`permissive`, `balanced`, `strict`) in one module, so the CLI, action, and HTML report cannot drift. A machine-readable `--json` verdict and `--fail-on-gate` exit code are supported.
- The combined-attack lab holds the attacker budget at 12 UIDs. Under the v0.3.3 default, Sybil + colluder is `super-additive (weak)` at `+0.0313 pp` per attacker and plagiarist + spammer is `additive (weak)` at `-0.0101 pp`; the v0.3.1 `+1.8136 pp` / `+1.2375 pp` findings belonged to the `w = 1.0` stake-overlay ablation.
- A real, read-only subnet 8 snapshot (Bittensor mainnet, block 9,678,454; 128 nonzero-stake miners, 16 validators) was calibrated and run for 200 rounds with 26 attacker miners. Under the v0.3.3 stake-neutral default, seed 42 gives attacker reward share `8.67%` (capture ratio `0.427`, attack ROI `0.667x`). Across 20 seeds, mean attacker share is `8.73%` with a 95% cross-seed range of `[8.36%, 9.07%]`. The v0.3.1 `28.92%` seed-42 share, `4.561x` ROI, and `[0.41%, 34.87%]` 20-seed range belong to the `miner_stake_weight = 1.0` ablation.
- A strict gate on the subnet 8 primary run fails only detection (`39.87%` vs `60%`); share (`8.67%` vs `10%`), capture (`0.427` vs `0.80`), and ROI (`0.667x` vs `1.00`) pass. Under the `w = 1.0` ablation it failed all four checks.
- The demo config (seed 42, 200 rounds, 64 miners, 16 validators, 26 attackers, default `miner_stake_weight = 0.0`) produces: attacker reward share `20.46%`, capture ratio `0.504`, Gini `0.300`, detection rate `39.15%`, false-positive rate `0.78%`, attack ROI `2.935x`. Across 20 seeds, attacker share averages `20.07%` with a cross-seed 95% range `[18.89%, 21.42%]`. It passes `permissive` and fails `balanced` and `strict` on 3 of 4 checks.
- `redteam sensitivity` shows registration cost turning ROI negative (`-0.606x` at `0.02` in the demo) and marks the colluding-validator axis inactive when the base config has no colluder miner.
- The HTML report includes a payout banner, gate verdict, a "what stands out" panel, a top leaking UID table, a policy table, and a method-and-limits section. It remains self-contained.
- GitHub Pages hosts the demo page and case studies. The existing 33-second demo and 2:30 pitch videos are v0.2-era recordings and are labelled as such; a v0.3.3 re-recording is pending.

---

## Market and go-to-market

Target users, in order of urgency:

1. **Subnet teams before launch.** They are still choosing scoring rules and cannot justify a testnet fleet for an economics experiment.
2. **Validators and auditors.** They need a standard attack suite and a reproducible report for design reviews.
3. **Accelerators and ecosystem programs.** They need one gate across a portfolio of teams.

The first motion is direct design partnerships: run a free audit for a handful of subnet teams, publish an anonymized benchmark, and let the report and CI integration spread through validator and builder communities. The CLI is the top of the funnel; the report is the shareable artifact.

No claim of existing customers or revenue is made. This is a hackathon prototype.

---

## Business model

Open-core:

- The CLI, simulator, and report format stay MIT-licensed.
- A planned paid team workspace adds hosted runs, policy packs, commit-to-commit comparison, SSO, and audit logs. Planned pricing is a per-subnet monthly seat, with a free tier for public subnets.
- One-off design audits and workshops cover the period before the hosted product exists.

Revenue does not depend on emissions. The customer is a team that already has an incentive design to defend.

---

## Roadmap

- **v0.2 — Calibrate and gate (landed).** Read-only metagraph export, snapshot
  normalization, config calibration, a real subnet 8 case study, policy presets,
  a combined-attack lab, and a CI action.
- **v0.3 — Correctness and external test (landed).** Live testnet bridge, root
  subnet fix, emission summaries, zero-stake calibration, and then v0.3.1:
  six model fixes from Issue #1, measured per-attack parameters, cross-seed
  uncertainty, sensitivity sweep, and regenerated evidence. v0.3.2 added the
  Issue #2 fixes (`consensus = "mean"`, zero-attacker gate skip, provenance,
  model-boundaries doc). v0.3.3 flips the default to stake-neutral
  `miner_stake_weight = 0.0` and adds the real Incentive CI JSON adapter.
- **v0.4 — Compare and audit (next).** Hosted run history, side-by-side design
  comparison, GitHub App check with the delta on every pull request, team
  permissions, signed audit exports, public benchmark index.

---

## Team

Solo builder. Responsible for the simulator, tests, CI, report renderer, demo video, and documentation. The project is new work created during the 2026 Bittensor Global Hackathon and does not reuse a previously awarded project.

---

## Links

- Repository: https://github.com/KOL2016/subnet-red-team-kit
- Releases: https://github.com/KOL2016/subnet-red-team-kit/releases
- Demo site: https://kol2016.github.io/subnet-red-team-kit/
- External trial (Issue #1): https://github.com/KOL2016/subnet-red-team-kit/issues/1
- Demo video (v0.2-era): https://kol2016.github.io/subnet-red-team-kit/demo.mp4
- 2:30 recording script:
  https://github.com/KOL2016/subnet-red-team-kit/blob/master/PITCH-2MIN.md
- 2:30 pitch video:
  https://kol2016.github.io/subnet-red-team-kit/pitch-2min.mp4
- Checkpoint #1 proposal: https://github.com/KOL2016/subnet-red-team-kit/blob/master/CHECKPOINT1_PROPOSAL.md

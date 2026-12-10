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
- **Zero-dependency core.** The simulator runs on a clean Python install, which matters for reviewers who do not want to set up a Bittensor environment. The optional exporter is the only component that imports the official SDK.

The model is a transparent approximation, not a bit-exact replica of mainnet consensus. The README and `docs/architecture.md` state exactly what is and is not modeled.

---

## Interoperability

- **Plain inputs and outputs.** Configs are TOML or JSON. Results are JSON. Reports are standalone HTML with no external assets. A team can inspect, diff, archive, or feed every artifact into another tool.
- **Read-only Bittensor bridge.** `scripts/export_metagraph.py` uses the official SDK to export a metagraph snapshot. `redteam snapshot` summarizes it. `redteam calibrate` turns it into a runnable config with the observed miner and validator stake vectors.
- **No lock-in.** The core never imports `bittensor`, never needs a wallet, and never writes to a chain. A judge can run the entire demo offline.
- **CI-native packaging.** The repo ships a composite GitHub Action (`action.yml`) so another project can run the simulation and enforce the gate in one step.
- **Extension points.** New attack roles, consensus rules, report panels, and gate presets are isolated modules, documented in `docs/architecture.md`.

---

## Evidence

- 39 unit and integration tests pass locally and in the Python 3.11/3.12 CI
  matrix (GitHub Actions run 48229052475).
- The composite GitHub Action is exercised in CI (`action-smoke`) against the
  demo config with `preset: permissive`; it reproduces the documented demo
  metrics and gate result.
- The gate has three presets (`permissive`, `balanced`, `strict`) in one module,
  so the CLI, action, and HTML report cannot drift. A machine-readable `--json`
  verdict and `--fail-on-gate` exit code are supported.
- The combined-attack lab holds the attacker budget at 12 UIDs. On the demo
  config, Sybil + colluder is super-additive by `+0.0314 pp` per attacker
  (weak), while plagiarist + spammer is additive by `-0.0103 pp` (weak).
- A real, read-only subnet 8 snapshot (Bittensor mainnet, block 9,678,454; 128 nonzero-stake miners, 16 validators) was calibrated and run for 200 rounds with 26 attacker miners. Attackers held 20.31% of miner UIDs and captured 8.67% of rewards (capture ratio 0.427), but attack ROI was 1.068 — still above break-even.
- A strict gate on that run passes the share and capture checks but fails detection (39.87% vs 60%) and ROI (1.068 vs 1.00). The mismatch is the product: a design can look robust on reward share and still pay attackers to show up.
- The demo config (seed 42, 200 rounds, 64 miners, 16 validators, 26 attackers) produces: attacker reward share 0.2046, capture ratio 0.5036, Gini 0.2997, detection rate 0.3915, false-positive rate 0.0078, attack ROI 3.3261.
- The CI gate passes the demo under a permissive policy and fails it under a strict policy, by design.
- The HTML report includes a gate verdict, a "what stands out" panel, a top
  leaking UID table, a policy table, and a method-and-limits section. It remains
  self-contained and renders in one column at 390 px.
- GitHub Pages hosts the demo page, the real subnet 8 case study, and a 33-second walkthrough video.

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
  a combined-attack lab, and a CI action. Next: policy packs for common subnet
  families and a documented mapping from metrics to design decisions.
- **v0.3 — Compare (next).** Hosted run history, side-by-side design comparison, GitHub App check with the delta on every pull request.
- **v0.4 — Audit.** Team permissions, signed audit exports, public benchmark index.

---

## Team

Solo builder. Responsible for the simulator, tests, CI, report renderer, demo video, and documentation. The project is new work created during the 2026 Bittensor Global Hackathon and does not reuse a previously awarded project.

---

## Links

- Repository: https://github.com/KOL2016/subnet-red-team-kit
- Release: https://github.com/KOL2016/subnet-red-team-kit/releases/tag/v0.2.0
- Demo site: https://kol2016.github.io/subnet-red-team-kit/
- Demo video: https://kol2016.github.io/subnet-red-team-kit/demo.mp4
- 2:30 recording script:
  https://github.com/KOL2016/subnet-red-team-kit/blob/master/PITCH-2MIN.md
- 2:30 pitch video:
  https://kol2016.github.io/subnet-red-team-kit/pitch-2min.mp4
- Checkpoint #1 proposal: https://github.com/KOL2016/subnet-red-team-kit/blob/master/CHECKPOINT1_PROPOSAL.md

# Checkpoint #1 Proposal — Subnet Red Team Kit

**Hackathon:** 2026 Bittensor Global Hackathon
**Track:** Track 2 — Developer Tools & Infrastructure
**Team:** 1 person
**Project name:** Subnet Red Team Kit
**Repository:** https://github.com/KOL2016/subnet-red-team-kit
**Demo site:** https://kol2016.github.io/subnet-red-team-kit/
**Demo video:** https://kol2016.github.io/subnet-red-team-kit/demo.mp4

---

## One-line pitch

A local, deterministic red-team simulator that tells a subnet team how much emission leaks to lazy miners, plagiarists, Sybils, colluders, spammers, and weight-copying validators — before they deploy.

---

## 1. Problem

Bittensor subnets are incentive systems, not just software. The emission curve, validator scoring, registration cost, immunity period, and stake distribution interact. A design can look reasonable in a spec and still pay the wrong behavior.

The common failure modes are known to subnet operators:

- A lazy miner earns because the scoring function rewards uptime or availability instead of quality.
- A plagiarist copies the best miner's output and scores nearly as high.
- A Sybil operator splits stake across many UIDs and captures per-UID emissions.
- A collusion ring of miners and validators boosts its own members.
- A spam miner floods the candidate pool and wins by volume.
- A validator copies another validator's weights instead of evaluating.

Today, testing these scenarios usually means deploying to testnet, registering UIDs, running miners and validators, and waiting. That is slow, expensive, and often unavailable to a small team. There is no lightweight tool that answers "what happens if 20% of my miners are Sybils?" in one command.

**Who has this problem:** subnet owners designing emissions, validator operators evaluating scoring rules, auditors reviewing incentive design, and hackathon judges comparing subnet ideas.

---

## 2. Solution

Subnet Red Team Kit takes a subnet description and a set of attacker archetypes, runs a deterministic local simulation, and produces:

- a console summary with 95% bootstrap confidence intervals;
- `result.json` with full round-by-round data;
- `report.html`, a self-contained report with inline CSS and SVG;
- a CI gate that fails when attacker share, capture ratio, detection rate, or attack ROI crosses a threshold.

The core workflow has **zero third-party runtime dependencies** and runs on Python 3.11+ on Windows, macOS, and Linux. It needs no wallet, no testnet TAO, no WSL2, and no live chain connection.

```bash
python3 -m redteam init --out examples/subnet_a.toml
python3 -m redteam run --config examples/subnet_a.toml --out reports/demo
```

The output is immediately readable by a non-specialist: attacker reward share, honest reward share, capture ratio, Gini, consensus deviation, detection rate, false-positive rate, and attack ROI.

---

## 3. What is new

Existing Bittensor tooling focuses on running nodes, creating subnets, and inspecting the chain. This project focuses on the **incentive design loop**:

1. **Attack archetypes as first-class config.** A subnet team can compose `lazy`, `plagiarist`, `sybil`, `colluder`, `spammer`, and `weight_copier` in one TOML file. No node setup.
2. **Economics, not just accuracy.** The report measures reward share, capture ratio, and attack ROI. A design can be accurate and still pay attackers.
3. **CI-native.** The gate turns an incentive regression into a failed pull request. That is a different workflow from a dashboard or a one-off notebook.
4. **Deterministic and auditable.** One seed, one config, byte-identical `result.json`. A judge or auditor can reproduce every number.
5. **Zero-dependency deployment.** The core runs on a clean Python install. That matters for a one-person team and for reviewers who do not want to set up a Bittensor environment.

The model is intentionally transparent, not a black box. The consensus step is a simplified Yuma-style stake-weighted median with excess-weight clipping. The README and `docs/architecture.md` state exactly what is and is not modeled.

---

## 4. How it works

```text
TOML/JSON config
      |
      v
validate population + attack specs
      |
      v
build miners (honest + attackers) and validators (honest + colluders + copiers)
      |
      v
for each round:
  detection update
  validator score matrix
  stake-weighted median + clipping
  normalized miner weights
  reward accounting + attack ROI
      |
      v
bootstrap summary + JSON + self-contained HTML
```

Key design choices:

- **Stake-weighted median.** A small validator group cannot push a miner above the median; excess score is clipped. This is the Yuma intuition without claiming bit-exactness.
- **Power-law stake.** `stake_alpha` controls concentration, so consensus tests do not assume equal stake.
- **Probabilistic detection.** `detector_sensitivity` and per-attack detectability produce detection and false-positive rates.
- **Registration cost.** A per-UID hurdle makes Sybil economics explicit. `attack_roi` is net attacker reward over total registration cost.
- **Read-only snapshot path.** `redteam snapshot` summarizes a metagraph export (UID, stake, incentive) so a team can calibrate a run against real data without touching a chain.

---

## 5. What exists at Checkpoint #1

The repository is not a mockup. At Checkpoint #1 it contains:

- `redteam/config.py` — TOML/JSON parsing, field validation, defaults.
- `redteam/models.py` — miners, validators, round metrics, simulation result.
- `redteam/attacks.py` — population builders and six attack roles.
- `redteam/consensus.py` — weighted median, Yuma-style aggregation, Gini.
- `redteam/scoring.py` — detection, validator score matrix, reward accounting.
- `redteam/simulator.py` — end-to-end loop.
- `redteam/metrics.py` — bootstrap confidence intervals.
- `redteam/report.py` — JSON and self-contained HTML report.
- `redteam/snapshot.py` — read-only snapshot normalization, summary, and config calibration.
- `redteam/cli.py` and `redteam/__main__.py` — CLI.
- `examples/subnet_a.toml`, `examples/subnet_b.toml`, `examples/snapshot_sample.json`, and a real subnet 8 snapshot plus calibrated configs.
- `tests/` — 25 unit and integration tests covering config, consensus, determinism, bounded metrics, report self-containment, CLI output, snapshot parsing, calibration, gate exit codes, and real stake-vector handling.
- `scripts/check_gate.py` — CI threshold gate.
- `scripts/export_metagraph.py` — optional, read-only Bittensor SDK exporter.
- `action.yml` — composite GitHub Action for one-step adoption.
- `.github/workflows/ci.yml` — Python 3.11/3.12 test matrix and CLI smoke run.
- `docs/architecture.md`, `docs/threat-model.md`, `README.md`, `LICENSE`, `pyproject.toml`.

Verified locally:

```text
Ran 25 tests
OK
```

The demo config produces a complete JSON and HTML report. The console summary includes confidence intervals and a per-attack breakdown.

---

## 6. Checkpoint #2 plan, updated after early delivery

Checkpoint #2 is a working prototype window (2026-12-14 to 2026-12-22). Real
snapshot calibration shipped early, so the remaining plan is:

1. **Attack interaction tests.** Sybil + collusion combined; plagiarist + spammer combined. Assert that combined attacks are not just additive.
2. **CI gate presets.** Ship three threshold presets: `permissive`, `balanced`, `strict`, with a short rationale for each.
3. **Report polish.** Add a "top leaking UIDs" table and a sensitivity panel showing attacker share vs. registration cost.
4. **Demo script.** A five-minute walkthrough: change one parameter, rerun, show the report change.
5. **Real snapshot refresh.** Re-export subnet 8 near the checkpoint date and document what changed.

Already landed since Checkpoint #1:

- Read-only `scripts/export_metagraph.py` using the official Bittensor SDK.
- Snapshot normalization, summary, and `redteam calibrate`.
- A real subnet 8 case study at block 9,678,454, plus a synthetic control and two stress tests.
- 25 tests, including calibration and real stake-vector handling.

A 33-second walkthrough video is already live. A longer 2–3 minute recording can be added if time permits. The short pitch and GTM note are in `PITCH.md`.

---

## 7. Bittensor fit and interoperability

- **Track 2, not Track 1.** The project does not need its own subnet, wallet, testnet TAO, or Linux node. That matches the team's actual constraints and keeps the demo reliable.
- **Bittensor concepts.** UID limits (256), validator stake, tempo-like rounds, immunity period, registration cost, alpha emissions as reward shares, and stake-weighted consensus.
- **Interoperability.** Configs are plain TOML/JSON. Results are plain JSON. The report is standalone HTML. A read-only exporter bridges the official Bittensor SDK into the same schema, and a composite GitHub Action wraps the run and gate. Any subnet team can adopt it without changing its stack.
- **Real-data proof.** A read-only subnet 8 snapshot at block 9,678,454 (128 nonzero-stake miners, 16 validators) is included with a 200-round calibrated run, a synthetic control, and two stress tests. The strict gate exposes a design that looks robust on reward share but still pays attackers to show up.
- **Extensibility.** Adding an attack type requires a role, a quality multiplier, a detectability value, and optional scoring behavior. Adding a consensus rule is one branch. `docs/architecture.md` lists the extension points.
- **Honest boundary.** The tool does not claim chain-exact behavior. It is a pre-flight design check that sits before testnet deployment.

---

## 8. Evaluation against the Track 2 rubric

| Criterion | Weight | How this project addresses it |
|---|---|---|
| Problem relevance | 10% | Directly targets emission leakage and incentive gaming in subnets; names six concrete failure modes. |
| Practical utility | 25% | One command, no dependencies, no wallet; produces a report and a CI gate a team can use immediately. |
| Technical execution and reliability | 25% | Deterministic simulation, validated configs, 25 tests, CI matrix, self-contained report, real-data calibration, explicit limitations. |
| Originality | 10% | Shifts Bittensor tooling from "run a node" to "test the incentive design"; economics-first metrics and CI-native gate. |
| Developer experience | 15% | `python3 -m redteam` works on a clean install; clear errors; example configs; README with quickstart and metric definitions. |
| Interoperability and extensibility | 15% | TOML/JSON in, JSON/HTML out; documented extension points; snapshot import path; no lock-in. |

---

## 9. Demo plan

A five-minute demo:

1. Show the empty repository and the one-command quickstart.
2. Run `examples/subnet_a.toml` and open `report.html`.
3. Point to attacker reward share, capture ratio, and attack ROI.
4. Change `registration_cost` or `detector_sensitivity`, rerun, show the delta.
5. Run the CI gate and show a pass/fail exit code.
6. Close with the boundary: this is a pre-flight model, not a chain simulator.

No wallet, no testnet, no live node. The demo is reproducible on a judge's laptop.

---

## 10. Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Model is seen as too simplified | Judges discount the results | Document assumptions in README and architecture; show sensitivity; never claim chain-exactness |
| Default parameters look arbitrary | Weakens credibility | Label them illustrative; ship a real subnet 8 calibration, a synthetic control, and documented sensitivity checks |
| Single-person team | Limited scope | Narrow MVP; zero dependencies; tests and CI; focus on one workflow done well |
| Hackathon time window | Checkpoint #2 slips | Core simulator and real-data calibration already run; remaining work is interaction tests and report polish |
| Security misuse | Tool used to plan attacks | Defensive framing, no network/key/transaction code, explicit authorized-use section |

---

## 11. Disclosure

This is new work created during the 2026 Bittensor Global Hackathon. It does not reuse a previously awarded project. If that changes, this proposal and the submission form will be updated before the final deadline.

---

## 12. Links

- Repository: https://github.com/KOL2016/subnet-red-team-kit
- Demo video: https://kol2016.github.io/subnet-red-team-kit/demo.mp4
- Short pitch: https://github.com/KOL2016/subnet-red-team-kit/blob/master/PITCH.md
- Report preview: `docs/demo-report.png`
- Architecture: `docs/architecture.md`
- Threat model: `docs/threat-model.md`
- Quickstart: `README.md`

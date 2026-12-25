# Subnet Red Team Kit — 2:30 Pitch Script

Target length: **2:25–2:35** at a normal speaking pace.  
Format: **1920×1080, 16:9, 30 fps**. Record the screen at 1080p and your voice on a separate track if possible.

Read only the **SAY** lines. The **SCREEN** lines are shot directions, not narration.

---

## 0:00–0:10 — Hook

**SCREEN:** Talking head, or a title card with the project name and “Track 2 — Developer Tools”.

**SAY:**
Every subnet pays for behavior. The only question is whether it pays for the behavior it wants. This tool answers that before you deploy.

---

## 0:10–0:40 — The problem

**SCREEN:** A simple loop diagram: miners submit → validators score → emissions paid. Highlight “plagiarist”, “Sybil”, “colluder”, “weight copier” as red nodes.

**SAY:**
A subnet is an incentive system, not just software. Emissions, validator scoring, registration cost, immunity, and stake all interact. A design can pass code review and still reward plagiarists, Sybils, colluders, or validators that copy weights.

Today, teams usually find out on testnet. Register UIDs, run miners and validators, wait. That is slow and expensive for a small team. There is no lightweight offline way to ask: what happens if twenty percent of my miners are Sybils?

---

## 0:40–1:15 — The product and demo

**SCREEN:** Terminal. Run the demo command. Cut to the report top: gate banner, metric cards. Scroll once to “Top leaking UIDs”.

**SAY:**
Subnet Red Team Kit is a local, deterministic simulator. You describe the subnet in TOML, choose attacker archetypes, and run one command. You get a console summary, a round-by-round JSON file, and one self-contained HTML report.

No wallet. No testnet TAO. No WSL. No chain connection. The core is zero-dependency Python, so a judge can run it on a clean machine.

This is the demo run. The report shows attacker reward share, capture ratio, detection rate, false positives, Gini, and attack ROI.

---

## 1:15–1:50 — Why it is credible

**SCREEN:** Show the gate verdicts for the demo: `permissive` PASS (4/4), `balanced` FAIL (3/4) and `strict` FAIL (3/4). Cut to `docs/interactions.md` and the CI run page.

**SAY:**
The same result feeds a CI gate. Three presets: permissive, balanced, strict. On the corrected stake-neutral default the demo passes permissive and fails balanced and strict on three of four checks: attacker share, detection, and ROI. The point is a repeatable verdict, not a green badge. The gate is one module shared by the CLI, the GitHub Action, and the report, so the policy cannot drift.

A combined-attack lab tests whether roles reinforce each other. On the corrected demo, Sybil plus colluder is super-additive by 0.03 percentage points per attacker, and plagiarist plus spammer is additive at minus 0.01 points; both are weak effects. The repo has 86 tests, all offline, after fixing external-trial defects, and it includes a real Incentive CI JSON adapter.

---

## 1:50–2:15 — Users and roadmap

**SCREEN:** Three-column slide: “Subnet teams”, “Validators and auditors”, “Accelerators”. Then a simple v0.2 → v0.3 → v0.4 timeline.

**SAY:**
The first users are subnet teams before launch. Then validators and auditors who need a reproducible attack suite. Then accelerators comparing teams.

The CLI and report stay MIT-licensed. A planned team workspace adds hosted runs, policy packs, and commit-to-commit comparison. v0.3.3 is live now; it makes miner stake neutral by default, adds a real Incentive CI data adapter, cross-seed ranges, and a sensitivity sweep. v0.4 adds run history and side-by-side comparison.

---

## 2:15–2:35 — Close

**SCREEN:** End card with the repo URL, the releases link (v0.3.3), and the demo site. Hold for five seconds.

**SAY:**
The model is an approximation, not a chain replica. Every limit is documented. But it makes one thing cheap: testing whether your incentive design pays the people you want, before you pay for testnet.

Subnet Red Team Kit. The link is below.

---

## One-take read

Every subnet pays for behavior. The only question is whether it pays for the behavior it wants. This tool answers that before you deploy.

A subnet is an incentive system, not just software. Emissions, validator scoring, registration cost, immunity, and stake all interact. A design can pass code review and still reward plagiarists, Sybils, colluders, or validators that copy weights.

Today, teams usually find out on testnet. Register UIDs, run miners and validators, wait. That is slow and expensive for a small team. There is no lightweight offline way to ask: what happens if twenty percent of my miners are Sybils?

Subnet Red Team Kit is a local, deterministic simulator. You describe the subnet in TOML, choose attacker archetypes, and run one command. You get a console summary, a round-by-round JSON file, and one self-contained HTML report.

No wallet. No testnet TAO. No WSL. No chain connection. The core is zero-dependency Python, so a judge can run it on a clean machine.

This is the demo run. The report shows attacker reward share, capture ratio, detection rate, false positives, Gini, and attack ROI.

The same result feeds a CI gate. Three presets: permissive, balanced, strict. On the corrected stake-neutral default the demo passes permissive and fails balanced and strict on three of four checks: attacker share, detection, and ROI. The point is a repeatable verdict, not a green badge. The gate is one module shared by the CLI, the GitHub Action, and the report, so the policy cannot drift.

A combined-attack lab tests whether roles reinforce each other. On the corrected demo, Sybil plus colluder is super-additive by 0.03 percentage points per attacker, and plagiarist plus spammer is additive at minus 0.01 points; both are weak effects. The repo has 86 tests, all offline, after fixing external-trial defects, and it includes a real Incentive CI JSON adapter.

The first users are subnet teams before launch. Then validators and auditors who need a reproducible attack suite. Then accelerators comparing teams.

The CLI and report stay MIT-licensed. A planned team workspace adds hosted runs, policy packs, and commit-to-commit comparison. v0.3.3 is live now; it makes miner stake neutral by default, adds a real Incentive CI data adapter, cross-seed ranges, and a sensitivity sweep. v0.4 adds run history and side-by-side comparison.

The model is an approximation, not a chain replica. Every limit is documented. But it makes one thing cheap: testing whether your incentive design pays the people you want, before you pay for testnet.

Subnet Red Team Kit. The link is below.

---

## Recording notes

1. Record the terminal and report first, then the talking-head intro and close. It is easier to keep the voice consistent.
2. Use a hard cut between sections. Do not add transitions longer than 0.3 seconds.
3. Keep the mouse still while speaking. Scroll once, then stop.
4. Put the mic 15–20 cm from your mouth, slightly off-axis. Record a 10-second room tone and use it to remove background noise.
5. Export H.264 MP4, 1080p, 8–12 Mbps. Upload to YouTube as “Unlisted” or to Loom, then paste the link into the HackQuest pitch field.
6. Watch the cut once with sound off. If the viewer cannot tell what is being shown without the narration, add a two-word caption, not another sentence.

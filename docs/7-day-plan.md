# 7-Day Plan — 2026-12-08 to 2026-12-14

**Project:** Subnet Red Team Kit
**Track:** Track 2 — Developer Tools & Infrastructure
**Hard deadline:** Checkpoint #1 proposal due 2026-12-09 23:59 UTC+8.

The core MVP is already running. The plan below is therefore about submission, hardening, and the Checkpoint #2 prototype — not about starting from zero.

---

## Day 1 — 2026-12-08 (today): freeze the MVP

Status: **done in the workspace**.

- [x] Config loader and validation.
- [x] Population builder with six attack roles.
- [x] Stake-weighted median consensus and Gini.
- [x] Reward accounting and attack ROI.
- [x] JSON + self-contained HTML report.
- [x] CLI: `init`, `run`, `report`, `list-attacks`, `snapshot`, `calibrate`.
- [x] 25 unit and integration tests, including calibration. (The suite grew to 39 by Day 5.)
- [x] CI workflow for Python 3.11/3.12.
- [x] README, architecture, threat model.
- [x] `CHECKPOINT1_PROPOSAL.md` draft.

Exit criterion: `python3 -m unittest discover -s tests -v` passes, and `reports/demo/report.html` opens offline.

---

## Day 2 — 2026-12-09: submit Checkpoint #1

- [x] Put the project in the empty GitHub repository and confirm the URL is public or judge-accessible.
- [x] Replace the repository placeholder in `CHECKPOINT1_PROPOSAL.md`.
- [x] Run the quickstart from a clean copy of the repo (simulate a judge).
- [x] Record a 33-second screen capture: CLI run → metrics → report → attack library.
- [x] Submit the proposal on HackQuest before 23:59 UTC+8.
- [x] Save the submission confirmation.

Exit criterion: HackQuest shows a submitted Checkpoint #1, and the repository URL resolves.

---

## Day 3 — 2026-12-10: real snapshot calibration

- [x] Define a small, documented snapshot schema (already in `snapshot.py`).
- [x] Produce one real read-only metagraph export at subnet 8, block 9,678,454.
- [x] Add `redteam calibrate` and `scripts/export_metagraph.py`.
- [x] Add an integration test that a snapshot-derived config validates.

Exit criterion: a config can be generated from a snapshot without hand-editing every field. **Done.**

---

## Day 4 — 2026-12-11: attack interactions and sensitivity

Status: **interactions shipped; sensitivity deferred** (first item in the risk
buffer, cut to protect the prototype).

- [x] Add combined-attack tests: Sybil + collusion, plagiarist + spammer.
- [ ] Add a sensitivity panel: attacker share vs. registration cost, attacker share vs. detector sensitivity.
- [x] Add a "top leaking UIDs" table to the HTML report.
- [x] Document which interactions are additive and which are super-additive.

Exit criterion was a sensitivity curve plus a combined-attack result. The
combined result and the documentation are in place; the sensitivity curve is
deferred to v0.3 and is not claimed in the submission.

---

## Day 5 — 2026-12-12: CI gate hardening

Status: **done in the workspace**.

- [x] Add `--preset permissive|balanced|strict` to `scripts/check_gate.py` or ship preset TOML files.
- [x] Add tests for each preset boundary.
- [x] Add a GitHub Actions job that runs the gate on a fixture result.
- [x] Document how a subnet team would adopt the gate in its own repo.

Exit criterion: a pull request that worsens the metrics fails CI with a readable message. **Passed on GitHub Actions (run 48228921740), including the action-smoke job.**

---

## Day 6 — 2026-12-13: demo and docs

Status: **layout checks done; demo script and video still open.**

- [ ] Write a 3-minute demo script: problem → one command → report → parameter change → gate.
- [ ] Record the demo video.
- [ ] Add a `docs/demo.md` with the exact commands and expected output.
- [ ] Proofread README and proposal for claims that are not supported by the code.
- [x] Check the report on a narrow screen (mobile width) and a wide screen.

Exit criterion: a reviewer can reproduce the demo without asking a question.

---

## Day 7 — 2026-12-14: freeze and submit Checkpoint #2

- [ ] Tag `v0.2.0`.
- [ ] Run the full test suite and the CI smoke run one last time.
- [ ] Freeze the repository (no feature commits after this point without a note).
- [ ] Submit the Checkpoint #2 working prototype on HackQuest.
- [ ] Record what changed since Checkpoint #1.

Exit criterion: Checkpoint #2 submitted with a working prototype, a repo link, and a demo link.

---

## Risk buffer

If a day slips, cut in this order:

1. Sensitivity panel (nice-to-have).
2. Top leaking UIDs table.
3. Snapshot calibration command (keep the schema and sample).
4. Extra report polish.

Do **not** cut: tests, the deterministic run, the self-contained report, the proposal, or the submission itself.

---

## What not to do

- Do not add a wallet, testnet TAO, or node operation. They are not needed for Track 2 and would add failure modes.
- Do not claim chain-exact results. The model is a pre-flight approximation.
- Do not submit a repository with a placeholder URL.
- Do not leave the demo video to the last hour.

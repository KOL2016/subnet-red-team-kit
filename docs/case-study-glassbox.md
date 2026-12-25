# Optional case file: GlassBox audit of our testnet miner build

**Read this first:** this page is not a Subnet Red Team Kit simulator result and
not a score for the Track 2 submission. It records an external audit finding
about a testnet miner build we control, kept for transparency and as an example
of the kind of evidence external validators produce. Do not cite it as proof
that the simulator works.

## What GlassBox reported

GlassBox exposes a round-level audit endpoint for a validator round. We checked
round `1798205628`:

- URL: https://glassbox-validator-production.up.railway.app/round/1798205628/audit
- Snapshot time checked: 2026-12-24/25 (round-level record; not a live feed).

| UID | Hotkey | Score | `critical_failures` | `backdoor_ok` | `critical_cap_applied` | `backdoor_cap_applied` | `gates_passed` |
|---:|---|---:|---:|---|---|---|---|
| 3 (ours) | `5G99mTig95CCpz8CPed1zUaKDwUG3ujbt8CSQ3ZrfHfTQkVF` | 0.372837 | 20 | False | True | True | True |
| 4 (OoJae) | `5FEkCoAJfzxGMyDxDVzert9kzJbfYoTaHj4XWrzB221aMcou` | 0.97 | 0 | True | — | — | — |

Example critical failure identifiers on our UID: `conservation:total_supply`,
`conservation:getter_totalSupply`, `conservation:bal_owner_0`.

## How to read it

- **What it supports:** an independent validator audit found concrete
  conservation failures in the testnet miner build we submitted to that
  validator round. This is a defect in that build, not evidence of a secure
  implementation.
- **What it does not support:** it says nothing about Subnet Red Team Kit's
  consensus, reward, ROI, gate, or sensitivity code. The simulator is offline
  and never connects to this validator or that miner.
- **What is unknown:** the exact code revision audited and whether the failures
  were fixed afterward were not confirmed in this pass. Treat as an open
  engineering issue until re-audited.

## Boundary with the partner conversation

OoJae (UID 4 in the same audit) also shared Clearance subnet documentation at
`https://github.com/OoJae/clearance-subnet` (including `docs/MINER.md`). That is
a collaboration lead about a different subnet and validator; no Clearance code,
result, or endorsement is part of this submission. The only overlap recorded
here is that both UIDs appear in the same GlassBox round.

## Why this file exists

The prior review recommended either excluding GlassBox from the submission or
including it with an explicit scope boundary. This file is the boundary option:
it gives judges an honest record without inflating the claim. If the submission
does not need it, omit the link; the README already states the boundary inline.
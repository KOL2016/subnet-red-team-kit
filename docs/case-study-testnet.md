# Live testnet and root-subnet findings (Bittensor SDK 11.3.17)

Measured on 2026-12-24 against public Bittensor `test` and `finney` endpoints with
`bittensor 11.3.17` (the latest PyPI release at the time, published 2026-12-22).
All exports are read-only. SRTK never signs a transaction, holds a wallet, or
registers neurons on chain.

This case study complements [`case-study-subnet8.md`](case-study-subnet8.md)
(recorded 2026-12-08, SDK 11.3.8). It documents:

1. a reproducible crash on root subnet `netuid = 0` and its fix;
2. why `incentive_gini` alone can read `0.0` on live testnet while emissions are
   flowing only to validators, and the new `emission` / `emission_gini` fields;
3. real testnet population shapes (many subnets have zero staked non-permit UIDs)
   and the opt-in `--include-zero-stake-miners` calibration mode;
4. fresh 200-round calibrated runs and CI gate verdicts on `test` netuid 1, 4, 6,
   plus cross-seed ranges for `test` 1 and 6.

> **v0.3.3 note (2026-12-26).** Sections 4–5 were regenerated on v0.3.3, which
> keeps the v0.3.1 consensus and cost fixes and changes the default
> `miner_stake_weight` to `0.0` (stake-neutral), following the post-trial
> correction in Issue #1. The v0.3.1 numbers in earlier reports used an explicit
> `miner_stake_weight = 1.0` stake overlay and are retained only as an ablation
> archive; they are **not** comparable to the primary numbers below.

Generated reports from the v0.3.3 run (self-contained, committed in
`docs/reports/`):

- [v0.3.3 demo report](https://kol2016.github.io/subnet-red-team-kit/reports/v033-demo-report.html)
- [v0.3.3 subnet 8 seed-42 report](https://kol2016.github.io/subnet-red-team-kit/reports/v033-subnet8-report.html)
- [v0.3.3 subnet 8 20-seed report](https://kol2016.github.io/subnet-red-team-kit/reports/v033-subnet8-20seeds-report.html)
- [v0.3.3 testnet 1 report](https://kol2016.github.io/subnet-red-team-kit/reports/v033-testnet1-report.html)
- [v0.3.3 testnet 1 20-seed report](https://kol2016.github.io/subnet-red-team-kit/reports/v033-testnet1-20seeds-report.html)
- [v0.3.3 testnet 4 report](https://kol2016.github.io/subnet-red-team-kit/reports/v033-testnet4-report.html)
- [v0.3.3 testnet 6 zero-stake report](https://kol2016.github.io/subnet-red-team-kit/reports/v033-testnet6-zero-stake-report.html)
- [v0.3.3 testnet 6 20-seed report](https://kol2016.github.io/subnet-red-team-kit/reports/v033-testnet6-20seeds-report.html)

Archived v0.3.1 reports (`miner_stake_weight = 1.0` ablation; do not mix with the primary numbers):

- [v0.3.1 demo report](https://kol2016.github.io/subnet-red-team-kit/reports/v031-demo-report.html)
- [v0.3.1 subnet 8 seed-42 report](https://kol2016.github.io/subnet-red-team-kit/reports/v031-subnet8-report.html)
- [v0.3.1 subnet 8 20-seed report](https://kol2016.github.io/subnet-red-team-kit/reports/v031-subnet8-20seeds-report.html)
- [v0.3.1 testnet 1 report](https://kol2016.github.io/subnet-red-team-kit/reports/v031-testnet1-report.html)
- [v0.3.1 testnet 1 20-seed report](https://kol2016.github.io/subnet-red-team-kit/reports/v031-testnet1-20seeds-report.html)
- [v0.3.1 testnet 4 report](https://kol2016.github.io/subnet-red-team-kit/reports/v031-testnet4-report.html)
- [v0.3.1 testnet 6 zero-stake report](https://kol2016.github.io/subnet-red-team-kit/reports/v031-testnet6-zero-stake-report.html)
- [v0.3.1 testnet 6 20-seed report](https://kol2016.github.io/subnet-red-team-kit/reports/v031-testnet6-20seeds-report.html)

Archived v0.3.0 reports (old model; do not compare):

- [testnet 1 report (v0.3.0)](https://kol2016.github.io/subnet-red-team-kit/reports/testnet1-balanced-report.html)
- [testnet 4 report (v0.3.0)](https://kol2016.github.io/subnet-red-team-kit/reports/testnet4-balanced-report.html)
- [testnet 6 zero-stake report (v0.3.0)](https://kol2016.github.io/subnet-red-team-kit/reports/testnet6-zero-stake-report.html)
- [finney 8 (2026-12-24) report (v0.3.0)](https://kol2016.github.io/subnet-red-team-kit/reports/finney8-dec24-report.html)

---

## 0. Setup (reproducible in one minute)

The core simulator and test suite need **no third-party packages**. Only the live
exporter needs the Bittensor SDK:

```bash
python3 -m pip install -e ".[snapshot]"   # installs bittensor>=11.0; verified on 11.3.17
python3 -m unittest discover -s tests     # 86 tests, all offline, no chain needed
```

Every number below was produced by running the unmodified CLI commands shown in
each section at the stated block. Nothing is hand-edited into `result.json`.

---

## 1. Fixed defect: root subnet `netuid = 0` crashed the exporter

### Symptom (before the fix, SDK 11.3.17, both `test` and `finney`)

```text
python3 scripts/export_metagraph.py --netuid 0 --network test --out root.json
...
bittensor.balance.UnitMismatchError: This balance is TAO (netuid 0), not alpha. Use .tao.
```

The process exited with code `1` and an uncaught traceback. On SDK 11.3.17,
`neuron.total_stake` is a `Balance` object. The old `as_float` helper called
`getattr(value, "alpha", value)` unconditionally; on root subnet `netuid = 0`
stakes are denominated in **TAO**, so accessing the `.alpha` property raises
`UnitMismatchError`. Calling `float(balance)` directly also raises `TypeError`.

### Fix

`scripts/export_metagraph.py` now converts balances through `balance_to_float`:

- reads `Balance.amount` first (the numeric value in the balance's native unit:
  alpha for subnet netuids, TAO for root `netuid = 0`);
- for older Balance-like objects without `.amount`, tries `.alpha` and `.tao`
  inside `try/except` so `UnitMismatchError` on the wrong unit is skipped;
- falls back to `.rao / 1e9` or a cleaned numeric string;
- labels each snapshot with top-level `stake_unit` (`"tao"` on `netuid = 0`,
  `"alpha"` otherwise), which `summarize_snapshot` now echoes;
- wraps chain queries and serialization in a clean CLI error boundary (exit code
  `1` with a one-line `error: ...` message instead of a raw traceback; exit code
  `2` is kept for a missing `bittensor` install or bad CLI arguments).

### Live verification after the fix

| Snapshot | Chain / netuid | Block | Neurons | Nonzero-stake miners / validators | Total stake | Stake unit | Stake Gini | Top-1 stake share |
|---|---|---:|---:|---:|---:|---|---:|---:|
| `examples/snapshot_testnet_root0.json` | `test` / `0` | 8,729,567 | 128 | 11 / 117 | 1,480,525.41 | `tao` | 0.9691 | 67.37% |
| (live export check, not committed) | `finney` / `0` | 9,791,215 | 64 | 16 / 48 | 6,793,919.16 | `tao` | 0.7992 | 18.02% |

Note that root subnet roles differ from ordinary subnets: on `test` netuid 0 at
block 8,729,567, **11** non-permit UIDs carry nonzero TAO stake (vs 117 permit
validators) and validators hold **97.98%** of total root stake. Root TAO stake is
now exported cleanly with its unit explicitly marked.

---

## 2. `incentive` vs `emission`: why `incentive_gini` read 0.0 on testnet

On SDK 11.3.17, `neuron.incentive` is a plain float while `neuron.emission` is a
`Balance`. In our live exports at blocks 8,729,567–8,729,569:

| Snapshot | Block | `incentive_gini` | `emission_gini` (new) | `emission_nonzero_count` (new) | Neurons with nonzero emission |
|---|---:|---:|---:|---:|---|
| `test` netuid 0 (root) | 8,729,567 | 0.0 | 0.0 | 0 | none in metagraph snapshot |
| `test` netuid 1 | 8,729,568 | 0.0 | 0.0 | 0 | none at this block |
| `test` netuid 4 | 8,729,569 | **0.0** | **0.934175** | **16** | exactly the **16 validators**, 0 miners |
| `test` netuid 6 | 8,729,569 | **0.0** | **0.965557** | **14** | exactly the **14 validators**, 0 miners |
| `finney` netuid 0 (root) | 9,791,215 | 0.817635 | 0.835760 | 27 | 27 of 64 root neurons |
| `finney` netuid 8 | 9,791,216 | 0.995707 | 0.986769 | 108 | 108 of 256 neurons |

On `test` netuid 4 and netuid 6, a reader looking only at `incentive_gini = 0.0`
would conclude reward distribution is perfectly equal. In fact, per-block
`emission` is concentrated entirely on the validator set at those blocks (Gini
0.934 and 0.966 — nearly identical to stake Gini). `incentive` on Bittensor is
epoch-settled incentive and can be zero at arbitrary inter-epoch blocks on
testnet, while `emission` reports per-block emission rate.

The exporter now writes `emission` per neuron alongside the unchanged `incentive`
field, and `summarize_snapshot` adds `emission_gini` and `emission_nonzero_count`.
`incentive` and `incentive_gini` are unchanged and never replaced silently; both
metrics are shown side by side so the epoch-timing caveat is visible. As `test`
netuid 1 shows, some testnet subnets also have zero `emission` at a given block —
the field reports what the chain returns and does not invent rewards.

---

## 3. Real testnet populations and zero-stake miner calibration

### 3.1 What `test` actually looks like right now

`s.subnets.all()` returned **771** subnets on `test` at probe time. Sampling
subnets across size and lifecycle states (probe blocks 8,729,522–8,729,525 plus
curated snapshots at 8,729,568–8,729,569):

| `test` netuid | Neurons | Permit holders | Non-permit UIDs | Nonzero-stake non-permit (`miner_count`) | Default `calibrate` outcome |
|---|---:|---:|---:|---:|---|
| 219 | 2 | 2 | 0 | 0 | exit 2 (too few miners) |
| 273 | 2 | 2 | 0 | 0 | exit 2 (too few miners) |
| 308 | 2 | 1 | 1 | 0 | exit 2 (too few miners) |
| 5 | 53 | 13 | 40 | **0** (all 40 non-permit have `stake = 0`) | exit 2 (too few miners) |
| 6 | 41 | 14 | 27 | **0** (all 27 non-permit have `stake = 0`) | exit 2 (too few miners) |
| 4 | 62 | 16 | 46 | **3** (43 other non-permit have `stake = 0`) | ok (3 miners, 16 validators) |
| 1 | 256 | 129 | 127 | **125** | ok (125 miners, 129 validators) |

Two distinct patterns appear on real testnet:

1. **Tiny or idle subnets** (2–3 UIDs, often only validator permits). During the
   hackathon, teams frequently run small role-hotkey setups on testnet rather than
   64-UID production layouts.
2. **Subnets with registered non-permit UIDs whose neuron `stake` is 0.** Miners
   on Bittensor are not required to stake alpha on their own hotkey (registration
   pays a burn/recycle cost). In our read-only samples at those blocks, the
   zero-stake non-permit UIDs also showed `incentive = 0` and `active = False` at
   the snapshot instant. We therefore **do not claim** these UIDs are live,
   producing miners; we state only what is observable on chain: they are
   registered non-permit UIDs with `stake = 0`.

### 3.2 Improved diagnostics and opt-in zero-stake inclusion

Default behavior is **unchanged**: only `validator_permit == False` and
`stake > 0` neurons count as miners. When a snapshot has fewer than 2 such miners,
the error now reports the actual counts and points to the opt-in flag. Real output
on `test` netuid 6 (block 8,729,569):

```text
$ python3 -m redteam calibrate --snapshot examples/snapshot_testnet_6.json --out cfg.json
calibration error: snapshot needs at least two nonzero-stake miners (got nonzero_stake_miners=0, registered_non_permit=27, zero_stake_non_permit=27; pass --include-zero-stake-miners to include registered non-permit neurons with zero observed stake)
```

With `--include-zero-stake-miners` (and optional `--zero-stake-floor`, default `1.0`),
registered non-permit neurons with `stake = 0` are included in `num_miners` and
receive `zero_stake_floor` in the `miner_stakes` metadata vector. Honesty
safeguards built into the code:

- **Exported on-chain values are never modified**: `stake` in the snapshot JSON
  stays `0.0`.
- **The generated config and HTML report declare it in `stake_source`**, e.g.
  `... include_zero_stake_miners=True (zero_stake_miners=27, zero_stake_floor=1, calibration-weight floor only; on-chain stakes unchanged)`.
- **No synthetic consensus power is created by the floor**: in the simulator,
  miner_stake is normalized within the miner group. Since v0.3.3 it enters
  reward accounting only when `miner_stake_weight > 0`; the default `0.0` is
  stake-neutral. Therefore, in a zero-stake-included run the 27 included testnet 6
  miners receive the equal floor stake `1.0`, and because all miners then carry
  equal stake the default `w = 0.0` run and the explicit `w = 1.0` ablation give
  the same result on this scenario. Consensus voting weight always uses
  `validator_stakes` only. Including zero-stake neurons changes the miner
  population, the attack-count allocation, role shuffle, and the stake vector
  used only if a nonzero overlay is enabled; this is an explicit modeling choice
  labeled in `stake_source`.

### 3.3 Why we deliberately keep the `>= 3` validator floor

SRTK still refuses to calibrate with fewer than 3 nonzero-stake permit validators
(`num_validators must be >= 3`). Weighted-median consensus requires at least three
validators to tolerate even one outlier without the median falling on an
adversary. Hackathon teams spinning up a **2-validator testnet subnet** (a setup
discussed in the official hackathon Telegram on 2026-12-24) must add a third
staked validator permit before running SRTK calibration. SRTK will never relax
this safety floor silently or via flags.

---

## 4. Calibrated 200-round runs and gate verdicts

Protocol identical to the subnet 8 case study: `--rounds 200 --seed 42`,
`stake_assignment = shuffle`, `consensus = weighted_median`,
`miner_stake_weight = 0.0` (default), default parameters
(`colluder_validator_fraction = 0.15`, `weight_copier_fraction = 0.15`,
`registration_cost = 0.002`), and CI gate preset `balanced`
(`max_attacker_share = 0.18`, `max_capture_ratio = 1.0`,
`min_detection_rate = 0.45`, `max_attack_roi = 2.0`).

### Population and snapshot summary

| Run | Snapshot (committed) | Block | Miners (attackers / honest) | Validators | Attack mix | Stake Gini | Top-1 stake share |
|---|---|---:|---:|---:|---|---:|---:|
| `test` 1 default | `snapshot_testnet_1.json` | 8,729,568 | 125 (26 / 99) | 129 | 6 lazy, 4 plagiarist, 8 sybil, 4 colluder, 4 spammer | 0.9618 | 42.98% |
| `test` 4 default | `snapshot_testnet_4.json` | 8,729,569 | 3 (2 / 1) | 16 | 1 lazy, 1 plagiarist | 0.9342 | 58.75% |
| `test` 6 zero-stake | `snapshot_testnet_6.json` | 8,729,569 | 27 (6 / 21) | 14 | 1 lazy, 1 plagiarist, 2 sybil, 1 colluder, 1 spammer | 0.9656 (all neurons) | 87.83% |

Note: on `test` netuid 4, **2/3 of calibrated miners are attackers** because the
staked-miner pool has only 3 UIDs and `_allocate_attacks` uses a budget of
`num_miners - 1` while trying to represent each attack family. In addition,
validator-side attacks are active by default (`round(16*0.15) = 2` colluding
validators and 2 weight-copier validators). Small-population results must be read
as stress tests of a specific topology, not as a forecast of a production subnet.

### 200-round simulation metrics (v0.3.3, seed 42, default `w = 0.0`)

All three runs have `payout_status = "paid"` and 0 `nobody_paid_rounds`.

| Scenario | Attacker reward share | Capture ratio | Detection rate | Attack ROI | Balanced gate verdict |
|---|---:|---:|---:|---:|---|
| `test` 1 default | 9.10% [8.84%, 9.33%] | 0.4375 | 38.56% [36.79%, 40.29%] | 0.750 [0.698, 0.801] | **FAIL** (1/4: detection < 45%) |
| `test` 4 default | 39.49% [36.92%, 42.30%] | 0.5924 | 36.25% [31.50%, 41.00%] | 97.728 [90.728, 104.218] | **FAIL** (3/4: share, detection, ROI) |
| `test` 6 zero-stake | 9.93% [9.36%, 10.47%] | 0.4467 | 39.92% [36.75%, 43.08%] | 7.272 [6.792, 7.755] | **FAIL** (2/4: detection, ROI) |

The `test` 6 zero-stake numbers are identical to v0.3.1. The zero-stake floor
sets every included miner's stake to `1.0`, so the miner stake vector is flat;
with equal stakes the default `w = 0.0` and the `w = 1.0` ablation are
algebraically equivalent for this scenario. For `test` 1 and `test` 4 the
v0.3.1 numbers (`7.36%` and `26.50%` attacker share) came from the nonzero-stake
overlay and are historical ablations only.

### How to read these numbers correctly (important)

- **`attack_roi` is relative to `registration_cost`, not TAO staked.** In
  v0.3.1, registration cost is charged once and amortized over the horizon;
  the total reward pool over the horizon is 1 abstract unit. ROI is
  `(horizon gross − one-time cost) / one-time cost`, so `0` is break-even, `1.0`
  is a 100% return, and a loss is negative down to `-1.0`. The default
  `registration_cost = 0.002` is a fixed per-UID economic hurdle. When a tiny
  population of attackers captures a large reward share (as in `test` 4 with 2
  attackers among 3 miners), dividing by `0.004` yields a very large number
  (~65). **It is not an on-chain APY or token return.** When evaluating a
  specific subnet's economics, edit `registration_cost` in the calibrated JSON
  to match the subnet's actual per-UID burn/emission ratio before comparing ROI
  across designs.
- **Per-role table vs summary mean.** `result.json -> per_attack` reports both:
  `final_reward_share_of_subnet` / `final_detection_rate` are the **last round**
  (round 200), while `mean_detection_rate` is the mean over all 200 rounds and
  `summary` is the mean of all metrics across all rounds. On `test` 4, lazy and
  plagiarist finish at `final_detection_rate = 1.0` and 0% final-round share
  after accumulating rewards earlier in the run — their final-round 0% does not
  contradict the 36.25% run-level detection mean. On `test` 6 zero-stake, Sybil
  ends with 3.00% of subnet reward (`final_detection_rate = 0.5` for 2 Sybil
  UIDs vs `1.0` for the single-UID lazy/plagiarist/colluder/spammer roles),
  while its mean detection over all rounds is 38.00%.
- **What this says about validator concentration on testnet:** on `test` netuid 4
  and `test` netuid 6, validators hold ~100% of measured non-zero stake, and stake
  Gini is 0.93–0.97 (top-1 validator share 58.7% and 87.8%). Under SRTK's
  row-normalized, stake-weighted Yuma approximation with
  `detector_sensitivity = 0.70`, detection rates stay around 36–40% (below the
  45% `balanced` bar) on all three runs. That is a model-based sensitivity
  finding, not an observation of actual on-chain collusion on these subnets.

### Reproduce a run

```bash
python3 -m redteam calibrate \
  --snapshot examples/snapshot_testnet_4.json \
  --out cfg_test_4.json --rounds 200 --seed 42
python3 -m redteam run \
  --config cfg_test_4.json --out reports/test_4 \
  --rounds 200 --seed 42 --gate-preset balanced

# Zero-stake opt-in run on test netuid 6:
python3 -m redteam calibrate \
  --snapshot examples/snapshot_testnet_6.json \
  --out cfg_test_6_zs.json --rounds 200 --seed 42 \
  --include-zero-stake-miners --zero-stake-floor 1.0
python3 -m redteam run \
  --config cfg_test_6_zs.json --out reports/test_6_zs \
  --rounds 200 --seed 42 --gate-preset balanced
```

Without `--fail-on-gate`, `redteam run` exits `0` after writing artifacts even
when the gate fails (`result.json -> gate.passed` records `false`), so CI scripts
can attach reports first and gate merges separately or pass `--fail-on-gate` to
enforce. Note that `per_attack` final-round fields are read from the last round of
the run.

---

## 5. Cross-seed check on testnet (v0.3.3, default `w = 0.0`)

Issue #1 point 5 showed that a single-seed round CI is too narrow for design
comparisons. On v0.3.3, the testnet runs were repeated over seeds 42–61:

| Scenario | Attacker share, mean [95% cross-seed range] | Capture ratio | Detection rate | Attack ROI |
|---|---:|---:|---:|---:|
| `test` 1 default, 20 seeds | 9.03% [8.53%, 9.45%] | 0.434 [0.410, 0.454] | 38.14% [36.95%, 39.17%] | 0.736 [0.641, 0.817] |
| `test` 6 zero-stake, 20 seeds | 9.57% [8.10%, 11.24%] | 0.431 [0.365, 0.506] | 39.27% [37.91%, 40.59%] | 6.978 [5.750, 8.369] |

The `test` 1 20-seed mean moved from the v0.3.1 ablation's `9.15% [7.79%, 10.24%]`
to `9.03% [8.53%, 9.45%]`: without the miner-stake overlay the cross-seed spread
is slightly narrower. The `test` 6 zero-stake row is unchanged from v0.3.1
because the zero-stake floor equalizes all miner stakes, making `w = 0.0` and
`w = 1.0` equivalent there. As in section 4, the cross-seed range remains wider
than a single-seed round CI. The `finney` 8 16-day drift comparison from the
v0.3.0 case study is omitted here because that 2026-12-24 snapshot was not
committed and its numbers came from the old consensus-only model; re-export a
fresh snapshot and rerun with `--seeds 20` before making a drift claim.

**Takeaway for CI users:** pinning a snapshot once is fine for regression tests of
the simulator, but not for claiming a subnet is currently safe. Re-export at
review time, run `--seeds 20`, and pin the block in the artifact (`block` is
stored in both the snapshot and `stake_source`).

---

## 6. Scope and relationship to live multi-node testnet runs

We explicitly separate what SRTK proves from what live on-chain testnet runs
prove:

| Dimension | SRTK (this repository) | Live multi-node testnet runs |
|---|---|---|
| Chain footprint | Read-only metagraph export | Signed transactions, hotkeys, test TAO burn/stake |
| Cost to run | Free; seconds on one machine, no wallet | Test TAO faucet requests, nodes kept online across epochs |
| What is measured | Transparent Yuma-style stake-weighted consensus approximation + detector model + attacker archetypes + CI gate | Real runtime consensus, real incentive emission, real networking and epoch behavior |
| Main use before a live run | Screen population topologies, stake concentration, attack-mix sensitivity, and gate thresholds **before** spending test TAO on nodes | Validate that an incentive design behaves on the actual chain runtime |

In late December 2026, multiple Track 1 / Track 2 teams in the official hackathon
group are planning small live testnet deployments (for example 2–3 validators
plus 3–8 miners) to observe real on-chain rewards. SRTK does not claim to replace
those runs. It complements them as a **pre-flight and CI layer**: export the
testnet metagraph read-only, stress-test candidate attack mixes and gate presets
in seconds offline, find the leaky archetype and threshold gap, and only then pay
the operational cost of standing up multi-node testnet validators and miners.

## Limits

- Snapshot data is point-in-time at the blocks listed above and changes with
  testnet churn. To refresh, re-run `scripts/export_metagraph.py` with the same
  `--netuid` and `--network`.
- SRTK's simulator is an interpretable approximation of Yuma-style stake-weighted
  consensus, not a bit-exact replica of Substrate/Bittensor runtime arithmetic,
  bonds, alpha price curves, or emission halving/splitting rules.
- Zero-stake non-permit UIDs on testnet are not proven active miners from stake
  data alone; `--include-zero-stake-miners` is an explicit modeling choice and is
  labeled as such in every output.

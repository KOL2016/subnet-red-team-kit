# Threat model

## Scope

This threat model covers the incentive layer of a Bittensor-style subnet: emissions, UID slots, validator influence, and the scoring pipeline. It does not cover chain-level consensus, networking, key management, or smart-contract bugs (Bittensor does not use contracts for emissions).

## Assets to protect

1. **Emission share** — the fraction of subnet alpha that reaches honest contributors.
2. **UID slots** — the limited 256 slots; Sybils waste slots and dilute honest miners.
3. **Validator influence** — the ability to shape consensus weights.
4. **Reputation** — users trust that rewards track real work.
5. **Capital efficiency** — registration cost and stake lockup should deter low-value entry without excluding serious miners.

## Trust boundaries

```text
[subnet owner] --configures--> [incentive mechanism] <--scores-- [validators]
                                      |
                                      +--emits--> [miners]
                                      |
                                      +--observed by--> [this simulator]
```

The simulator trusts its config and its random seed. It does not trust miner outputs, validator weights, or stake distributions; those are inputs to be varied.

## Adversaries

### 1. Lazy miner

- **Precondition:** registered UID, minimal compute.
- **Behavior:** returns low-effort or stale output.
- **Why it can work:** if the scoring function rewards availability or uptime rather than quality, a lazy miner can still earn.
- **Modeled by:** `lazy`, quality multiplier 0.45, detectability 0.55.
- **Observable signals:** low score variance, low unique output, high latency-to-quality ratio.
- **Mitigations to test:** raise quality weight, add output diversity checks, reduce immunity for repeat offenders.

### 2. Plagiarist

- **Precondition:** can observe a high-quality miner's output.
- **Behavior:** copies the output and submits it as its own.
- **Why it can work:** similarity checks are expensive or absent; the copy scores near the original.
- **Modeled by:** `plagiarist`, quality multiplier 0.98, detectability 0.85.
- **Observable signals:** near-duplicate outputs, synchronized submission timing, low originality score.
- **Mitigations to test:** embedding similarity penalties, commit-reveal challenges, provenance attestations, random spot checks.

### 3. Sybil operator

- **Precondition:** capital to register many UIDs; no identity uniqueness requirement.
- **Behavior:** splits stake across many low-stake identities to capture per-UID emissions.
- **Why it can work:** per-UID rewards exceed registration cost, or stake-weight thresholds are low.
- **Modeled by:** `sybil`, quality multiplier 0.60, detectability 0.70, stake multiplier 0.08.
- **Observable signals:** correlated submission patterns, shared infrastructure, stake clustering, UID registration bursts.
- **Mitigations to test:** raise `registration_cost`, increase `stake_alpha` concentration, add per-operator caps, require proof of distinct work.

### 4. Collusion ring

- **Precondition:** control of both miner UIDs and validator stake.
- **Behavior:** validators boost ring miners and penalize outsiders.
- **Why it can work:** if the ring's stake exceeds the median threshold, it can shift consensus.
- **Modeled by:** `colluder` miners plus colluder validators in three groups; `collusion_boost` controls favoritism.
- **Observable signals:** validator score correlation with miner group membership, outlier scores against honest miners, coordinated weight changes.
- **Mitigations to test:** lower `collusion_boost`, increase validator count, require validator diversity, add correlation penalties, cap single-operator stake.

### 5. Spam miner

- **Precondition:** cheap registration or low per-submission cost.
- **Behavior:** floods the candidate pool with low-quality submissions to increase the chance of a lucky score.
- **Why it can work:** if scoring samples randomly or rewards volume, spam can win by brute force.
- **Modeled by:** `spammer`, quality multiplier 0.35, detectability 0.60.
- **Observable signals:** high submission volume, low average quality, repeated near-identical payloads.
- **Mitigations to test:** rate limits, quality-weighted sampling, registration cost, reputation decay.

### 6. Weight-copying validator

- **Precondition:** validator permit, no independent evaluation.
- **Behavior:** copies another validator's weights.
- **Why it can work:** copying is cheap and may free-ride on honest evaluation.
- **Modeled by:** `weight_copier`, copies an honest validator's row with small noise.
- **Observable signals:** high weight-vector similarity across validators, low evaluation latency, low unique score variance.
- **Mitigations to test:** diversify validator set, reward independent evaluation, penalize correlated weights, rotate evaluation tasks.

## Attack economics

The central trade-off is:

```text
attack profitability = (attacker reward share - registration cost) / registration cost
```

If `attack_roi` is below 1, the modeled attack loses money. If it is above 1, the design is paying attackers more than entry costs. A subnet should aim for `attack_roi <= 1` at realistic attacker fractions, while keeping `false_positive_rate` low enough that honest miners are not discouraged.

`capture_ratio` is the second lens: values above 1 mean attackers earn more per UID than honest miners. Even a small attacker share can be a problem if capture ratio is high.

## Out of scope

- Chain-level MEV or transaction ordering.
- Validator permit acquisition and stake delegation markets.
- Owner cut and alpha/TAO conversion.
- Social engineering, phishing, or key theft.
- Legal and regulatory risk.
- Real-world Sybil detection using identity documents.

## Defensive use only

This tool is intended for subnet owners, validator operators, auditors, and judges evaluating designs they control or are authorized to review. The simulated attacks are abstract economic roles, not exploit code. The project never connects to a network, never handles keys, and never submits transactions.

If you want to test a live subnet you do not own, ask the owner first and use a testnet.

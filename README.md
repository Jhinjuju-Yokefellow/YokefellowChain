# YokefellowChain

An isolated feasibility project for an **independent, EVM-compatible Yokefellow Layer 1**, built from Cosmos SDK, Cosmos EVM, and CometBFT components.

**Status:** local prototype only. The isolated native-YES Cosmos EVM development chain has been built and live-tested on four local validators. The operator has verified block consensus, native YES bank/EVM transfers, staking, fee distribution, stable supply and validator restarts. This is **not** a secure public network, approved monetary policy, production bridge or deployed mainnet. A fifth validator has subsequently been registered on the existing devnet, and an original validator has been unbonded and retired while remaining nodes continued consensus. This was a local test, not independent-host or production security verification.

## Objectives

- **One mandatory infrastructure asset:** native YES (18 decimals) for transaction fees, validator staking/rewards, and Bucket operating balances.
- **USDC remains a YES trading pair**, not a requirement for ordinary Network actions.
- **Apps and Buckets may issue other assets** for optional application-specific economies.
- The Network can sponsor participant transactions and attribute costs to the responsible Bucket, without exposing gas management to participants.
- Participants can operate independent validators and earn measurable rewards for actual duties. The economics, onboarding, liveness, and safety must be tested, not assumed.
- Retain the current Yokefellow Solidity contracts and Network API as the functional baseline; isolate compatibility changes.

## What is deliberately out of scope

- Production launch, public YES issuance, live USDC bridging, new token distribution, staking real assets, or rewriting the existing website/Network.
- A homemade consensus protocol. We will evaluate established, open-source consensus software and independently control the chain's genesis and validator set.
- Mainnet or Base Sepolia modifications.

## Source-of-truth baseline (2026-11-22)

| Source | Pinned reference |
|---|---|
| YokefellowNetwork `main` | `8f5533fa00248f3632fc4237b738c4ea5c81af42` |
| YokefellowV2 `main` | `b45c56fdecf13f95d8a024a4c9c425fae7c1a31c` |
| Upstream `cosmos/evm` | `b700a9e3c674efde774304da7528bc75c6652582` |

The upstream pin is a reproducibility reference, **not** a security endorsement or version selection for production.

## Repository map

- [`docs/architecture.md`](docs/architecture.md) — boundaries and design rules
- [`docs/evaluation.md`](docs/evaluation.md) — staged proof-of-concept with pass/fail criteria
- [`docs/decisions.md`](docs/decisions.md) — unresolved design choices
- [`scripts/bootstrap-upstream.sh`](scripts/bootstrap-upstream.sh) — download pinned upstream Cosmos EVM sources into ignored local sandbox
- [`scripts/check-prerequisites.ps1`](scripts/check-prerequisites.ps1) — non-destructive Windows development-environment checks
- [`chain/README.md`](chain/README.md) — the upstream four-node baseline and native-YES development boundary
- [`docs/native-yes-devnet.md`](docs/native-yes-devnet.md) — isolated native YES and genesis procedure, test allocations, and acceptance checks
- [`scripts/native_yes_devnet.py`](scripts/native_yes_devnet.py) — pinned-source worktree fork and four-node local YES genesis builder
- [`scripts/validator_rotation.py`](scripts/validator_rotation.py) — isolated fifth-node preparation, unsigned validator manifest and read-only membership/retirement checks
- [`docs/validator-rotation.md`](docs/validator-rotation.md) — the step-by-step local fifth-validator onboarding and controlled rotation procedure
- [`scripts/validator_lottery_sim.py`](scripts/validator_lottery_sim.py) — offline research simulator for reserved Yokefellow consensus seats, ELO band lotteries, assignment collateral and adversarial Sybil splits
- [`scripts/test_validator_lottery_sim.py`](scripts/test_validator_lottery_sim.py) — deterministic tests for seat selection, collateral release and fixed-capital splitting
- [`docs/validator-lottery-simulation.md`](docs/validator-lottery-simulation.md) — model assumptions, example scenarios and limitations
- [`scripts/reputation_committee_sim.py`](scripts/reputation_committee_sim.py) — research v2: evolving evidence-based reputation, constrained bracket selection, and coordinated long-con attacks
- [`scripts/test_reputation_committee_sim.py`](scripts/test_reputation_committee_sim.py) — tests for confidence, rating changes, stake reuse, committee caps, and attacker behavior
- [`docs/reputation-committee-simulation.md`](docs/reputation-committee-simulation.md) — experiment assumptions, CLI comparisons and limitations
- [`scripts/evidence_slashing_sim.py`](scripts/evidence_slashing_sim.py) — research v3 revised: performance-dependent bond cooldowns govern eligibility; only adjudicated malicious proof permits YES seizure
- [`scripts/test_evidence_slashing_sim.py`](scripts/test_evidence_slashing_sim.py) — 61 regression tests covering slashing, collateral cooldown, selective coordinated withholding and synthetic veteran attacker histories
- [`docs/evidence-slashing-simulation.md`](docs/evidence-slashing-simulation.md) — reproducible comparisons and limitations of simulated identity proof
- [`docs/coordinated-withholding-simulation.md`](docs/coordinated-withholding-simulation.md) — conditional quorum disruption, long-con veterans, attacker Sybil density, collateral cooldown and no-provable-malice tests
- [`scripts/committee_resilience_sim.py`](scripts/committee_resilience_sim.py) — committee sizes and diversity, retry and replacement diagnostics, conflicting certificate probes and attacker economics
- [`scripts/test_committee_resilience_sim.py`](scripts/test_committee_resilience_sim.py) — 22 additional regression tests
- [`docs/committee-resilience-simulation.md`](docs/committee-resilience-simulation.md) — controlled comparison commands and safety assumptions
- [`scripts/committee_handoff.py`](scripts/committee_handoff.py) — explicit checkpoint and conservative retirement certificates
- [`scripts/test_committee_handoff.py`](scripts/test_committee_handoff.py) — 16 handoff and correlated-failure regression tests
- [`docs/committee-handoff-research.md`](docs/committee-handoff-research.md) — matched 40-seat concentration, outage and compromised-reserved-node stress scenarios
- [`docs/rolling-cooldown-research.md`](docs/rolling-cooldown-research.md) — rolling missed-duty history, bounded cooldowns, and matched attacker/outage comparisons
- [`docs/principal-penalty-research.md`](docs/principal-penalty-research.md) — fivefold missed-duty penalties from assignment principal, funded redeposits, and depletion tests
- [`docs/escalating-principal-penalties.md`](docs/escalating-principal-penalties.md) — bounded rolling financial escalation, funded restoration, and matched outage/concentration experiments
- [`docs/reserve-recovery-and-capital-research.md`](docs/reserve-recovery-and-capital-research.md) — fixed attacker capital and precommitted independent reserve recovery probes
- [`docs/population-scale-research.md`](docs/population-scale-research.md) — exact network sizes, fixed/percentage attacker capital, bracket eligibility and reserve diagnostics

## Current development milestone: native chain economics

Custom committee simulations are preserved as offline research, not the consensus implementation. Continue with the existing Cosmos EVM / CometBFT chain. Measure actual transaction fees, voting power, fee distribution and workload before choosing validator rewards or changing fee parameters. No transaction fee or issuance policy has been approved by these simulations.

With the existing native YES devnet running, use:

```bash
python3 -m unittest discover -s scripts -p 'test_chain_economics.py' -v
python3 scripts/chain_economics.py --node 4 --blocks 20
```

This read-only audit checks the known local genesis and supply, live chain IDs, active voting power, available module parameters and recent EVM receipts. It does not sign transactions or change fees. Use an active node index 0–4 if node4 is unavailable. The separate, explicit `--transactions 10 --execute` option sends ten sequential 1-fellow Cosmos bank transfers from the existing disposable node0 account to node4, with the already tested 200000-fellow fee and 200000 gas limit. It waits for each finalized receipt and verifies supply. This is not a throughput benchmark or an EVM contract workload. Do not reuse signing keys outside the sandbox.

## First local action

Run `scripts/check-prerequisites.ps1` from PowerShell. Then from WSL or Linux run `bash scripts/bootstrap-upstream.sh`. This **downloads only** the pinned Cosmos EVM sources; it does not run a chain or modify any existing Yokefellow database.

The pinned upstream example has already passed the four-node baseline test. Use the isolated worktree procedure documented in `docs/native-yes-devnet.md` to prepare and test native YES **without modifying the verified upstream**. We do not rename a display token and claim that native gas, staking, billing, and reward semantics are implemented.

## Separation rule

All endpoints, chain IDs, keys, genesis files, databases, and deployments created here must be independent from YokefellowNetwork, YokefellowV2, Base Sepolia, Base mainnet, and the current disposable Anvil environment. No real private keys, genesis validator keys, or `.env` values belong in Git.

## Run the independent validator-lottery research model

```bash
python3 -m unittest discover -s scripts -p 'test_validator_lottery_sim.py' -v
python3 scripts/validator_lottery_sim.py --sybils-per-attacker 1
python3 scripts/validator_lottery_sim.py --sybils-per-attacker 4
```

Both examples hold attacker collateral constant while changing how many identities control it. This is an **offline, security-unverified experiment**: it does not change CometBFT's validator selection, staking, YES supply, or the running devnet. Inputs are not production policy.

## Test evolving reputation and long-con committee attacks

```bash
python3 -m unittest discover -s scripts -p 'test_reputation_committee_sim.py' -v
python3 scripts/reputation_committee_sim.py --attacker-aliases 1
python3 scripts/reputation_committee_sim.py --attacker-aliases 4
```

These are **offline research simulations only**. The actual chain still uses the existing CometBFT/Cosmos staking rules. Reputation bands, founder seats and ELO-lottery selection are not implemented in consensus. See [`docs/reputation-committee-simulation.md`](docs/reputation-committee-simulation.md).

## Research v3 revised: collateral cooldown and proven malicious slashing (offline only)

```bash
python3 -m unittest discover -s scripts -p 'test_evidence_slashing_sim.py' -v
python3 scripts/evidence_slashing_sim.py --attack-mode withhold --cooldown-mode static
python3 scripts/evidence_slashing_sim.py --attack-mode withhold --cooldown-mode performance
python3 scripts/evidence_slashing_sim.py --attacker-aliases 1 --attack-mode equivocate --slash-scope assignment
python3 scripts/evidence_slashing_sim.py --attacker-aliases 1 --attack-mode equivocate --slash-scope operator
```

Successful duties unlock a commitment after its standard evidence window. Missed duties extend that commitment's cooldown, naturally reducing future participation **without a malicious ban or an arbitrary lottery throttle**. A missed duty in a stalled epoch now incurs a separate performance charge of three duty rewards by default. Only adjudicated proof of malicious conduct can lead to full confiscation. By default, this confiscates **all YES collateral pledged by the offending operator**, not only the bond for the offending action. It does not seize unrelated users' funds or merely suspected aliases. Confiscated YES moves to an illustrative security fund and is never burned. All amounts and identity proofs are **research assumptions**, not production rules; no real keys or live chain state are modified. See [the revised cooldown/slashing guide](docs/evidence-slashing-simulation.md).

## Research: coordinated long-con vote withholding (offline only)

```bash
python3 -m unittest discover -s scripts -p 'test_evidence_slashing_sim.py' -v
python3 scripts/evidence_slashing_sim.py --attack-strategy always --attack-mode withhold
python3 scripts/evidence_slashing_sim.py --attack-strategy quorum --attack-mode withhold
python3 scripts/evidence_slashing_sim.py --attack-strategy quorum --attack-mode withhold --honest-per-band 15 --trials 200 --epochs 100
```

In `quorum` mode, attackers behave honestly until the elected coalition is large enough to threaten finality. Withholding creates observable misses and longer collateral cooldowns, **not provable malice or full collateral confiscation**; a limited performance charge applies to missed duties in stalled epochs. Use `--attacker-history established` or `--attacker-history veteran` to simulate attackers who already earned long service histories. Neither their identities nor the history-farming cost are actually verified. See [coordinated withholding research](docs/coordinated-withholding-simulation.md).

## Three-reward performance charge

The default `--miss-penalty-multiplier 3` charges 3 YES per missed duty at a 1 YES reward rate. There is no reward for that missed duty. By default `--penalty-scope stall` charges only operators who miss a duty in a stalled epoch; successful voters are not charged. `--penalty-scope miss` tests charging every miss. Each assignment bond has an experimental additional 12 YES performance reserve (`--performance-reserve-yes 12`), pooled within its operator. The base bond is not reduced by these limited charges. Rewards restore the reserve before becoming unpledged earnings; accumulated earnings are automatically repledged to cover reserve losses. Once the reserve cannot cover a charge, additional funding or earnings from other work are needed; external funding and other work are not modeled. Full malicious confiscation includes the pledged reserve. Rewards are prefunded, charges and seizures transfer to security-fund ledgers, and conservation is asserted.

Compare otherwise identical scenarios:

```bash
python3 scripts/evidence_slashing_sim.py --attack-mode withhold --attack-strategy quorum --miss-penalty-multiplier 0
python3 scripts/evidence_slashing_sim.py --attack-mode withhold --attack-strategy quorum --miss-penalty-multiplier 3
```

The new output separates attacker and honest fines, rewards, and attacker net earnings. `conflicting_quorum_capacity_epochs` counts committees with sufficient adversarial overlap for two conflicting strict quorum certificates (a necessary capacity condition, not an executed safety attack). `attacker_only_quorum_capacity_epochs` counts committees where adversaries alone have enough seats for a quorum. Neither metric establishes acceptance of invalid transactions. Charge attribution and eventual settlement after a stalled epoch are abstract assumptions of the simulator.

## Committee resilience experiments

Compare committee sizes with fixed operator funding, strict versus flexible reputation quotas, provider diversity, same-committee retries, and destructive versus economically motivated attackers. The certificate probes distinguish conflicting valid blocks from invalid state transitions. Replacement candidate probes do not authorize a new committee on timeout alone. See [committee resilience research](docs/committee-resilience-simulation.md).

## Committee handoff and failure stress tests

The resilience model now probes retirement certificates and supports persistent provider outages and compromised reserved nodes. See [the handoff research guide](docs/committee-handoff-research.md) for tests and matched 40-seat comparisons. A timeout never grants authority to a successor by itself; valid certificates rely on authenticated signatures, trusted chain state and honest quorum intersection.

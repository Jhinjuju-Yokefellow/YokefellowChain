# YokefellowChain

An isolated feasibility project for an **independent, EVM-compatible Yokefellow Layer 1**, built from Cosmos SDK, Cosmos EVM, and CometBFT components.

**Status:** research / local prototype only. This repository does **not** contain a deployed YES chain, a validated native-YES runtime, a validator reward system, or a production-ready bridge. The devnet branch contains an **isolated native-YES/genesis preparation tool** pending live executable validation.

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

## First local action

Run `scripts/check-prerequisites.ps1` from PowerShell. Then from WSL or Linux run `bash scripts/bootstrap-upstream.sh`. This **downloads only** the pinned Cosmos EVM sources; it does not run a chain or modify any existing Yokefellow database.

The pinned upstream example has already passed the four-node baseline test. Use the isolated worktree procedure documented in `docs/native-yes-devnet.md` to prepare and test native YES **without modifying the verified upstream**. We do not rename a display token and claim that native gas, staking, billing, and reward semantics are implemented.

## Separation rule

All endpoints, chain IDs, keys, genesis files, databases, and deployments created here must be independent from YokefellowNetwork, YokefellowV2, Base Sepolia, Base mainnet, and the current disposable Anvil environment. No real private keys, genesis validator keys, or `.env` values belong in Git.

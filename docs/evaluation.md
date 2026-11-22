# Feasibility evaluation

## Gate 0 — Baseline freeze

- [ ] Record exact Git SHA, toolchain versions and checksum of every imported source.
- [ ] Complete existing clean-room contract compilation and tests separately.
- [ ] Keep prototype keys, RPC, chain ID, database, and network ports distinct.

## Gate 1 — Independent EVM chain starts

- [ ] Boot official pinned `cosmos/evm` `evmd` example without edits.
- [ ] Confirm native denom, EVM chain ID, genesis hash, state, JSON-RPC and fee accounting.
- [ ] Boot 3+ validator nodes and document block production/finality.
- [ ] Stop one node and verify the expected liveness/fault-tolerance limits.

## Gate 2 — Native test YES

- [ ] Configure a distinct experimental chain and native 18-decimal test YES denomination.
- [ ] Pay fees in **native YES**, not ETH/ATOM/AVAX or a separate infrastructure token.
- [ ] Show a funded Bucket operating balance and sponsored user transaction with a verifiable YES charge or debit.
- [ ] Define whether Solidity uses a native-value adapter or WYES, with conservation tests.

## Gate 3 — Real Yokefellow functions

- [ ] Deploy and verify the pinned Solidity sources (do not silently reduce the graph).
- [ ] Activate a Bucket and test its ownership/title, wallet binding and invalidation rules.
- [ ] Mint, transfer and modify NFT metadata under valid App permissions.
- [ ] Create a reusable Pool template; user funds a Pool; check settlement and authorization boundaries.
- [ ] Auction a test NFT for YES and verify fee and payout accounting.
- [ ] Trade Bucket token/YES and simulate YES/USDC using **mock** USDC.
- [ ] Reconcile events in the Network indexer and check website flows.

## Gate 4 — Participation and security economics

- [ ] Validator admission, staking, delegation, slashing and reward policy.
- [ ] Test signer rotation, downtime, attempted double-signing, and upgrade procedures.
- [ ] Model annual issuance, fee income, reward concentration and validator operating expenses.
- [ ] Demonstrate at least one independent operator outside the founding node set.

## Decision

Compare against the same operations on Base: user friction, per-action costs, infrastructure and support expenses, recovery, decentralization, security, external liquidity and ongoing maintenance.

**No production chain launch unless all gates are met and the independent security/operating model is viable.**

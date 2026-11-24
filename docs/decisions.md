# Decision log

**Status: monetary policy approved; implementation pending.** Other decisions below remain open unless explicitly resolved.

1. **Chain identity.** Cosmos chain ID, EVM chain ID, Bech32 HRP, YES native denomination and exponent. Avoid collision with any existing network.
2. **Genesis.** Initial YES supply, founder allocation, community distribution, vesting, staking pool, test-only versus real issuance.
3. **Consensus.** Initial validator set, permissionless entry criteria, minimum stake, delegation, slashing and power concentration controls.
4. **Rewards.** Validator compensation, fee distribution, long-term issuance policy, reward conditions and governance amendment limits.
5. **Fees.** Native gas price discovery; Bucket-prefunded sponsorship and operator-billed Network operations; usage caps and overdraft handling.
6. **Trading.** YES as chain-native asset; WYES/contract integration; YES/USDC price discovery and external USDC access.
7. **Contracts.** Compatibility with installed 41-contract source graph and release verification; NFT modules and EIP-712 domains.
8. **Operations.** Node/RPC redundancy, block explorer, transaction indexer, emergency recovery, upgrades and disaster response.
9. **Governance.** Who can propose/approve upgrades and mint-policy changes; division of authority between tokenholders, validators and platform operators.
10. **Public launch.** No production token or migration decision until evaluation outcomes are documented.

Do not duplicate existing Yokefellow infrastructure code in this repository before identifying the needed integration boundary.

## Approved native YES monetary policy (2026-11-23)

- Launch YES as native YokefellowChain currency, not as a separately issued ERC-20.
- Retain standard CometBFT/Cosmos staking and EVM execution; custom committee selection is deferred.
- Scheduled issuance ceiling: 912,502,138 YES over 23 years, annual issuance declining by 5%. Reconcile exact integer annual amounts against the original approved tokenomics before enabling minting.
- Yokefellow initiates annual issuance; consensus must enforce the year, amount, cumulative limit and prevention of duplicate issuance.
- Allocate 5% of annual issuance to a dedicated validator compensation reserve and the remaining 95% to the Yokefellow treasury. Release reserve rewards progressively using standard validator/delegator reward accounting; do not add inflation on top of the schedule.
- Allocate native transaction fees 80% to validator/delegator rewards and 20% to the Yokefellow treasury. The issuance reserve is not transaction fee revenue and must not be taxed again by this split. Platform fees remain separate.
- No permanent destruction of YES. Any unavoidable burns require explicit, bounded, supply-accounted recovery; no unrestricted remint authority.
- When scheduled issuance ends, fee revenue and remaining funded reserves support rewards.
- Standard Cosmos community-pool funds are not automatically company treasury funds. Implement and verify the designated treasury destination and authority before enabling the approved fee split; do not treat the current community tax as treasury payment.

These are approved economic rules, not a claim that the chain enforces them yet. The current disposable devnet keeps its existing genesis, balances and inflation settings. No production funds or issuance are authorized by this record.

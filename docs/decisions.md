# Decision log

**Status: OPEN** — these are questions to test, not approved production rules.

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

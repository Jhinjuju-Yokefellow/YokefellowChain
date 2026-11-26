# Experimental Yokefellow chain implementation

## Current state

The chain-specific Go source is maintained in [source/evmd](source/evmd). Fresh isolated forks install these files over the pinned Cosmos EVM dependency; existing successful worktrees and node state are not rewritten. The older patch path is retained only for incomplete worktree recovery. This source consolidation introduces no monetary-policy or consensus changes.

A four-node **upstream Cosmos EVM** local network has been booted and tested on a Windows/WSL2 Docker host. The observed chain ID is `local-4221`. All four nodes agreed on block 23, and blocks 30 → 32 → 33 were finalized with one of the four validator containers stopped. The stopped node was restarted afterward.

These observations demonstrate a healthy upstream development baseline, **not** Yokefellow-native YES, production fault tolerance, or rotating validators.

## Yokefellow development chain identity

The identity values originally proposed in [devnet/identity.proposed.json](devnet/identity.proposed.json) have now been implemented and live-tested in the **isolated disposable development chain**. They remain provisional for any production network. In particular:

- `yoke` is the 18-decimal native YES denomination for newly generated devnets (1 YES = 10^18 Yokes). Historical `fellow` and `ayes` devnet state requires its original binary; create a fresh genesis for this rename. The monetary schedule and allocations are unchanged.
- `yokefellow-dev-1` and EVM chain ID `84532026` identify the live isolated development network, not approved public identifiers.
- No founder, community, validator or other YES genesis allocation is invented here. Emission and allocation rules must be explicitly reconciled with the existing Yokefellow tokenomics before applying them.
- The independent upstream local-4221 baseline is retained. Yokefellow's separate chain now uses four initial native YES genesis validators. Reputation selection and independent validator policy remain unimplemented.

## Repeatable baseline verification

In the existing Ubuntu clone, with all four nodes running:

```bash
python3 /mnt/c/Users/spyok/YokefellowChain/scripts/verify-localnet.py
```

If the checkout is elsewhere, run the script from its actual checkout path.

The verifier makes **read-only CometBFT HTTP requests** to host-mapped ports 26657, 26667, 26677 and 26687. It checks the chain ID, nonzero heights, `catching_up` flags and identical block ID hashes at the same common block height. It exits nonzero on failures and does not alter the chain. The default expected chain ID is `local-4221`; override with `--chain-id` when testing a different network.

## Native-YES implementation and live proof

The branch includes [`scripts/native_yes_devnet.py`](../scripts/native_yes_devnet.py) and [the build/run/verification procedure](../docs/native-yes-devnet.md). The fork is separate from the verified upstream network. The Go build, four-validator consensus, Cosmos and Ethereum-signed YES transfers, fee distribution, test supply conservation, delegation and restart recovery have been observed on the isolated devnet.

## Local native YES proof and validator onboarding

The disposable yokefellow-dev-1 chain has now passed live four-node consensus,
Cosmos bank transfer, Ethereum-signed native YES transfer, fee accounting
(2% community tax and four validator reward allocations), staking delegation,
4,000-test-YES supply preservation, and individual validator restart checks.

The next local proof is a fifth node joining the SAME live chain through
the normal onchain validator registration path. See
[validator onboarding and rotation](../docs/validator-rotation.md), plus
[scripts/validator_rotation.py](../scripts/validator_rotation.py).

**Validator voting powers are not necessarily equal:** the genesis self-bond
is 100 YES for each original validator; the later 1 YES delegation to validator
1 increases its stake slightly. Real voting power must be checked onchain
before rotation, since future delegations can change it. Node count alone is
not a fault-tolerance proof.

## Completed native YES foundation criteria

The native YES application fork and local tests addressed:
1. Separate chain identity and a reproducible, **disposable** four-validator test genesis.
2. A true native YES denomination wired consistently through bank metadata, staking, fee market, fee collection and EVM denomination/chain ID configuration.
3. Explicitly test-only allocations (with values documented and approved before minting), never production issuance.
4. Tests for gas payment, bank transfers, EVM transactions, denomination consistency, restart and multi-validator block agreement.

Do not deploy or migrate existing Yokefellow contracts until those tests pass. No real keys, seed phrases, generated genesis validator keys, state directories, or secrets belong in Git.

## Native issuance implementation

`source/evmd/yespolicy` contains the exact 23-year schedule from `YokefellowNetwork/v1/contracts/YES.sol`, including the final-year reconciliation, the approved 5/95 allocation and consensus-time year boundaries. The maintained app disables the upstream inflation mint function. The authorized annual mint handler, persistent issued-year ledger, reward reserve release and fee split are not active yet. Existing running binaries and genesis are unchanged. Build a new isolated worktree before testing; do not replace active validator binaries.

### Signed annual issuance candidate

The chain now has a native signed issuance entry point, a persistent issued-through-year cursor, full genesis export/import preservation, and atomic mint/treasury settlement. It accepts only a successful standard Cosmos bank transaction containing one 1-aye treasury self-transfer and memo `yokefellow:mint-annual-v1`, signed by the genesis-designated treasury. Initial test allocations count against year-one treasury issuance; burns never reopen the issuance cursor. The 5% reserve remains in the mint module account, unavailable to the treasury, pending the reward release implementation.

Fresh disposable genesis generation can opt in with `--enable-test-issuance`. It prints the funded test account chosen as treasury. This is a source candidate, not a compiled or live-verified release. Do not start a second devnet with conflicting ports/chain identity, edit a running genesis, or enable production issuance. The existing devnet is unchanged.

### Native validator rewards candidate

For a new opt-in issuance genesis, the begin-block hook transfers 20% of collected native YES transaction fees directly to the genesis-designated treasury (fractional Yokes are carried forward). The remaining 80% enters the ordinary Cosmos distribution mechanism. Each funded annual validator reserve tranche unlocks over 365 days from its actual issuance and enters the same reward mechanism only after the fee split; it is not minted again or taxed again. The standard Cosmos community tax is set to zero before allocation; ordinary reward rounding residuals can still accrue to the community pool. The reward ledger is part of the existing issuance export. Existing non-opt-in devnets are unaffected. This is an uncompiled source candidate; validate native bank and EVM fee collection, reward withdrawal, reserve release and restart accounting on a separate disposable chain before deployment. Penalty burn recovery and comprehensive supply controls are separate remaining work.

### Native supply protection candidate

The opted-in chain now compares actual native bank supply at finalized block boundaries with the expected supply after authorized annual issuance and recovery. The state records cumulative net reductions and restorations, and rejects unexpected net increases. A distinct treasury-signed one-aye self-transfer with memo `yokefellow:recover-supply-v1` restores only the previously finalized, unrestored reduction. It funds the existing governance-controlled Cosmos community pool, not the treasury or penalized validator; no unrestricted mint or reopening of issuance years. This preserves standard slashing penalties. Net supply reduction is not proof of a particular slashing event; ordinary EVM balance updates must conserve net supply and be verified in the integrated build. This candidate has not been compiled or live-verified. Existing non-opt-in devnet state remains untouched. No production issuance is authorized.

# Coordinated Yokefellow chain upgrades

## First release: yokefellow-spot-public-queries-v1

The existing Cosmos SDK v0.54.3 x/upgrade module is the consensus authority for planned software upgrades. Its handler runs in PreBlock at the governance-approved height, then records the completed name and increments the protocol version. The old binary has no handler for this name and halts at the upgrade boundary. The new release retains the previous stores and the upstream reference upgrade handler. This release sets one activation flag in the already mounted native exchange store; no reset, export, genesis rewrite, new allocation or exchange redeployment is involved. The exchange still rejects invalid callers for all writes. New genesis instances of this release start with the corrected public query rule. Do not schedule this first release against a new genesis that already contains that flag.

## Build separately; do not touch running node homes

```bash
cd /mnt/c/Users/spyok/YokefellowChain
git pull --ff-only
python3 scripts/native_yes_devnet.py fork --upstream "$HOME/cosmos-evm" --target .sandbox/yokefellow-upgrade-v1
cd .sandbox/yokefellow-upgrade-v1
make build
sha256sum build/evmd
```

Keep the old exchange binary intact. Check all four nodes are running the same exchange genesis and agreeing at a finalized height. Query live governance params and status with the old binary. Voting periods are on-chain policy; do not assume a proposal takes seconds. Measure actual block cadence before choosing a height with a conservative buffer beyond the voting deadline. Do not schedule an upgrade until the new executable is built and its checksum has been verified on all operators' hosts.

## Governance scheduling

Use the existing on-chain governance authority, not a private key that bypasses governance. The pinned SDK CLI exposes `tx upgrade software-upgrade NAME --upgrade-height HEIGHT --title TITLE --summary SUMMARY --deposit COINS`. For a manually distributed binary, `--no-validate` disables only CLI validation of the optional automated-download manifest; it does not bypass on-chain governance. Include the agreed source commit and binary SHA-256 in the proposal summary. Set the required deposit from live governance params. Expedited voting is optional, uses live expedited deposit and threshold, and may convert to normal voting if not passed. This is not a way to bypass voting. Submit explicitly, obtain the proposal ID from its finalized receipt, then each operator independently reviews and votes using `tx gov vote ID yes`. Confirm proposal passage and query the current upgrade plan before preparing the cutover. Do not force an upgrade height, edit a genesis or manually write upgrade-info.json. No unsafe-skip-upgrades.

## Cutover

1. Before the scheduled height, pause new exchange submissions at the website/Network and record block-one hash, finalized height/app hash, YES supply, participant wallet balances and nonces, exchange credits/locked balances, resting order IDs and quantities, trade history. The validators must remain running on the old binary.
2. At the approved height the old binary halts with the SDK upgrade-needed message, writes data/upgrade-info.json, and retains its database. Confirm the expected plan name/height on every node, stop any remaining old validator process gracefully and ensure no duplicate consensus signer is running. Do not start the new binary early; the SDK rejects early replacement while a plan is pending.
3. Make offline backups of each original node home (including consensus sign state) with restricted permissions, or coordinated storage snapshots. Never run a copied consensus key on two nodes. These backups are for disaster recovery, not arbitrary rollback of a live validator's sign state.
4. Start the new binary against exactly the original .sandbox/native-exchange-devnet/node{0,1,2,3}/evmd homes, same chain ID and networking flags, once the old processes are stopped. Do not run genesis or init. The SDK executes the handler and continues from the existing ledger.
5. Check the applied upgrade height using `query upgrade applied yokefellow-spot-public-queries-v1`, agreement at a block beyond the upgrade height, identical block-one hash, and the recorded supply, balances, nonces, order IDs and trade history (allow only known governance deposits/fees, block rewards and deliberate transactions). An unsigned eth_call to market(1) must now succeed; the Network can continue using its existing read context. Submit one real post-upgrade transaction to demonstrate continuity, then reopen website writes.

If activation fails, preserve logs, node databases and consensus sign state; do not resume the old binary after an upgrade has committed. Repair deterministically and coordinate with validators. A new store in a future release requires a named StoreUpgrades loader and migration, with the same governance and cutover workflow. Production also needs independent hosts, secure signing, reproducible signed release artifacts, audited upgrades and a tested recovery plan.

This document is a local development procedure, not an assertion that a live upgrade has already succeeded.

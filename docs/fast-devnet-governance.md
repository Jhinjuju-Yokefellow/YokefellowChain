# Fast development governance

Use the explicit `--fast-governance` genesis option for disposable local development only. Standard voting and max deposit periods become 300 seconds; expedited voting becomes 60 seconds. Quorum, thresholds, collateral, supply and proposal deposits are unchanged. Default generation is unchanged. Never use this profile for production.

To preserve the existing devnet and pending proposal, generate a **different** output directory. Use the pre-upgrade exchange binary for the first actual upgrade rehearsal; the already-built upgrade binary activates the public query correction at fresh genesis and cannot rehearse the same release a second time.

```bash
cd /mnt/c/Users/spyok/YokefellowChain
git pull --ff-only
python3 scripts/native_yes_devnet.py genesis \
  --binary .sandbox/yokefellow-exchange/build/evmd \
  --output .sandbox/native-fast-devnet \
  --enable-test-issuance --enable-test-exchange --fast-governance
```

This creates new disposable consensus keys, validator accounts and ledger. It does not migrate any balances or orders. Old homes remain untouched. Both sets use the same local ports and development EVM chain ID: stop the old processes gracefully before starting the new nodes, never run both sets together. Record the new first-block hash, create the market using the newly designated authority, repin Network and website, reset stale wallet nonce/activity state and fund test accounts. Do not reuse real wallets or signed transactions across these disposable genesis instances. A new production network requires unique chain identity. Confirm live governance parameters before submitting the first expedited upgrade proposal; choose an activation height safely beyond the 60-second voting period, e.g. current height plus 60 blocks at five-second cadence. Verify the proposal passes before activation. Preserve the new ledger through upgrades thereafter.

This changes only development genesis generation. Existing chain state and pending governance votes are unaffected. The existing veto-burning policy is not changed here and remains a mainnet supply-policy gate.

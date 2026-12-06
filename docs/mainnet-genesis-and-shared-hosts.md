# Mainnet genesis and shared hosts

Existing desktop validator: yf-validator-1. Keep /var/lib/yokefellow/.prepared and /etc/yokefellow/prepared.json intact. No new genesis or keys are required to update the installer.

## Genesis assembly

Copy chain/mainnet/genesis-input.example.json to a private working directory. Fill in the actual public validator enrollment identities, separate staking operator public EVM addresses, allocations in integer yoke, explicit UTC genesis time, treasury and exchange authority. All four genesis validators require equal self-bonds. Decide actual amounts, commission and minimum self delegation before producing signed transactions. Genesis allocations count against year one's treasury share. No tUSD or USDC is minted. Do not publish the draft as genesis.

Export only the public initialization template from the existing prepared desktop node:
```bash
sudo cat /var/lib/yokefellow/.prepared/config/genesis.json > mainnet-empty-template.json
```
Once the complete specification is approved:
```bash
python3 scripts/mainnet_genesis.py template --template mainnet-empty-template.json --spec genesis-input.json --output unsigned-genesis.json
```
Distribute that unsigned template to the four operators for signing their own create-validator gentxs, using the reviewed binary and their separate staking account keys. Do not copy consensus keys between hosts. Use node ID in each gentx memo, not a private key. The signature workflow needs verification against the actual binary's gentx CLI and the actual operator keyring before use. Collect only the signed transaction JSON files.

```bash
python3 scripts/mainnet_genesis.py assemble --template mainnet-empty-template.json --spec genesis-input.json --binary .sandbox/yokefellow-mainnet/build/evmd --gentx gentx-1.json --gentx gentx-2.json --gentx gentx-3.json --gentx gentx-4.json --output genesis-candidate.json
```
The assembler checks identities, bonds, commission, allocation sum and module validation; it cannot certify consensus signature acceptance or a successful InitChain. Independently verify those before authorizing genesis. Do not start any permanent node with an unsigned or candidate genesis.

## Co-hosted non-voting roles

Keep the existing primary node installer for the validator. Named instances can be sentries or RPC nodes only; each has its own Unix user, home, config directory, port slot, firewall table and systemd units. For example:
```bash
sudo python3 deploy/node/node.py --instance sentry-1 --slot 1 prepare --role sentry --moniker yf-sentry-1 --binary /path/to/evmd --binary-sha "$BINARY_SHA"
```
Repeat with the exact same instance/slot on install --prepared. Slot 1 uses P2P 26756, consensus RPC 26757, EVM HTTP 8645, EVM WS 8646; slot 2 adds 200 instead of 100. Review port conflicts, source IP allowlists, private peers, firewall and reverse proxy before enabling services. Use only distinct roles on co-hosted machines; do not claim co-hosted processes constitute independent failure domains. Never expose validator RPC. The existing default paths and service names are unchanged.

Named instances and genesis assembly are source changes requiring local verification; no provisioning, genesis start or fee changes.

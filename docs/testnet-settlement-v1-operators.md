# Testnet-2 native USDC settlement upgrade v1

**Staging only. This release does not authorize activation or replacement of an active binary.**

- Chain: `yokefellow-testnet-2` (EVM ID 9653002).
- Upgrade: `yokefellow-testnet-usdc-settlement-v1`.
- Genesis SHA-256: `59704af44b8d33eb2ae6aeddde91282dc4ea78cc8f8e2be0ceb8ea5e507764fd`.
- Required previously applied plan: `yokefellow-validator-maintenance-v1`.
- Required prior maintenance binary SHA-256: `9dec9655be3ecb7c39c9ad261a38123b70d4ed093783d13bdadaad1d0ef5967e`.
- Settlement Linux AMD64 binary SHA-256: `5ebf97ec2564ae703cafcda6d6188feb059c4bb7555142ecc11ce4c64c3ada8f`.
- Verified source: `51095c2bf5fad18a1aadb2dc995c466a66de3666`.
- [Successful native and 14-validator sequential upgrade test](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/52382840907).

## What passed

The exact RC.3 executable, the exact published maintenance executable, and this candidate progressed through two separately approved software-upgrade heights on 14 disposable validators. The same databases, block-one hash, YES supply and active voting power were preserved. Maintenance and recovery were exercised after the settlement cutover. Native tests accepted the precise testnet USDC route, rejected wrong source/trace/metadata aliases, and initialized the checksummed public 18-validator genesis. Mainnet's source and settlement requirements remain unchanged. Live asset registration and actual native marketplace trading are not yet verified; the testnet-only upgrade enables that next governance action without minting assets.

## Stage, but leave your current service running

```bash
mkdir -p "$HOME/yokefellow-settlement-v1"
cd "$HOME/yokefellow-settlement-v1"
curl -fLO https://github.com/Jhinjuju-Yokefellow/YokefellowChain/releases/download/v1.0.0-testnet.settlement.1/yokefellow-testnet-settlement-v1-linux-amd64.tar.gz
curl -fLO https://github.com/Jhinjuju-Yokefellow/YokefellowChain/releases/download/v1.0.0-testnet.settlement.1/SHA256SUMS
sha256sum -c SHA256SUMS && tar -xzf yokefellow-testnet-settlement-v1-linux-amd64.tar.gz
cd yokefellow-testnet-settlement-v1-linux-amd64
printf '%s  evmd\n' 5ebf97ec2564ae703cafcda6d6188feb059c4bb7555142ecc11ce4c64c3ada8f | sha256sum -c -
```

Keep the first maintenance upgrade schedule unchanged. Do not run the settlement binary early or skip maintenance. The SDK keeps one pending upgrade plan; only schedule settlement after maintenance has committed. After staging, report moniker, verified checksum and readiness. No genesis, peers, keys, validator-signing state or database files should be reset.

## Coordinated activation (later, after the maintenance upgrade)

1. Confirm maintenance was applied using `evmd query upgrade applied yokefellow-validator-maintenance-v1 --node tcp://127.0.0.1:<your-rpc-port>`. Review and vote on the separately announced settlement proposal.
2. Keep running the maintenance binary until the settlement proposal passes, its exact height is reached, and the old executable produces the matching `data/upgrade-info.json` marker. Do not switch at a wall-clock estimate.
3. Stop the original service and confirm it is stopped before changing its executable. Retain original databases, signing state, config, keys and prior executables. Never start a duplicate signer. The official node installer accepts the exact approved name, height, absolute staged path and hash:

```bash
# Replace HEIGHT and STAGED with the actual approved height and staged path.
# Default installation only; use the existing instance and slot for named services.
sudo systemctl stop yokefellow-node.service
sudo cat /var/lib/yokefellow/node/data/upgrade-info.json
sudo python3 /usr/local/lib/yokefellow/node.py upgrade \
  --name yokefellow-testnet-usdc-settlement-v1 --height "$HEIGHT" \
  --binary "$STAGED" \
  --binary-sha 5ebf97ec2564ae703cafcda6d6188feb059c4bb7555142ecc11ce4c64c3ada8f
sudo systemctl start yokefellow-node.service
```

For named installations use `node.py --instance "$INSTANCE" --slot "$SLOT" upgrade ...` and service `yokefellow-node-$INSTANCE.service`. The original marker is under `/var/lib/yokefellow-instances/$INSTANCE/node/data/upgrade-info.json`. Supervisors not using the installer must switch precisely the executable after verifying the same marker and checksum. Never use unsafe-skip-upgrades or restore stale validator state. If anything fails, preserve the original files and logs and contact the coordinator.

4. Verify both applied upgrades, finalized block/app hash, original genesis and active consensus power with independent nodes. Operators joining later must replay both upgrades in order using verified binaries.

## Testnet settlement asset

Source: `injective-888`; exact bank denom `erc20:0x0C382e685bbeeFE5d3d9C29e29E341fEE8E84C5d`; local transfer channel `channel-0`; remote transfer channel `channel-77200`; local connection `connection-0`; local client `07-tendermint-0`; voucher `ibc/2547906198C60129474CC58DEA82084E5B6D39E993D29E345D83925C2B988A7F`. Six decimal places. This is testnet USDC, not real-value USDC.

Live registration remains a separate governance action after activation. The coordinator must verify the live IBC route, active clients, positive voucher supply, reviewed evidence digest and no conflicting registry entry before submitting that proposal. Check the resulting bank metadata, bank-backed ERC20 interface and native YES/USDC market before enabling marketplace testing. Never send real assets on this test route.

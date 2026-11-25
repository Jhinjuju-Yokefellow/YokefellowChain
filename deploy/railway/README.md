# Railway independent full node (fast devnet)

This non-voting node synchronizes from the exact existing public genesis, not a copied validator database. Builds both historical releases from pinned Cosmos EVM and chain sources; the historical spot file is the exact pre-upgrade blob from da84c00976db60f558f7eaa27f34c8d2ca8828e1. At block 96 the supervisor waits for the SDK marker, stops the old release and starts the new release in the same home. Unknown upgrade markers stop it. Cloud rebuilds are source-equivalent, not asserted byte-identical to local executables. No validator enrollment, signing keys from existing nodes, EVM public RPC, or HTTP health endpoint. Only TCP P2P 26656 is exposed by the Railway TCP proxy. One replica, one volume. No auto-deployment from unreviewed pushes.

## Railway
Use Dockerfile deploy/railway/Dockerfile with repository root as context, persistent /data volume, and YF_GENESIS_BASE64 set to base64 (raw or gzip-compressed) of exact public .sandbox/native-fast-devnet/node0/evmd/config/genesis.json. Do not upload any other config files or private keys. No HTTP domain. Create TCP proxy for port 26656. Read NODE_ID from service logs. It is initially disconnected; this is normal.

## Local outbound relay
On the existing WSL machine, start a fresh non-voting relay connected to an existing validator and to the Railway public TCP proxy (not local validator RPC). No inbound router forwarding required. Use existing historical binaries, local ports 38656/38657, and no EVM RPC. Replace CLOUD_PEER with Railway's logged node ID and assigned TCP endpoint.

```bash
cd /mnt/c/Users/spyok/YokefellowChain
BASE="$PWD/.sandbox/native-fast-devnet"
OLD="$PWD/.sandbox/yokefellow-exchange/build/evmd"
NEW="$PWD/.sandbox/yokefellow-upgrade-v1/build/evmd"
LOCAL_ID=$("$NEW" comet show-node-id --home "$BASE/node0/evmd")
CLOUD_PEER='<railway-node-id>@<tcp-proxy-host>:<tcp-proxy-port>'
python3 -u deploy/railway/replay.py --home "$PWD/.sandbox/fast-devnet-relay" \
  --old "$OLD" --new "$NEW" --genesis "$BASE/node0/evmd/config/genesis.json" \
  --peer "$LOCAL_ID@127.0.0.1:37656" --peer "$CLOUD_PEER" \
  --p2p-port 38656 --rpc-port 38657
```

The relay dials both peers outbound; the Railway node can request blocks on the established bidirectional CometBFT connection. Keep the relay running. The cloud node should report nonzero peers, increasing height, marker switch at 96 and voting power zero. Match a fixed finalized height and block/app hash with the local validators using logs and local RPC. If replay fails, preserve volume and logs; do not bypass upgrades or reset signing state. Full synchronization and actual operating costs must be verified before adding a validator. This is a devnet experiment, not a public consensus security claim. Existing validators and their configuration remain unchanged.

## Disposable validator promotion

Set YF_DEVNET_VALIDATOR=1 only on the existing Railway service with its existing volume. The supervisor creates a separate test-keyring operator account and logs VALIDATOR_PUBLIC with only public identifiers. It never logs the mnemonic. Fund exactly 101 existing test YES from the local treasury account; verify the public consensus identity and finalized funding before setting YF_REGISTER_VALIDATOR_ACCOUNT to that exact operator account. This second explicit action permits a one-shot local create-validator transaction after synchronization, a fresh block, a peer, and checks for existing operator or consensus key. A durable attempt record prevents uncertain broadcasts being retried automatically. Initial bond is 100 test YES and commission is 10% (max 20%, daily max change 1%); these are disposable fixtures, not production validator policy. Verify receipt, active voting power, supply and common-height hashes. Do not remove validator mode, replace the volume, clone the keys, or stop a bonded validator without coordinated unbonding/maintenance. This public TCP node uses a single relay and a plaintext test keyring; it is not production-safe validator architecture.

## Atomic YES release (height 3620)

The four-release image retains the prior tUSD engine, spot precompile and upgrade handler from commit `836fe6127e8d08e65fca9cd42e05d89cb014480d` under `history/tusd`, with pinned blob checks. The atomic executable is built from the current unmodified overlay. The replay supervisor accepts the approved atomic marker at exactly 3620 and starts that executable against the existing volume. Pass `--atomic-yes` and the existing `--tusd` binary on the local relay. Do not reinitialize, replace the volume, or remove validator mode. Verify the cloud node reaches the same finalized block and app hashes as the local nodes after the upgrade. Docker compilation and cloud replay require live verification.

# Persistent testnet public infrastructure

Non-voting P2P sentry and optional EVM HTTP RPC full-node roles. The Dockerfile downloads the exact published v1.0.0-testnet.rc.1 archive and verifies the pinned archive digest, inner checksums, manifest and executable. No new consensus binary is built. The default deployment creates a disposable public node ID and **does not listen or start consensus**; no staking wallet or mainnet key is imported. Never use existing mainnet or devnet volumes.

## Cloud service preparation

Use separate single-replica services and dedicated persistent volumes mounted at `/data`. Build with `deploy/testnet-node/Dockerfile` and root directory `deploy/testnet-node`. Use separate failure domains when available. A preparation-only node may use a smaller starting volume, but activation requires at least 10 GiB of actual free disk space; unpruned state and block storage grow continuously. Size and cost are deployment decisions. Never use automatic replica scaling or copied node homes. Public P2P TCP proxy forwards 26656; only the dedicated RPC service also receives an HTTPS domain targeting port 8080. Do not expose raw RPC/API/gRPC, metrics, or WebSocket ports. The public EVM endpoint initially accepts only POST and restricted RPC namespaces, behind request and body limits. Proxy-derived client IPs are not trusted for the limiter; platform proxy source addresses may share a limit. Configure approved cross-origin origins separately if required.

Variables for preparation:

| Name | Sentry | RPC |
| --- | --- | --- |
| YF_ROLE | sentry | rpc |
| YF_MONIKER | yf-testnet-sentry-1 | yf-testnet-rpc-1 |
| YF_START_APPROVED | NO | NO |

Record `PUBLIC_TESTNET_NODE_ID` from the deployment log. Confirm restarts preserve that same ID. No listen or synchronization is expected before approval. No wallet or validator keys are requested or shown.

For activation **only after final genesis approval**: set `YF_GENESIS_URL` (HTTPS URL to exact public signed genesis), `YF_GENESIS_SHA256` (independently approved SHA-256), `YF_PERSISTENT_PEERS` (comma-separated reviewed **public** `nodeID@host:port` peers), `YF_EXTERNAL_ADDRESS` (assigned P2P proxy hostname:port), and on the sentry only, `YF_PRIVATE_PEER_IDS` (protected validator node IDs). Validator(s) must initiate P2P toward the sentry; do not include private validator dial addresses in public peer lists. Set `YF_START_APPROVED=YES` only on coordinated go-ahead; no auto-start with templates or existing wrong-network state. The RPC role has no protected validator IDs. Confirm chain ID, genesis checksum, height and app hashes with independent operators before publishing an RPC endpoint. Verify rate limits, rejected unsafe APIs, TCP connectivity, telemetry, disk trends and recovery by restart. Record actual platform usage. Use reviewed upgrades only; scheduled upgrade markers intentionally halt this pinned image.

## Company validator on its chosen Linux/WSL host

Prepare independently of any cloud service. Run from a writable Linux directory, using the official release. Check the proposed port slot 7 is unused (27356/27357 and matching shifted service ports); choose another free slot if necessary and retain that slot for installation. Do not run this on a host where the existing identity needs to be replaced.

```sh
mkdir -p "$HOME/yokefellow-testnet"
cd "$HOME/yokefellow-testnet"
curl -fL -o yokefellow-testnet-candidate-linux-amd64.tar.gz \
  https://github.com/Jhinjuju-Yokefellow/YokefellowChain/releases/download/v1.0.0-testnet.rc.1/yokefellow-testnet-candidate-linux-amd64.tar.gz
echo '9aa4aa8ad6aedadf1f1ce3b3ec5c3aa77baf25d9a93a5bcee04cefc9d7866ef3  yokefellow-testnet-candidate-linux-amd64.tar.gz' | sha256sum -c - || exit 1
tar -xzf yokefellow-testnet-candidate-linux-amd64.tar.gz
cd yokefellow-testnet-candidate-linux-amd64
sha256sum -c SHA256SUMS || exit 1
BINARY_SHA=$(python3 -c 'import json; print(json.load(open("manifest.json"))["binary_sha256"])')
sudo python3 deploy/node/node.py --instance testnet-company --slot 7 prepare \
  --network testnet --role validator --moniker yf-company-validator \
  --binary "$PWD/evmd" --binary-sha "$BINARY_SHA"
sudo cat /etc/yokefellow/instances/testnet-company/prepared.json
```

The prepared JSON contains only the public node ID, consensus public key and release identity. Preserve the dedicated signer home; never send or copy private node/consensus keys. Independently create a disposable file-keyring or hardware-supported testnet operator wallet on the operator-controlled wallet machine; record only its public address. Company validator enrollment is separate from external founding participation awards. Final genesis assembly uses `docs/testnet-launch.md` and the release's assembler. Use reviewed outbound-only sentry connections if required by WSL/NAT; two independent sentries are the preferred architecture. Do not start consensus until all approved genesis checks, firewall settings, peers and quorum/readiness gates are verified.

## Validation coverage

The image runs offline guards for pinned manifest, role and volume isolation, signed testnet genesis, profile/gas metadata, non-voting keys, peers, storage and upgrade markers. Local unit tests do not prove Railway image deployment, P2P reachability, validator signing or synchronization. Actual launch remains gated on the final jointly approved genesis.

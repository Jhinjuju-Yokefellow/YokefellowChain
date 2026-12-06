# Permanent mainnet preparation

Selected EVM chain ID: **9653**. Working Cosmos identity: `yokefellow-1` (confirm before finalizing genesis). This is not another devnet. No fee, emission, or contract policy changes are included.

## Before provisioning

The initial inventory in `chain/mainnet/profile.json` is four Yokefellow-operated validators, two sentries, one public RPC. It is an initial topology, not a fixed protocol rule. Confirm host/provider and storage costs before purchasing. Separate voting nodes by failure domain. Do not advertise validator addresses publicly.

## Build once (no chain starts)

```bash
bash scripts/bootstrap-upstream.sh
python3 scripts/mainnet_prepare.py
cd .sandbox/yokefellow-mainnet
make build
sha256sum build/evmd
```

The source preparation reuses the existing pinned chain and changes the EVM default in the isolated production worktree. It does not create genesis, run tests remotely, or claim release approval. Review binary identity and provenance before copying to hosts. Do not run the upstream testnet generator for production.

## Prepare each permanent host

Install Ubuntu/systemd and prerequisites from deploy/node/README.md. Copy the reviewed binary and deployment scripts to the final host. Verify the binary hash through a separately trusted release channel.

```bash
sudo python3 deploy/node/node.py prepare --role validator --moniker yf-validator-1 --binary /tmp/evmd --binary-sha "$BINARY_SHA"
```

Repeat on the other hosts, choosing their role and moniker from the inventory. The command generates keys locally, prints public enrollment information and does not install/start a service. The public enrollment file is saved at `/etc/yokefellow/prepared.json`; copy only that file for the inventory or website application. Keep the prepared directory on that exact host. Do not upload private keys, mnemonic, signer state or full config directory. Do not run the provisional genesis. Operators' staking wallet accounts are separately generated/controlled; do not treat a consensus key as a staking account.

## Final installation (after genesis approval)

Use the existing node installer with `--prepared --chain-id yokefellow-1 --evm-chain-id 9653`, the identical approved genesis hash, binary hash, moniker, reviewed minimum gas price and actual peer list. It reuses the prepared node identity and refuses a home with consensus history. Each validator needs two sentry endpoints and their actual source IPs; each sentry needs the relevant private validator IDs. Apply the existing reviewed host/cloud firewall and configure RPC TLS before starting any service.

Final genesis generation with real staking accounts, signed genesis transactions, approved allocations and authorities remains a separate implementation step. No tUSD in mainnet; USDC must enter through the reviewed external asset integration after chain startup. No service is started during this preparation.

## Ongoing operators

Website enrollment is for joining the permanent running chain, not a special launch-only application. Existing installer and validator-file commands can be used after the final release is published, with the normal staking transaction submitted by the operator. Never request private keys or recovery phrases.

## Work still required

Production genesis assembly and validation; signed release; stablecoin/IBC setup; Network/API chain identity and quote configuration; persistent indexers/Neon; website mainnet configuration; independent-host verification. Do not publish an executable as the official release until reviewed. No GitHub Actions run is needed to prepare this source.

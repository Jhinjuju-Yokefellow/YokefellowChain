# Independent Hermes rehearsal

## Status and boundary

The in-memory IBC, governance, market and timeout tests passed in [run 48464152076](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/48464152076). This next test is a new, unverified acceptance gate. It uses a prepared Yokefellow binary and a separate pinned upstream Cosmos EVM binary, independent single-validator processes, separate databases, loopback RPC/gRPC and distinct yoke/cosmos address prefixes. Both use disposable chain IDs. The counterparty is not Injective software. The fixture asset rehearsalusd is unbacked, not USDC. No production genesis or live endpoints are used.

Hermes 1.13.2 is a pinned compatibility candidate, not a certified production version. Its documented support is SDK 0.53 / IBC-Go 10.x, while our pinned chain has SDK 0.54.3, IBC-Go 11.1.0 and CometBFT 0.39.3. The documented 0.37 RPC compatibility mode is tested experimentally; do not treat it as official 0.39 support. Do not bypass light-client verification, downgrade the chain or change consensus code merely to make this test pass. If it fails, identify the precise incompatibility and evaluate a reviewed relayer version or alternative.

## Run

Actions → Independent Hermes rehearsal → Run workflow → main. One standard public Ubuntu runner, no automatic runs, no artifacts, 60-minute hard limit. A fresh checkout is required. The workflow installs the documented pinned release archive from the official Hermes GitHub release and logs its SHA-256 (not an independently authenticated checksum); it is for disposable testing only.

Local WSL Ubuntu alternative, with Go 1.26.10, Python 3.11+, git, curl, protobuf-compiler and a reviewed Hermes 1.13.2 binary available:

```bash
bash scripts/bootstrap-upstream.sh
python3 scripts/mainnet_prepare.py
mkdir -p .sandbox/hermes-tools
ROOT="$PWD"
(cd .sandbox/cosmos-evm/evmd && go build -o "$ROOT/.sandbox/hermes-tools/counterparty" ./cmd/evmd)
(cd .sandbox/yokefellow-mainnet/evmd && go build -o "$ROOT/.sandbox/hermes-tools/yokefellow" ./cmd/evmd)
python3 rehearsal/hermes/rehearse.py .sandbox/hermes-tools/yokefellow .sandbox/hermes-tools/counterparty "$(command -v hermes)"
```

The script refuses occupied RPC/P2P/gRPC ports, uses an isolated temporary HOME, starts only its own processes and shuts them down on exit. The generated test validator transaction accounts double as relayer signers solely for this rehearsal; validator consensus keys are not imported. Production must have separate dedicated accounts. The temporary home contains disposable keys and is deleted after normal completion or handled failure. Never copy it into production. Logs are tailed on failure; no private key artifacts are uploaded.

Acceptance stages: node finality and address prefixes, Hermes config validation, signer derivation, health checks, real client/connection/channel handshake, cross-prefix voucher transfer, restart/backlog clearing, return transfer, proof-based timeout refund and exact fixture account balances. The existing in-memory workflow remains the stronger test of governance, market settlement, fees, escrow and supply invariants. This separate-process test does not exercise production governance, production monetary policy, real USDC or actual Injective connectivity.

## Before mainnet

- Verify a mutually compatible, reviewed Hermes release; authenticate release checksum or build from reviewed source. Preserve the exact version and acceptance logs.
- Rehearse against actual Injective testnet using test funds and dedicated test accounts. Do not relax the mainnet injective-1 USDC registration guard.
- Independently review public RPC/gRPC availability, historical proof availability, transaction indexing, time synchronization, peer health and chain IDs.
- Prepare two dedicated low-balance relayer signing accounts (Yokefellow and Injective), separate from validator consensus, treasury and exchange authority keys. Fund them only after explicit approval.
- Select a reviewed gas price for each chain, verify unbonding/trusting periods, and configure restricted ICS-20 channel allowlists after real channel discovery.
- Configure a service supervisor with restart on failure and private metrics endpoints. Alert on stalled blocks, unhealthy clients, low relayer gas balances, unresolved packets, broadcast errors, or approaching client expiry. Verify alert thresholds against actual chain behavior.
- Establish backup RPC endpoints and a documented failover procedure; do not run two uncoordinated relayers sharing the same signer sequence.

## After mainnet genesis

1. Confirm signed genesis and chain identity, independent finality, native YES supply and public RPC/gRPC health. Never use rehearsal keys.
2. Confirm both chains and the issuer-backed Injective asset denomination from independent official sources.
3. Review existing clients and connections; create a single direct unordered ICS-20 channel only if a suitable path does not already exist. Record both channel IDs, connection IDs, client IDs, chain IDs and counterparty evidence. Do not assume channel-0 in production.
4. Restrict Hermes to that path. Verify both client states, trusting periods, channel state, packet handling and relayer signer balances.
5. Transfer the smallest approved real USDC amount, verify source escrow, receiving voucher denom, issuer provenance and return transfer. Record transaction evidence.
6. Submit the existing typed governance registration proposal for the exact observed direct trace, canonical source denomination and evidence digest. Only after passage verify six decimals, native-backed ERC20 interface, and supply.
7. Activate the canonical YES/USDC market with the authorized account. Verify precision, fees and custody. Keep trading disabled until the relevant acceptance gates are signed off.
8. Keep Hermes healthy. Restart after outages, query pending packets and clear only the verified path. A client that has expired or frozen requires a reviewed recovery procedure; never blindly reset a light client or create duplicate market assets.

References: https://hermes.informal.systems/quick-start/installation.html ; https://hermes.informal.systems/advanced/features.html ; https://hermes.informal.systems/documentation/configuration/comet-compat-mode.html ; https://hermes.informal.systems/documentation/commands/relaying/clear.html

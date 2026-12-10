# Founding validator onboarding package

**Gentx collection target: December 16, 2026.** Pre-genesis. This is a coordination package, not a signed allocation agreement or authorization to launch. No launch date or final release digest is set.

Public coordination: https://discord.gg/c8RstemEF or existing correspondence with Yokefellow. Do not post sensitive operational network details in public channels. The official chain source is https://github.com/Jhinjuju-Yokefellow/YokefellowChain.

## 1. Confirm participation and terms

Reply with your operator organization, preferred contact, region/failure domain, existing Cosmos validator experience, availability for the December 16 collection target, proposed hardware/sentry arrangement, and any operating-cost requirements. Confirm who independently controls the consensus signer and staking wallet. A slot is assigned after agreement; four equal initial bonds are required by the current assembler. Proposed slots: Yokefellow (1), independent operators (2–4). StakerHouse has expressed interest; no external signed gentx is asserted.

The following is a **proposal**, based on the earlier preparation amounts, not an offer or approved transfer.

| Per validator | Proposed |
| --- | ---: |
| Self-bond | 1,000 YES |
| Liquid operating balance | 10 YES |
| Minimum self-delegation | 1 YES |
| Initial commission | 10% |
| Maximum commission | 20% |
| Maximum daily commission change | 1 percentage point |
| Initial share of voting power | 25% |

Four validators at 1,010 YES each plus 100 YES for treasury operations and 100 YES for a distinct exchange authority would create 4,240 YES at genesis. These would be direct funded genesis balances, not treasury delegation. Allocation ownership, funding method, any transfer restrictions, commission and operating-cost arrangements require separate explicit approval. No guaranteed fiat value, income or reimbursement. If an operator proposes different terms, settle them before generating the unsigned template.

All genesis balances count against the first-year treasury allocation (62,577,465.270806572493660265 YES). The proposed 4,240 YES credit leaves 62,573,225.270806572493660265 YES of that tranche to be issued later, before any other allocation adjustments. The protocol reserve and native fee split are unchanged: 5% of annual issuance reserved network-wide for validator distribution and 80% of collected native fees to staking distribution. Actual rewards depend on stake, commission and protocol distribution. See [proposed machine-readable terms](../chain/mainnet/founding-terms.proposed.json) and [current monetary policy](founding-validators.md).

## 2. Candidate binary and node preparation

For the latest reviewed build evidence, see the [IBC-capable candidate](mainnet-candidate-ibc-2026-12-09.md). Obtain final release approval before preparing a permanent node.

The [mainnet candidate build workflow](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/workflows/mainnet-candidate.yml) builds Linux amd64 evmd from the exact source revision and pinned Cosmos EVM upstream. It publishes a candidate archive with SHA-256 sums, manifest, source commit and installer. It is not a final release or independent security audit. Obtain the exact approved candidate run URL and fingerprints from the coordinator over an authenticated channel. Check the workflow result, archive digest and then the included binary digest. GitHub Actions artifact downloads may require sign-in. Do not rely on a hash copied from the same untrusted download source alone.

```bash
# Extract the GitHub Actions artifact ZIP first. Verify the archive before extracting.
sha256sum -c SHA256SUMS
tar -xzf yokefellow-mainnet-linux-amd64.tar.gz
cd yokefellow-mainnet-linux-amd64
sha256sum -c SHA256SUMS
./evmd version --long
```

Use Ubuntu 24.04 or compatible Linux with systemd, Python 3.11+, SSD, reliable connectivity and protected sentries. The candidate is amd64; other architectures require a reviewed build. Read [Linux node operations](../deploy/node/README.md). Prepare only on the intended validator host after slot and binary approval. Install needed system packages according to the guide. The command does not start consensus:

```bash
# Set MONIKER to the assigned yf-validator-1 through yf-validator-4.
# Set BINARY_SHA from the independently confirmed binary digest.
sudo python3 deploy/node/node.py prepare --role validator \
  --moniker "$MONIKER" --binary "$(pwd)/evmd" --binary-sha "$BINARY_SHA"
sudo cat /etc/yokefellow/prepared.json
```

Send only the public enrollment JSON to the coordinator. Its consensus_public_key.value is the base64 public key, not a private key. Separately create or select a secure staking wallet on an operator-controlled signer machine; never use the validator's consensus key as a wallet. Report its public EVM 0x address (required by the assembler), equivalent yoke account address and yokevaloper address. The coordinator checks equivalence. Provide the public sentry endpoints through the restricted coordination channel. Do not transmit a validator's private IP, mnemonic, keyring, node key, consensus private key or signing state.

If you already have a prepared identity, preserve it. Do not rerun prepare or replace its binary hash record just to match a new candidate. Coordinate a reviewed binary transition without regenerating or copying live signing keys.

## 3. Gentx collection

The coordinator fills the [genesis-input schema](../chain/mainnet/genesis-input.example.json) only after all four public identities and allocations are agreed. The assembler needs exactly four fixed monikers, distinct consensus keys, distinct operator addresses, equal atomic self-bonds, separate treasury and exchange authority, an explicit UTC genesis time and funded balances. The coordinator provides the exact unsigned genesis, its SHA-256 and the approved public spec; independently review your own allocation, total supply, chain ID, all four bonds and authority addresses.

Use the approved evmd binary on the **separate staking signer machine**. Initialize a new dedicated signer-only home with `evmd init gentx-signer --chain-id yokefellow-1 --home "$SIGNER_HOME"` if needed. Never run this home as a node. Use your own secure keyring (file or OS backend, or supported offline/hardware signing) and your approved wallet; do not reuse disposable test credentials. Copy the approved unsigned genesis into its config/genesis.json after verifying the digest. Keep it separate from the validator home. Confirm your key name and public addresses before signing.

Example below uses the **proposed** amounts; substitute only the final agreed values. Set MONIKER, NODE_ID, CONSENSUS_PUBKEY (the public key from prepared.json), KEY_NAME, SIGNER_HOME and the reviewed absolute path to evmd. The memo is not a peer-discovery mechanism: use the agreed non-routable documentation IP 192.0.2.1, unless the coordinator supplies a reviewed alternative. Actual peers are distributed separately to protect validator endpoints.

```bash
PUBKEY=$(python3 -c 'import json,sys; print(json.dumps({"@type":"/cosmos.crypto.ed25519.PubKey","key":sys.argv[1]}))' "$CONSENSUS_PUBKEY")
"$EVMD" genesis gentx "$KEY_NAME" 1000000000000000000000yoke \
  --home "$SIGNER_HOME" --keyring-backend file --chain-id yokefellow-1 \
  --moniker "$MONIKER" --node-id "$NODE_ID" --pubkey "$PUBKEY" \
  --ip 192.0.2.1 --p2p-port 26656 \
  --commission-rate 0.10 --commission-max-rate 0.20 \
  --commission-max-change-rate 0.01 --min-self-delegation 1000000000000000000 \
  --output-document "$PWD/gentx-$MONIKER.json"
sha256sum "gentx-$MONIKER.json"
```

Choose the actual secure keyring backend used by your wallet. The upstream gentx CLI supports explicit node ID and consensus public key; the candidate workflow exercises this path with disposable keys. Never run the example with an unapproved template or amounts. This is offline signing, not broadcasting. Submit only the signed public gentx JSON, its SHA-256, assigned moniker, and the unsigned-template SHA-256 to the coordinator by December 16. Do not post keyring output or recovery material. No one should ask for your private keys.

## 4. Coordinator assembly and launch

Suggested sequence: December 9–11 agree operators/terms; December 12–13 collect public identities; December 14 distribute the agreed template; December 15 sign; December 16 collect four gentxs, assemble and independently check. Exact cutoff time and genesis UTC time remain to be agreed. The collection target is not a promise of mainnet start.

Use the reviewed coordinator-only spec and empty public template, following [mainnet release](mainnet-release.md). The assembler validates matching bonds, keys, monikers, commission and funded accounts, and calls validate-genesis. Verify gentx signature acceptance separately in a disconnected rehearsal using the exact candidate binary, approved genesis and temporary *fresh test identities* as appropriate; never copy live validator private keys. Module validation alone does not prove InitChain acceptance. Each operator independently verifies the final genesis and candidate binary digest. Confirm final release approval, actual independent voting power, protected peer connectivity, monitoring, signing custody, backups and incident coordination. Install with --prepared per the operator guide. Do not start any service until the explicit coordinated go/no-go. No quote asset, stablecoin market, financial activation or treasury sale is authorized by this package.

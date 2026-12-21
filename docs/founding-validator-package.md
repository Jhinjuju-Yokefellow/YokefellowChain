# Founding validator onboarding package

**RC4 transition candidate — final rehearsal and mainnet launch dates pending.** Founding enrollment and signing must finish before the launch window. This is a coordination package, not a signed allocation agreement or authorization to launch. Final UTC time and release digest remain unset.

Public coordination: https://discord.gg/ykr5cbcfej or email jhinjuju@yokefellow.io. Do not post sensitive operational network details in public channels. The official chain source is https://github.com/Jhinjuju-Yokefellow/YokefellowChain.

## 1. Confirm participation and terms

Read the [founding independence program](founding-independence-program.md). Existing founding operator enrollments are retained; do not reapply. The current roster is closed to new founding applications. Wallet verification takes place during technical enrollment. Disclose organization, control and affiliations, public validator references, hosting/failure domain, independent signing, shared funding and availability. Approval requires independent verification, agreed terms and a readiness rehearsal.

The new plan targets up to 19 independent supported operators plus one separately owned Yokefellow validator with a 750,000 YES self-bond, excluded from the buyout. Standard stake-weighted consensus, top 100 eligible validators, no reserved seats. Proposed per operator: 1 YES self-bond, 749,999 YES separate treasury delegation, 10 YES liquid operating balance. Proposed commission 10% initial, 20% maximum, 1 percentage point daily change; 1 YES minimum self-delegation. Net program-delegation rewards after commission are split 50/50 into operator compensation and operator-owned replacement stake. Matching treasury principal may only be released after successful replacement bonding. The production candidate implements automatic reward settlement and voluntary replacement; the keeper-level and signed transaction regression fixtures passed. Independent rehearsal and final release approval are separate gates. All capital comes from the first-year treasury share; no additional issuance.

The assembler requires `treasury_delegation_buyout_v3` and the fixed protocol module account declared in the genesis-input schema. This account has no wallet signer or mint/burn privileges. The signed self-bonds and the protocol's InitChain funding hook establish 750,000 YES total bonded per founding validator. The maximum twenty-validator configuration has 15,000,400 YES total genesis supply and 15,000,000 YES bonded. RC4 verification must pass offline InitChain and settlement tests. The actual agreed genesis and independent quorum still require verification. All 19 enrolled independent operators are intended for both testnet and mainnet genesis; no second cohort or selection of 11. Existing operators may stop the testnet after the rehearsal and reuse their hosts with fresh mainnet-only signing identity, wallet, state, genesis and binary. No ongoing dual-network obligation.

RC4 candidate native governance: protocol-owned `yokefellow_founding` delegations retain full consensus and reward weight but are excluded from governance votes (including inherited votes) and quorum. All other eligible bonded YES, including the company's own stake, operator-owned replacement stake and ordinary public delegations, follows standard Cosmos voting and delegation override rules. With four independent operators and one company validator at genesis, the company has 20% of consensus power and approximately 99.9995% of eligible governance weight; with nineteen, 5% and approximately 99.9975%, respectively. This is initial governance concentration, not a permanent veto or voting multiplier. Governance power changes as eligible ownership and bonds change. Software upgrades remain governance-controlled; these rules do not make economic policy immutable. Independent rehearsal and permanent release approval are pending.

## 2. Candidate binary and node preparation

For historical RC3 build evidence only, see the [RC3 offline verification](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/49672449314). Obtain final release approval before preparing a permanent node.

RC4 must be built and verified before distributing the replacement archive and checksums through the coordinator. RC3 is historical and has different genesis limits and stake. Do not use RC3 for the revised genesis. Use only the RC4 package after release approval.
```bash
# Save the approved RC4 archive and SHA256SUMS in the same directory.
sha256sum -c SHA256SUMS
tar -xzf yokefellow-mainnet-linux-amd64.tar.gz
cd yokefellow-mainnet-linux-amd64
sha256sum -c SHA256SUMS
./evmd version --long
```

Use Ubuntu 24.04 or compatible Linux with systemd, Python 3.11+, SSD, reliable connectivity and reviewed secure networking. Two trusted sentries across independent failure domains are strongly recommended, not mandatory. Shared sentries or a reviewed alternative are acceptable; public RPC is optional. The candidate is amd64; other architectures require a reviewed build. Read [Linux node operations](../deploy/node/README.md). For rehearsal, prepare on isolated disposable hosts with new identities after coordination. Permanent preparation requires separate approval. Install needed system packages according to the guide. The command does not start consensus:

```bash
# Set MONIKER to the assigned unique operator moniker.
# Set BINARY_SHA from the independently confirmed binary digest.
sudo python3 deploy/node/node.py prepare --role validator \
  --moniker "$MONIKER" --binary "$(pwd)/evmd" --binary-sha "$BINARY_SHA"
sudo cat /etc/yokefellow/prepared.json
```

Send only the public enrollment JSON to the coordinator. Its consensus_public_key.value is the base64 public key, not a private key. Separately create or select a secure staking wallet on an operator-controlled signer machine; never use the validator's consensus key as a wallet. Report its public EVM 0x address (required by the assembler), equivalent yoke account address and yokevaloper address. The coordinator checks equivalence. Provide the proposed secure peer configuration through the restricted coordination channel. Do not transmit a validator's private IP, mnemonic, keyring, node key, consensus private key or signing state.

If you already have a prepared identity, preserve it. Do not rerun prepare or replace its binary hash record just to match a new candidate. Coordinate a reviewed binary transition without regenerating or copying live signing keys.

## 3. Gentx collection

The coordinator fills the [genesis-input schema](../chain/mainnet/genesis-input.example.json) only after all approved public identities and allocations are agreed. The assembler accepts 4–19 explicitly approved independent operators plus one company validator, unique monikers, distinct keys and wallets, 1 YES independent self-bonds and a 750,000 YES company self-bond, the fixed protocol funding module account, separate treasury/exchange authority, explicit UTC genesis time and funded balances. The actual launch set depends on verified independent quorum. Review your allocation, total supply, chain ID, self-bond and the public InitChain funding plan. Submit enrollment details and signed gentx through https://yokefellow.io/validators/onboarding using the coordinator-issued invitation; do not publish the invitation code.

Use the approved evmd binary on the **separate staking signer machine**. For the isolated rehearsal use fresh disposable identities and an isolated rehearsal template; do not create permanent gentxs until the permanent binary and specification are approved. Initialize a new dedicated signer-only home with `evmd init gentx-signer --chain-id yokefellow-1 --home "$SIGNER_HOME"` if needed. Never run this home as a node. Use your own secure keyring (file or OS backend, or supported offline/hardware signing) and your approved wallet; do not reuse disposable test credentials. Copy the approved unsigned genesis into its config/genesis.json after verifying the digest. Keep it separate from the validator home. Confirm your key name and public addresses before signing.

Example below uses the proposed initial self-bond and remaining terms; use only the final agreed specification. Set MONIKER, NODE_ID, CONSENSUS_PUBKEY (the public key from prepared.json), KEY_NAME, SIGNER_HOME and the reviewed absolute path to evmd. The memo is not a peer-discovery mechanism: use the agreed non-routable documentation IP 192.0.2.1, unless the coordinator supplies a reviewed alternative. Actual peers are distributed separately to protect validator endpoints.

```bash
PUBKEY=$(python3 -c 'import json,sys; print(json.dumps({"@type":"/cosmos.crypto.ed25519.PubKey","key":sys.argv[1]}))' "$CONSENSUS_PUBKEY")
"$EVMD" genesis gentx "$KEY_NAME" 1000000000000000000yoke \
  --home "$SIGNER_HOME" --keyring-backend file --chain-id yokefellow-1 \
  --moniker "$MONIKER" --node-id "$NODE_ID" --pubkey "$PUBKEY" \
  --ip 192.0.2.1 --p2p-port 26656 \
  --commission-rate 0.10 --commission-max-rate 0.20 \
  --commission-max-change-rate 0.01 --min-self-delegation 1000000000000000000 \
  --output-document "$PWD/gentx-$MONIKER.json"
sha256sum "gentx-$MONIKER.json"
```

Choose the actual secure keyring backend used by your wallet. The upstream gentx CLI supports explicit node ID and consensus public key; the candidate workflow exercises this path with disposable keys. Never run the example with an unapproved template or amounts. This is offline signing, not broadcasting. Submit only the signed public gentx JSON, its SHA-256, assigned moniker, and the unsigned-template SHA-256 to the coordinator before the agreed UTC collection deadline. Do not post keyring output or recovery material. No one should ask for your private keys.

## 4. Coordinator assembly and launch

The proposed rehearsal and genesis dates are tentative. Collect and verify independent applications, approve allocations and custody, agree the exact UTC cutoff and genesis time, generate fresh gentxs and rehearse fully funded initialization before go/no-go. Do not launch just to meet the date.

Use the reviewed coordinator-only spec and empty public template, following [mainnet release](mainnet-release.md). The assembler validates matching initial self-bonds, keys, monikers, commission, funded accounts and separate delegation reserve, and calls validate-genesis. Verify gentx signature acceptance separately in a disconnected rehearsal using the exact candidate binary, approved genesis and temporary *fresh test identities* as appropriate; never copy live validator private keys. Module validation alone does not prove InitChain acceptance. Each operator independently verifies the final genesis and candidate binary digest. Confirm final release approval, actual independent voting power, protected peer connectivity, monitoring, signing custody, backups and incident coordination. Install with --prepared per the operator guide. Do not start any service until the explicit coordinated go/no-go. No quote asset, stablecoin market, financial activation or treasury sale is authorized by this package.

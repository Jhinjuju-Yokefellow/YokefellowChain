# Yokefellow testnet candidate

This is an independently identified, persistent technical test network candidate. No launch is authorized by this file. Mainnet RC4 is a distinct binary from this testnet candidate. Wait for verified RC.3 build checksums, the approved public roster and final testnet genesis before installing. The replacement rehearsal admits all 19 enrolled independent operators at genesis, with the separately planned company validator (20 total). The mainnet candidate admits the same 19 operators plus its company validator. Testnet assets create no mainnet entitlement. Existing enrollment records remain valid; RC.1 chain-specific preparations and gentxs do not authorize this new chain. Operators confirm readiness and use a dedicated testnet instance. A never-started installer preparation can be upgraded in place; never delete, reset or copy existing signing state.

| | Testnet | Mainnet candidate |
| --- | --- | --- |
| Cosmos identity | yokefellow-testnet-2 | yokefellow-1 |
| EVM identity | 9653002 | 9653 |
| Native atomic denom | yoke (18 decimals) | yoke (18 decimals) |
| Asset | test-only YES (TYES metadata) | YES |
| Gas floor candidate | 100,000,000,000 yoke/gas (100 Gwei) | same, subject to live benchmark |
| Gas fee routing | 60% validators/delegators; 20% infrastructure; 20% treasury | same |
| EIP-1559 base fee | disabled | disabled |

The global minimum is enforced through the fee-market genesis parameter, not just a validator's local mempool settings. The installer requires the matching local price. The existing native issuance and founding independence mechanisms are exercised with disposable assets only. There is no exchange, redemption, bridge or state migration from testnet to mainnet. Do not connect production IBC channels, use real USDC or reuse any mainnet signer, node key, wallet or state. The replacement EVM identity 9653002 is a candidate; verify registry availability and conflicts before final genesis.

## Node enrollment and transition

1. Use the separately checksummed testnet build and a dedicated testnet instance. For Linux use an unused port slot (example 8):
   ```sh
   sudo python3 deploy/node/node.py --instance testnet-validator-2 --slot 8 prepare --network testnet --role validator --moniker YOUR-MONIKER --binary ./evmd --binary-sha APPROVED_SHA256
   ```
   The program prints only public identity. Create a separate testnet wallet using your normal secure custody procedure. Provide its public address, node ID and consensus public key privately to the coordinator. Never supply a signing key.
   **RC.3 preparation compatibility update (installer only):** The verified RC.3 archive and binary remain unchanged. The revised installer in this source commit provides the following command for an existing *never-started* installer-prepared testnet instance, using the original instance name and slot and the verified RC.3 binary/checksum:
   ```sh
   sudo python3 deploy/node/node.py --instance YOUR-EXISTING-INSTANCE --slot YOUR-EXISTING-SLOT reprepare-testnet --binary ./evmd --binary-sha APPROVED_SHA256 --confirm-unused
   ```
   Run the updated installer from the extracted RC.3 package's deploy/node directory arrangement, replacing only node.py with the checksum-verified compatibility version supplied by the coordinator. Confirm the original keys are testnet-only, have never signed consensus, are not running or copied to another signer, and are still in the original prepared home. The command rejects installed homes, nonzero or signed validator state, extra data, unexpected network IDs and changed public identity. It replaces only the placeholder genesis, EVM configuration and preparation metadata; node key, consensus key, wallet and sign state are untouched. If refused, do not reset or bypass checks; prepare a fresh dedicated testnet node (the existing testnet-only wallet can still be retained when safe). Submit or confirm the public identity for the replacement genesis using the private coordinator link. Keep the old gentx separate; it cannot be used for the new genesis. No private keys or recovery phrases are submitted. Do not start consensus.
2. The coordinator assembles the unsigned template using `scripts/mainnet_genesis.py template --network testnet` with the approved testnet spec and empty testnet init template. Operators independently verify its hash and use only that template in their testnet signer home. Sign a gentx with chain ID `yokefellow-testnet-2`, gas limit 2,000,000 and fee 200,000,000,000,000,000yoke (0.2 test YES); the fee is debited from the 10 YES operating allocation, not the supported delegations. Use the assigned bond/commission and public node identity. Mainnet gentxs must be independently signed on mainnet.
3. Coordinator uses `scripts/mainnet_genesis.py assemble --network testnet` with all reviewed signed testnet gentxs and the matching build. Publish only finalized public genesis, checksums and approved peers. Each operator verifies the archive and genesis independently; cross-check peer IDs and approved networking. With the same instance and slot, use the Linux installer `install --prepared --chain-id yokefellow-testnet-2 --evm-chain-id 9653002 --min-gas-prices 100000000000yoke` plus the assigned role, moniker, binary/genesis paths, hashes and reviewed peer/sentry arguments. Installation does not start consensus.
4. Wait for explicit testnet go-ahead. Coordinate validator uptime, agreement on block and app hashes, healthy peers, fee tests and restart/failover. Keep raw Comet RPC private. Verify testnet RPC returns the expected EVM chain ID and wallets label it a test network.
5. Run for at least eight days to observe the seven-day reward settlement; continue to observe full unbonding and recovery. Test planned node interruptions only when remaining voting power is strictly greater than two thirds; agree the window in advance. Exercise SDK and EVM transactions below, at and above the global fee floor; measure actual gas use for normal transfers, token/NFT operations, pools, order/auction settlement and platform sponsorship. Compare actual fee collector, each fee bucket, vesting release and founding reward settlement. Use test-only keys and treasury assets for admission, voluntary buyout, departure, governance exclusion and service payouts. Keep long-cadence lifecycle tests open until actual maturity; no shortened mainnet parameters.
6. At mainnet readiness, create a **new** mainnet node identity, wallet, home, signer state and gentx under the reviewed mainnet release and final genesis. Allocate and verify new mainnet peers and ports. The designated rehearsal ends before mainnet transition; operators may stop testnet and reuse their existing hosts after test evidence is retained. Running both is strictly optional; no second host is required. The named testnet instance cannot install a mainnet genesis. Never reset or copy signing state. No testnet balance is carried forward. Participation records are reviewed separately by the coordinator; testnet coins themselves have no monetary entitlement.

## Coordinated startup

Use the [coordinated genesis start procedure](coordinated-genesis-launch.md) to prepare the exact final package, publish it at least 24 hours ahead and record the one-hour readiness review. Wait for explicit go-ahead before starting services.

## Release gate

A passing offline build is not a live testnet launch. Verify independent validators and network capacity, custody, public and private connectivity, genesis and chain IDs, and the actual block/fee behavior. Publish the exact schedule and give participants seven days of provisioning notice. Do not ask operators to provision permanent hosts before confirmation. Dates and financial participation terms are agreed separately with operators; no private agreements or keys belong in release artifacts.

## Rolling testnet onboarding after genesis

Operators beyond the initial founding cohort may join the running testnet using a fresh disposable validator identity, funded testnet wallet and the ordinary staking create-validator transaction (at least 1 test YES self-bond, plus fees). Review public node identity and confirm custody before provisioning. Use the node installer with the published testnet genesis and approved peers. Once synchronized, create the validator, confirm its active status, and begin observing its signatures. Active-set capacity applies; registration alone is not service. No new gentx or genesis reset is required.

For controlled funding, the coordinator may fund a dedicated disposable wallet named testnet-faucet. Keep its signer home named testnet-faucet* with permissions 0700 and never import mainnet keys. The included testnet_faucet.py checks the testnet home, synchronized local RPC, approved height-one block hash and binary checksum; it sends 5 test YES per verified account per UTC day, capped at 100 claims/day. It records submission, not confirmation. Confirm the finalized transaction before reporting funding. No faucet is exposed to the public by default.

## Evidence and admission

Use two independently operated archival Comet RPC nodes through separate local tunnels. Record the approved canonical height-one block hash from the finalized network. Collect contiguous ranges (up to 2,000 heights per file), using the operator's public Ed25519 consensus key:

    python3 scripts/testnet_qualification.py collect --rpc http://127.0.0.1:26657 --rpc http://127.0.0.1:36657 --anchor BLOCK_ONE_HASH --consensus-key PUBLIC_KEY --first 2 --last 2001 --output chunk-2.json

Repeat for successive heights. Summarize the entire continuous range with `summarize --days 7 --output report.json chunk-*.json` for the founding service milestone or `--days 30` for rolling qualification. Use `--excused reviewed-windows.json` only for previously approved tests/maintenance; that file is an array of first/last height and reason objects. Save all raw evidence and independent RPC provenance privately. Missing signatures count as missed blocks, including inactive time. Extended chain halts (more than an hour between blocks) require a new continuous service observation. Reports require at least 95% eligible signatures. The coordinator independently verifies the report and ownership of the two separate testnet/mainnet identities.

The independent founding cohort must successfully rehearse before mainnet genesis; the initial supported target total bond is 750,000 YES including the operator's self-bond. Rolling operators can qualify for a 75,000 YES supported total bond after at least 30 days of observed service. Support is protocol-controlled delegation, not a liquid award. Admission still requires eligibility, actual self-bond, funding and the established independence consent and approval process.

On the mainnet candidate, submit the operator's signed admission consent first. The treasury reviewer uses `testnet_qualification.py memo --consent-id CONSENT_ID report.json` to generate the exact qualification memo. The treasury may submit this as an authenticated native one-atomic-yoke self-transfer. The chain verifies the consent association, evidence digest, time window and counts; the same evidence cannot authorize another admission. Both treasury and governance admission routes require qualification, and evidence must end within the preceding 30 days. This is an authenticated reviewer attestation, not a cross-chain light client. Do not sign or broadcast any command until the correct network, account, consent, evidence and fund availability have been verified. Testnet signing and test-only rewards have no redemption rights.

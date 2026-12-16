# Yokefellow testnet candidate

This is an independently identified, persistent technical test network candidate. No launch is authorized by this file. RC3 is not this testnet binary. Wait for verified build checksums, the approved public roster and final testnet genesis before installing.

| | Testnet | Mainnet candidate |
| --- | --- | --- |
| Cosmos identity | yokefellow-testnet-1 | yokefellow-1 |
| EVM identity | 9653001 | 9653 |
| Native atomic denom | yoke (18 decimals) | yoke (18 decimals) |
| Asset | test-only YES (TYES metadata) | YES |
| Gas floor candidate | 100,000,000,000 yoke/gas (100 Gwei) | same, subject to live benchmark |
| Gas fee routing | 60% validators/delegators; 20% infrastructure; 20% treasury | same |
| EIP-1559 base fee | disabled | disabled |

The global minimum is enforced through the fee-market genesis parameter, not just a validator's local mempool settings. The installer requires the matching local price. The existing native issuance and founding independence mechanisms are exercised with disposable assets only. There is no exchange, redemption, bridge or state migration from testnet to mainnet. Do not connect production IBC channels, use real USDC or reuse any mainnet signer, node key, wallet or state. The chain IDs are candidates until release approval and registry collision review.

## Node enrollment and transition

1. Use the separately checksummed testnet build and a dedicated testnet instance. For Linux use an unused port slot (example 7):
   ```sh
   sudo python3 deploy/node/node.py --instance testnet-validator --slot 7 prepare --network testnet --role validator --moniker YOUR-MONIKER --binary ./evmd --binary-sha APPROVED_SHA256
   ```
   The program prints only public identity. Create a separate testnet wallet using your normal secure custody procedure. Provide its public address, node ID and consensus public key privately to the coordinator. Never supply a signing key.
2. The coordinator assembles the unsigned template using `scripts/mainnet_genesis.py template --network testnet` with the approved testnet spec and empty testnet init template. Operators independently verify its hash and use only that template in their testnet signer home. Sign a gentx with chain ID `yokefellow-testnet-1`, gas limit 2,000,000 and fee 200,000,000,000,000,000yoke (0.2 test YES); the fee is debited from the 10 YES operating allocation, not the supported delegations. Use the assigned bond/commission and public node identity. Mainnet gentxs must be independently signed on mainnet.
3. Coordinator uses `scripts/mainnet_genesis.py assemble --network testnet` with all reviewed signed testnet gentxs and the matching build. Publish only finalized public genesis, checksums and approved peers. Each operator verifies the archive and genesis independently; cross-check peer IDs and approved networking. With the same instance and slot, use the Linux installer `install --prepared --chain-id yokefellow-testnet-1 --evm-chain-id 9653001 --min-gas-prices 100000000000yoke` plus the assigned role, moniker, binary/genesis paths, hashes and reviewed peer/sentry arguments. Installation does not start consensus.
4. Wait for explicit testnet go-ahead. Coordinate validator uptime, agreement on block and app hashes, healthy peers, fee tests and restart/failover. Keep raw Comet RPC private. Verify testnet RPC returns the expected EVM chain ID and wallets label it a test network.
5. Run for at least eight days to observe the seven-day reward settlement; continue to observe full unbonding and recovery. Test planned node interruptions only when remaining voting power is strictly greater than two thirds; agree the window in advance. Exercise SDK and EVM transactions below, at and above the global fee floor; measure actual gas use for normal transfers, token/NFT operations, pools, order/auction settlement and platform sponsorship. Compare actual fee collector, each fee bucket, vesting release and founding reward settlement. Use test-only keys and treasury assets for admission, voluntary buyout, departure, governance exclusion and service payouts. Keep long-cadence lifecycle tests open until actual maturity; no shortened mainnet parameters.
6. At mainnet readiness, create a **new** mainnet node identity, wallet, home, signer state and gentx under the reviewed mainnet release and final genesis. Allocate and verify new mainnet peers and ports. An operator may reuse the host after the testnet is stopped and the evidence retained, or run both with isolated infrastructure. The named testnet instance cannot install a mainnet genesis. Never reset or copy signing state. No testnet balance is carried forward. Participation records are reviewed separately by the coordinator; testnet coins themselves have no monetary entitlement.

## Release gate

A passing offline build is not a live testnet launch. Verify independent validators and network capacity, custody, public and private connectivity, genesis and chain IDs, and the actual block/fee behavior. Publish the exact schedule and give participants seven days of provisioning notice. Do not ask operators to provision permanent hosts before confirmation. Dates and financial participation terms are agreed separately with operators; no private agreements or keys belong in release artifacts.

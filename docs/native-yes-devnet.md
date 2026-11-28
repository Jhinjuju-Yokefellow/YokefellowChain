# Native YES and Yokefellow genesis — isolated local milestone

**State:** isolated native YES devnet built and verified live: four-node consensus, bank and Ethereum-signed native YES transfers, fee accounting, staking delegation, supply conservation, and validator restarts. The verified upstream network remains untouched. This is a disposable test chain, not a public launch.

## Disposable devnet identity

| Property | Value |
|---|---|
| Cosmos chain ID | yokefellow-dev-1 |
| EVM chain ID | 84532026 (provisional) |
| Bech32 prefix | yoke |
| Native denom | yoke |
| YES exponent | 18 |
| Genesis validators | 4 |
| Local genesis funds | 1,000 **test** YES per validator, 4,000 **test** YES total |
| Monetary issuance | Inflation disabled |
| EIP-1559 base-fee burning | Disabled |

These amounts are **disposable fixtures**, not a founder/community allocation, YES issuance policy or public circulating supply. Validator rotation was not part of the original genesis milestone. It is the **next isolated milestone**, documented in [validator onboarding and rotation](validator-rotation.md).

## WSL/Linux commands

Requires Python 3.11+, Go/gofmt, git and the pinned upstream checkout at ~/cosmos-evm.

For a **fresh** worktree:

~~~bash
git switch work/chain-devnet-foundation
git pull --ff-only
python3 -m unittest discover -s scripts -p 'test_native_yes_devnet.py' -v
python3 scripts/native_yes_devnet.py fork --upstream "$HOME/cosmos-evm"
cd .sandbox/yokefellow-evm
make build
cd ../..
python3 scripts/native_yes_devnet.py genesis
python3 scripts/native_yes_devnet.py verify
~~~

### Recovery from a partial fork

If the initial fork failed while patching the pinned testnet source, the new worktree may be partly modified, and any previously generated genesis may have been built with the **incomplete** patch. Do not use that genesis for testing. Keep it for inspection; do not overwrite or delete it. After pulling the correction, run:

~~~bash
git switch work/chain-devnet-foundation
git pull --ff-only
python3 -m unittest discover -s scripts -p 'test_native_yes_devnet.py' -v
python3 scripts/native_yes_devnet.py fork --resume --upstream "$HOME/cosmos-evm"
cd .sandbox/yokefellow-evm
make build
cd ../..
python3 scripts/native_yes_devnet.py genesis --output .sandbox/native-yes-genesis-v2
python3 scripts/native_yes_devnet.py verify --output .sandbox/native-yes-genesis-v2
~~~

For that recovered network, start each node using `--home "$PWD/.sandbox/native-yes-genesis-v2/node$i/evmd"` and otherwise use the commands below.

The resume command checks that the existing target is the correct isolated pinned Git worktree. It does not recreate the worktree or modify the upstream checkout. Generation refuses to overwrite an existing output path.

Forking checks exact upstream SHA b700a9e3c674efde774304da7528bc75c6652582 and creates an isolated Git worktree. The overlay changes the example-chain Bech32 prefix, EVM ID, native staking/gas denomination, local allocations, and ports. It sets the staking bond denom **before signing/collecting validator genesis transactions**.

The generator reconciles bank metadata, mint, governance, fee market, EVM and the native ERC-20 pair; checks all four genesis files are identical; then invokes evmd genesis validate-genesis on each home. Worktrees, node state and private keys live in git-ignored .sandbox directories. Existing target folders cause errors rather than deletion.

## Recover from EVM/CometBFT mempool mismatch

If a validator reports `EVM mempool enabled ... want 'app', got 'flood'`, the generated CometBFT `config.toml` has the upstream flood mempool setting. The already-generated YES genesis remains valid. The new generator fixes the CometBFT mempool setting automatically for future devnets. For an existing four-node devnet, use:

~~~bash
git pull --ff-only
python3 scripts/native_yes_devnet.py configure-mempool --output .sandbox/native-yes-genesis-v2
python3 scripts/native_yes_devnet.py verify --output .sandbox/native-yes-genesis-v2
~~~

This validates the existing four-node YES genesis before modifying only each node's CometBFT `[mempool]` configuration, requires all four configs to be recognizable before any write, and leaves the genesis, validator keys and original upstream network unchanged. It is safe to repeat. Start or restart the four validator processes after the change.

## Recover from overlapping P2P and RPC ports

An early native YES generator used P2P ports **36656–36659** while assigning RPC ports **36657–36660**, so validator 1's P2P port conflicted with validator 0's RPC port. The corrected generator uses P2P **37656–37659**, leaving RPC **36657–36660** unchanged.

Stop any currently running native-YES validator processes with **Ctrl+C** in their own terminals before changing their local networking settings. Do not stop the independent upstream `local-4221` network or delete the node state.

From the YokefellowChain repository checkout:

~~~bash
git pull --ff-only
python3 -m unittest discover -s scripts -p 'test_native_yes_devnet.py' -v
python3 scripts/native_yes_devnet.py configure-ports --output .sandbox/native-yes-genesis-v2
python3 scripts/native_yes_devnet.py verify --output .sandbox/native-yes-genesis-v2
~~~

The repair command requires the already-verified four-node YES genesis and recognizes either the old or corrected P2P ports. It preflights all four TOML files before touching any; then edits **only** `[p2p].laddr` and `[p2p].persistent_peers`, keeping RPC listeners, private keys, genesis hashes, and validator state intact. Repeating the command is safe.

Once validation succeeds, start all four `native-yes-genesis-v2` node homes in their separate terminals, then run the consensus check below. Any persistent `address already in use` after this repair requires identifying the existing process listening on the reported port before restarting.

## Start and verify the new nodes

The isolated chain's CometBFT RPC ports are **36657–36660**, P2P ports **37656–37659**, and EVM JSON-RPC ports **28545, 28555, 28565, 28575**, avoiding the existing baseline and Anvil ports.

In four separate terminal sessions, change i to 0, 1, 2, 3:

~~~bash
i=0
./.sandbox/yokefellow-evm/build/evmd start \
  --home "$PWD/.sandbox/native-yes-genesis/node$i/evmd" \
  --chain-id yokefellow-dev-1 \
  --minimum-gas-prices 0.000006yoke
~~~

Then check common-height block agreement with the existing read-only verifier:

~~~bash
python3 scripts/verify-localnet.py --chain-id yokefellow-dev-1 \
  --endpoints http://127.0.0.1:36657 http://127.0.0.1:36658 \
  http://127.0.0.1:36659 http://127.0.0.1:36660
~~~

**Required live acceptance:** four new validators reach consensus, eth_chainId is **0x509db3a** (84532026), native YES transfers and gas debit correctly, Cosmos bank transfers/bonding use yoke, restarts preserve blocks, and the original local-4221 four-node verification still passes.

The original runtime acceptance checks have now been observed on the four-node local devnet. Python unit tests alone are never a substitute for live checks. The next isolated milestone is a fifth-node join and controlled validator rotation; see [validator onboarding and rotation](validator-rotation.md). Do **not** attempt production YES issuance, a real USDC bridge or existing contract migration based on local tests.

Never commit or reuse generated keys, expose test signing endpoints publicly, or mistake this local validator group for a secure permissionless network.

## Fresh Yoke denomination boundary

New source forks default to `.sandbox/yokefellow-yokes` and new genesis outputs to `.sandbox/native-yes-yokes`. All previous genesis paths, historical binary artifacts and validator keys must remain separate. The existing local chain IDs are still provisional; do not reuse old signed transactions or connect this candidate to an existing ledger. Historical recovery instructions above apply only to their original source revision. Do not use `--resume` on a pre-rename source tree. Compile and validate the candidate first. No public issuance or validator policy change.

## Final validator reward policy for the next fresh devnet

- Keep the approved 23-year issuance schedule and 5% annual reduction. Each year's validator reserve is 5% of that year's issuance.
- The reserve remains in the blocked mint module account and releases linearly over 365 days after actual annual issuance, by consensus time. The first annual issuance still requires the existing treasury-signed one-yoke self-transfer with memo `yokefellow:mint-annual-v1`.
- Valid empty blocks accrue issuance rewards even when the fee collector receives no transaction fees. Changing the block interval does not change the cumulative reserve release at the same consensus time.
- Native transaction fees are split 80% to standard Cosmos distribution and 20% directly to the configured treasury, with integer carry. Fresh issuance-enabled devnet genesis explicitly sets the additional Cosmos community tax to zero. Standard distribution rounding and validator commission still apply.
- Earned validator commission and delegation rewards remain immediately withdrawable through the existing distribution module. No extra reward vesting, forced restaking, or reward withdrawal delay is added.
- Bonded staking collateral remains independent of reward claims. Existing staking unbonding and slashing parameters are preserved; the genesis verifier reports the actual unbonding duration. No experimental validator rotation mechanism is activated.
- Use the existing `--enable-test-issuance` option for the next disposable issuance-enabled genesis. Without it the native reward policy is not active. The genesis treasury is a disposable local funded account only.

Regression checks: run the existing `test_native_yes_devnet.py` tests and `go test ./evmd/yespolicy` from the rebuilt isolated upstream fork. After annual issuance on the fresh devnet, verify successive empty blocks with `block_results` and the `yokefellow_native_rewards` event: positive `reserve_release_yoke`, zero `fees_yoke` and zero `treasury_yoke` when no prior fees are collected. Query validator outstanding rewards, withdraw earned rewards through the Cosmos distribution module, and verify spendable bank balance increases while bonded stake is unchanged. A separate fee-bearing transaction should demonstrate the 80/20 split. These live checks are required in addition to the arithmetic and genesis unit tests.

## Approved block profile for the next fresh devnet

- Five-second CometBFT commit timeout, with empty blocks enabled and no extra empty-block interval. Actual commit intervals include consensus and execution latency; five seconds is not a hard latency guarantee.
- Consensus maximum gas: 30,000,000 per block. The generator sets this in the shared genesis and verifies it before starting. Maximum block bytes, evidence limits, staking/slashing, governance, gas prices and contract-size limits remain unchanged.
- Newly provisioned nodes use the same local timing profile. The genesis verifier reports gas and byte limits and checks the four validator configurations. Existing historical genesis is never rewritten by repair commands.
- No artificial block height cap is introduced. At nominal five-second cadence, 30 million gas represents 6 million gas/second of theoretical capacity; benchmark real NFT, Pool, Market and Action Path workloads before tuning production limits.
- Use the existing isolated fresh-genesis workflow, then verify live consensus parameters (CometBFT `/consensus_params`), EVM latest block gas limit, observed block timestamps, empty-block reward events and loaded block execution. No governance proposal is needed for these fresh-genesis settings.

## Native YES coin artwork

Canonical YES coin image: https://res.cloudinary.com/dr2hz2tmw/image/upload/v1795839067/Brushed_Silver_YF_Emblem_Coin_y7sgtz.png

Fresh devnet bank denomination metadata references the versioned HTTPS image directly. The optional URI hash remains unset until the actual hosted bytes can be retrieved and verified. External wallets and explorers may need independent asset registration. Existing chain state is not rewritten. The native denomination, decimal exponent and issuance rules are unchanged.

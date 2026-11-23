# Native YES and Yokefellow genesis — isolated local milestone

**State:** source and test tooling added to the devnet branch; full Go compilation and live four-node execution still require validation. The verified upstream network is not modified.

## Disposable devnet identity

| Property | Value |
|---|---|
| Cosmos chain ID | yokefellow-dev-1 |
| EVM chain ID | 84532026 (provisional) |
| Bech32 prefix | yoke |
| Native denom | ayes |
| YES exponent | 18 |
| Genesis validators | 4 |
| Local genesis funds | 1,000 **test** YES per validator, 4,000 **test** YES total |
| Monetary issuance | Inflation disabled |
| EIP-1559 base-fee burning | Disabled |

These amounts are **disposable fixtures**, not a founder/community allocation, YES issuance policy or public circulating supply. Validator rotation is not part of this milestone.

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

## Start and verify the new nodes

The isolated chain's CometBFT RPC ports are **36657–36660**, P2P ports **36656–36659**, and EVM JSON-RPC ports **28545, 28555, 28565, 28575**, avoiding the existing baseline and Anvil ports.

In four separate terminal sessions, change i to 0, 1, 2, 3:

~~~bash
i=0
./.sandbox/yokefellow-evm/build/evmd start \
  --home "$PWD/.sandbox/native-yes-genesis/node$i/evmd" \
  --chain-id yokefellow-dev-1 \
  --minimum-gas-prices 0.000006ayes
~~~

Then check common-height block agreement with the existing read-only verifier:

~~~bash
python3 scripts/verify-localnet.py --chain-id yokefellow-dev-1 \
  --endpoints http://127.0.0.1:36657 http://127.0.0.1:36658 \
  http://127.0.0.1:36659 http://127.0.0.1:36660
~~~

**Required live acceptance:** four new validators reach consensus, eth_chainId is **0x509db3a** (84532026), native YES transfers and gas debit correctly, Cosmos bank transfers/bonding use ayes, restarts preserve blocks, and the original local-4221 four-node verification still passes.

The Python unit tests are not substitutes for building/running evmd. Do **not** attempt validator rotation, production YES issuance, a real USDC bridge, or existing contract migration until these executable checks pass.

Never commit or reuse generated keys, expose test signing endpoints publicly, or mistake this local validator group for a secure permissionless network.

# Validator onboarding and controlled rotation — native YES devnet

**Scope:** The existing disposable chain yokefellow-dev-1, EVM ID 84532026,
with four live validators and node homes at
.sandbox/native-yes-genesis-v2/node0 through node3. Not for production.

The standalone script scripts/validator_rotation.py provides:
- **prepare** — creates a new fifth *full node* with independent P2P and consensus
  keys, copying the exact four-node genesis. It does not modify nodes 0–3.
- **validator-file** — creates a public, unsigned validator registration JSON.
- **verify-join** — proves the new node is synchronized, bonded and represented
  in CometBFT consensus, with unchanged total YES supply.
- **plan-retire** — read-only safety checks before manual retirement. Does not
  stop, unbond, jail or delete anything.

## Voting power warning

Each original genesis validator was initially bonded with 100,000,000 ayes
(0.0000000001 test YES). A subsequent live test delegated **1 YES** to validator
1, making its *current* consensus voting power much larger than the others.
Four validator processes **do not** imply four equally powered validators.

The fifth validator's initial bond is intentionally the **original genesis
bond amount**, not 1 YES. Do not stop the currently dominant validator or
assume the chain tolerates failure of any arbitrary single node. Voting power
must be measured and rebalanced in a later safety milestone.

## 1. Prepare node4 from the live existing chain

Keep all four original validators running. Run in WSL:

~~~bash
cd /mnt/c/Users/spyok/YokefellowChain
git switch work/chain-devnet-foundation
git pull --ff-only

python3 -m unittest discover -s scripts -p 'test_native_yes_devnet.py' -v
python3 -m unittest discover -s scripts -p 'test_validator_rotation.py' -v

python3 scripts/validator_rotation.py prepare
~~~

The tool verifies that four RPC endpoints agree on a finalized block, checks
the original test-only genesis, and stages the fifth node under the ignored
.sandbox/native-yes-genesis-v2/.node4-preparing directory. It validates
the copied genesis before moving the staging directory to node4. If a stage
fails it is retained for inspection; **do not delete the four original homes**.

Node4 networking: P2P 37660, CometBFT RPC 36661, JSON-RPC 28585, Cosmos API
2321 and gRPC 19094. It connects outbound to the original four live peer IDs.
No existing node needs a reboot.

## 2. Start the fifth full node

Open another WSL terminal:

~~~bash
cd /mnt/c/Users/spyok/YokefellowChain
BIN="$PWD/.sandbox/yokefellow-evm/build/evmd"
NODE4="$PWD/.sandbox/native-yes-genesis-v2/node4/evmd"

"$BIN" start \
  --home "$NODE4" \
  --chain-id yokefellow-dev-1 \
  --minimum-gas-prices 0.000006ayes
~~~

Leave it running. In a separate terminal, check synchronization:

~~~bash
curl -sS http://127.0.0.1:36661/status | python3 -m json.tool
~~~

The RPC status must show network yokefellow-dev-1, a block height greater than
zero, and catching_up false. At this stage it is a full node but not yet a validator.

## 3. Create a disposable node4 operator account and manifest

In a different WSL terminal:

~~~bash
cd /mnt/c/Users/spyok/YokefellowChain
BIN="$PWD/.sandbox/yokefellow-evm/build/evmd"
NODE0="$PWD/.sandbox/native-yes-genesis-v2/node0/evmd"
NODE4="$PWD/.sandbox/native-yes-genesis-v2/node4/evmd"

umask 077
"$BIN" keys add node4 \
  --home "$NODE4" \
  --keyring-backend test \
  --output json > "$NODE4/operator-key-backup.json"

python3 scripts/validator_rotation.py validator-file

NODE4_ADDR=$("$BIN" keys show node4 -a \
  --home "$NODE4" --keyring-backend test)
echo "New account: $NODE4_ADDR"

cat "$NODE4/config/validator.json"
~~~

The key-backup JSON may contain a seed phrase. **Never paste or commit it.**
All of these keys are disposable local tests and the Windows-mounted sandbox
is not appropriate for real validator key custody. The unsigned manifest
contains only the public consensus key and the original validator-sized bond.

## 4. Fund the new account with *existing* disposable YES

This transfers 1 test YES from node0; it does not mint YES:

~~~bash
"$BIN" tx bank send node0 "$NODE4_ADDR" \
  1000000000000000000ayes \
  --home "$NODE0" --keyring-backend test \
  --chain-id yokefellow-dev-1 \
  --node tcp://127.0.0.1:36657 \
  --gas 200000 --fees 200000ayes \
  --yes --output json
~~~

Query the resulting transaction hash to ensure the finalized code is 0, then
check the recipient's balance:

~~~bash
"$BIN" query bank balances "$NODE4_ADDR" \
  --node tcp://127.0.0.1:36657 --output json
~~~

## 5. Register node4 onchain

Only after node4 has caught up and received funding, explicitly broadcast:

~~~bash
"$BIN" tx staking create-validator "$NODE4/config/validator.json" \
  --from node4 --home "$NODE4" --keyring-backend test \
  --chain-id yokefellow-dev-1 \
  --node tcp://127.0.0.1:36657 \
  --gas 600000 --fees 1000000ayes \
  --yes --output json
~~~

Confirm the transaction's finalized receipt using the hash returned above.
A broadcast with height 0 is not a confirmed staking transaction.

Retrieve its distinct validator *operator* address:

~~~bash
VAL4=$("$BIN" keys show node4 -a --bech val \
  --home "$NODE4" --keyring-backend test)
echo "$VAL4"
python3 scripts/validator_rotation.py verify-join --operator "$VAL4"
~~~

The verifier requires all FIVE node RPC endpoints to agree, the operator to be
bonded/unjailed, its consensus public key to have active voting power in
CometBFT, the original genesis hash and the same 4,000 test YES supply.
If not yet finalized, inspect the error rather than repeating a transaction.

## 6. Plan manual retirement only after verification

Inspect the voting set and staking validator list:

~~~bash
"$BIN" query staking validators \
  --node tcp://127.0.0.1:36657 --output json
curl -sS "http://127.0.0.1:36657/validators?per_page=100" \
  | python3 -m json.tool
~~~

Choose the operator address of an original validator to retire, **not validator
1 while its power remains dominant**:

~~~bash
RETIRING="REPLACE_WITH_AN_ORIGINAL_yokevaloper_ADDRESS"
python3 scripts/validator_rotation.py plan-retire \
  --incoming "$VAL4" --retiring "$RETIRING"
~~~

This is only a read-only preflight. Inspect the retiring validator's
self-delegation, third-party delegations, power, slashing/unbonding rules and
available quorum before choosing an unbond amount or manually broadcasting it.
No validator is retired or stopped by the automation.

**Exit criteria:** Five agreeing nodes on the same chain/genesis, fifth onchain
bonded validator in the live consensus set, unchanged supply, and a separately
reviewed original-validator retirement without loss of consensus. On another
machine, public onboarding also needs external connectivity, hardened key
custody, monitoring, power policy and economic safeguards.

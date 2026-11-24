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

Each original genesis validator self-bonded **100 test YES**
(100,000,000,000,000,000,000 fellow); this is consistent with the observed
900 YES remaining from a 1,000 YES genesis account. A subsequent live test
delegated **1 YES** to validator 1. Its stake is therefore approximately
101 YES versus 100 YES each for the other original validators, before
accounting for any other onchain staking changes.

The fifth validator's initial bond is deliberately the **original 100 YES
self-bond**, not 1 YES. This is disposable staking from already existing
YES, not extra issuance. The script reads the real genesis gentxs and
rejects any bond exceeding 100 YES. Independent nodes are not equivalent
to independent physical hosts; measure live voting power and consensus
quorum before any real-world fault-tolerance or validator-retirement claims.

## Recovery from the first node4 startup attempt

If the preparation command previously reported **"Genesis bond size is
outside the safe test bounds"**, the earlier script assumed an incorrect
1 YES upper bound; the corrected bound is 100 YES, matching genesis.

A manual attempt to start node4 **before** successful preparation can create
a default home with the upstream CometBFT `[mempool].type = "flood"`.
This is **not** a configured Yokefellow fifth node. The onboarding tool refuses
to overwrite it. Preserve it by renaming the placeholder *only if node4
is not running* and the failed initial startup was the only action taken in
that home:

~~~bash
cd /mnt/c/Users/spyok/YokefellowChain
BASE="$PWD/.sandbox/native-yes-genesis-v2"
if [ -e "$BASE/node4" ]; then
  if [ -e "$BASE/node4-first-start-preserved" ]; then
    echo "Backup already exists; do not overwrite it" >&2
  else
    mv -- "$BASE/node4" "$BASE/node4-first-start-preserved"
  fi
fi
~~~

This moves only node4, **never nodes 0–3**, and never deletes generated files.
If node4 holds useful state or keys, inspect them before moving it.
Also inspect an existing `.node4-preparing` staging directory rather than
deleting it. If either backup or staging conflicts, stop and investigate.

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
  --minimum-gas-prices 0.000006fellow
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

This transfers **101 test YES** from node0; it does not mint YES. The new validator needs **100 YES** for the original-sized self-bond and a remaining balance for fees and subsequent transactions. This amount was confirmed against the original genesis rather than assumed from the node count:

~~~bash
"$BIN" tx bank send node0 "$NODE4_ADDR" \
  101000000000000000000fellow \
  --home "$NODE0" --keyring-backend test \
  --chain-id yokefellow-dev-1 \
  --node tcp://127.0.0.1:36657 \
  --gas 200000 --fees 200000fellow \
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
  --gas 600000 --fees 1000000fellow \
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

Choose the operator address of an original validator to retire. Verify its
current voting power and complete the safety preflight before unbonding:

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

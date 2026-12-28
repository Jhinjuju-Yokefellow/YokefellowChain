# Yokefellow Testnet-2 / Injective testnet commissioning (not activated)

This directory adapts the **existing** mainnet Hermes helper for a strictly separate
testnet route. No service, transaction, channel, token registration or upgrade is
started by these tools. Only `yokefellow-testnet-2` and `injective-888` are accepted.
Do not use mainnet accounts, treasury keys, validator keys or real assets.

## 1. Node and read-only discovery

Keep the existing company Comet RPC SSH tunnel (127.0.0.1:26757) from WSL.
Run `python3 probe.py` there. It verifies both chain IDs, the Yokefellow
block-one hash, Injective EVM 1439 and six decimals on the official Circle test
contract, checks staking unbonding and attempts both published address casings
as candidate bank denoms. A positive supply is **not** a verified token mapping
or IBC transfer. If a request fails or results are ambiguous, stop and obtain
the native mapping, not a guessed denom. Record the exact case.

Reference:
- https://chain.injective.network/testnet
- https://docs.injective.network/testnet/public-endpoints
- https://www.circle.com/blog/now-available-native-usdc-cctp-on-injective
- https://faucet.circle.com/
- https://testnet.faucet.injective.network/

On the VPS inspect the `[grpc]` and `[json-rpc]` sections of the validator app.toml.
Stage private loopback gRPC and EVM RPC only after confirming their binding.
Do not restart just for this: use the already planned maintenance upgrade, or
an independently operated full RPC node. Do not alter Proposal 1 or its binary.
The example profile assumes gRPC 9190; verify the actual port before opening the
additional SSH tunnel. Never expose private validator APIs publicly.

## 2. Isolated Hermes installation (WSL amd64)

Hermes 1.13.2 was tested in the disposable Yokefellow IBC rehearsal; actual
Injective compatibility remains unverified (including CometBFT 1.x).
Use upstream release tarball, whose SHA256 below was obtained from GitHub's
official release asset digest. Stop if validation or health check fails.

```bash
test "$(uname -m)" = x86_64 || { echo "Need reviewed archive for this architecture"; exit 1; }
umask 077
D="$HOME/.local/share/yokefellow-relayer-testnet2"
mkdir -p "$D/bin" "$D/keys"
T=$(mktemp -d)
(
  set -e
  cd "$T"
  A=hermes-v1.13.2-x86_64-unknown-linux-gnu.tar.gz
  curl -fL "https://github.com/informalsystems/hermes/releases/download/v1.13.2/$A" -o "$A"
  echo "795c4a218d285470953865d7daafaefd4540b2a5a01ba4ddd4aa021d6811d91a  $A" | sha256sum -c -
  tar -xOf "$A" hermes > hermes
  chmod 700 hermes
  ./hermes version
  install -m 700 hermes "$D/bin/hermes"
  sha256sum "$D/bin/hermes"
)
R=$?
rm -rf "$T"
test "$R" -eq 0
```

If archive layout differs, inspect the archive manifest and stop rather than
executing an unknown file. Do not overwrite an established relayer daemon.
Store the SHA256 of the extracted authenticated executable in
`hermes_sha256` of a private copy of profile.example.json. Prepare two separate,
new test-only HD wallets (Ethereum derivation m/44'/60'/0'/0/0).
Record only their public addresses. Do not copy or disclose recovery phrases
to a chat, repository, terminal history or config. Keep them in private files
locally for the import and remove the temporary copies once securely backed up.
Fund the Injective test wallet from its testnet faucet and the Yokefellow test
wallet with a small explicit amount of test YES only. Get the test USDC from
Circle's faucet. Verify bank representation before any IBC transfer.

Fill profile fields only with observed/reviewed values: exact executable hash,
signer addresses and balances, trusting periods shorter than each respective
unbonding period, gas prices in atomic units and RPC compatibility overrides
only if necessary. The Yokefellow RC.3 minimum is 100000000000 atomic yoke/gas.
No guessed values for Injective gas, compatibility, or unbonding period.
Check live query support and signing type, including current Comet version.
Keep `mode=bootstrap` and all route IDs null. Hermes 1.13.2 requires at least one
operation mode enabled in its parser. Bootstrap therefore enables the packet
mode with an **empty allowlist**, disables automatic clearing, and disables all
client, connection and channel workers. Never run `hermes start` in bootstrap;
`manage.py start-check` also refuses bootstrap. Only reviewed manual handshake
commands are permitted during commissioning.

```bash
python3 manage.py render --profile "$D/profile.json" --config "$D/config.toml" --keydir "$D/keys"
# For each chain import its own mnemonic via a private local file, using the
# actual respective BIP39 file path (not one shared mnemonic):
# "$D/bin/hermes" --config "$D/config.toml" keys add --chain <chain-id> --hd-path "m/44'/60'/0'/0/0" --mnemonic-file <private-path>
python3 manage.py preflight --profile "$D/profile.json" --config "$D/config.toml" --hermes "$D/bin/hermes"
```

## 3. Direct channel (not yet authorized for execution without evidence)

Verify existing clients/connections/channels on both chains and reuse a valid
direct transfer path if available. If none exists and all preflight checks pass,
review the transaction costs and create a direct unordered ICS-20 path using
Hermes's create channel command:
```bash
"$D/bin/hermes" --config "$D/config.toml" create channel \
  --a-chain yokefellow-testnet-2 --b-chain injective-888 \
  --a-port transfer --b-port transfer --channel-version ics20-1 \
  --new-client-connection
```
This broadcasts testnet transactions on both chains. Do not repeat after partial
failure; inspect on-chain objects first and continue existing handshake stages.
Record channel/client/connection IDs and exact proof evidence on both networks.
Only then approve a separate active profile with exact IDs and evidence digest;
render a new configuration rather than overwrite bootstrap. Run start-check
and start the relayer only after successful review. Then send a small amount of
test USDC from Injective, confirm successful receive and acknowledgement,
verify the trace on Yokefellow, and return it to its origin. Confirm no duplicate
voucher or stuck packet before proceeding.

Voucher: SHA256 of `transfer/<Yokefellow receiving channel>/<exact source bank denom>`
in uppercase hex, prefixed with `ibc/`. Verify query result, don't just calculate.
Never register a temporary symbol/denom that may prevent canonical registration.

## 4. Native marketplace dependency

Current RC.3 market settlement guard requires the canonical **mainnet** Injective
USDC asset. The maintenance release does not replace this guard. A separately
reviewed testnet-only chain upgrade is required to admit Circle's actual test
asset through a verified direct IBC route while leaving mainnet rules unchanged.
The live route and its canonical bank mapping must be proven first. Do not
register or activate market settlement on an unverified path or merge this
commissioning branch into mainnet release code. Keep test platform/database
isolated; no production transactions or real-value settlement.

Local offline tests: `python3 -m unittest -v test_manage test_probe`. These verify configuration
validation/render and chain isolation, not network compatibility or live relay.

#!/usr/bin/env python3
"""Isolated native-YES Cosmos EVM devnet preparation (never modifies upstream)."""
import argparse
import copy
import hashlib
import json
import re
from pathlib import Path
import subprocess
import tomllib

PIN = "b700a9e3c674efde774304da7528bc75c6652582"
CHAIN_ID = "yokefellow-dev-1"
EVM_ID = 84532026
DENOM = "yoke"
TOKEN = "YES"
YES_IMAGE_URI = "https://res.cloudinary.com/dr2hz2tmw/image/upload/v1795839067/Brushed_Silver_YF_Emblem_Coin_y7sgtz.png"
EXCHANGE = "0x0000000000000000000000000000000000000900"
RANDOMNESS_VERIFIER = "0x0000000000000000000000000000000000000902"
TEST_USD_DENOM = "tusd"
TEST_USD_ATOMS = 10_000 * 10**6
NODES = 4
BLOCK_COMMIT_TIMEOUT = "5s"
BLOCK_MAX_GAS = 30_000_000
NATIVE_ERC20 = "0xEeeeeEeeeEeEeeEeEeEeeEEEeeeeEeeeeeeeEEeE"
# Strictly disposable 1,000 YES per locally-generated validator account. No public issuance.
TEST_ACCOUNT_YOKES = 1000 * 10**18
RPC_PORT_START = 36657
P2P_PORT_START = 37656
LEGACY_P2P_PORT_START = 36656


def run(*args):
    subprocess.run(args, check=True)


def replace_once(path: Path, old: str, new: str, count: int = 1, resume: bool = False):
    source = path.read_text()
    # When an exact old pattern is still present, always apply it first:
    # the replacement can be a substring of the old value.
    found = source.count(old)
    if found == count:
        path.write_text(source.replace(old, new))
        return
    if resume and found == 0 and ((new and source.count(new) == count) or not new):
        return
    raise ValueError(f"Pinned source drift: {path} does not match pinned source or an already-applied patch; expected {count} matches, found {found}: {old!r}")


def fork(upstream: Path, target: Path, resume: bool = False):
    if not (upstream / ".git").exists():
        raise ValueError("Expected a local git checkout of pinned cosmos/evm")
    actual = subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip()
    if actual != PIN:
        raise ValueError(f"Upstream must be pinned to {PIN}; received {actual}")
    if target == upstream or upstream in target.parents:
        raise ValueError("Fork target must not be the upstream checkout or inside it")
    if target.exists():
        if not resume:
            raise ValueError(f"Refusing to overwrite an existing fork: {target}; use fork --resume for a verified partial worktree")
        if not (target / ".git").is_file():
            raise ValueError("Resume target is not an isolated Git worktree")
        top = Path(subprocess.check_output(
            ["git", "-C", str(target), "rev-parse", "--show-toplevel"], text=True
        ).strip()).resolve()
        head = subprocess.check_output(["git", "-C", str(target), "rev-parse", "HEAD"], text=True).strip()
        upstream_common = Path(subprocess.check_output(
            ["git", "-C", str(upstream), "rev-parse", "--git-common-dir"], text=True
        ).strip())
        target_common = Path(subprocess.check_output(
            ["git", "-C", str(target), "rev-parse", "--git-common-dir"], text=True
        ).strip())
        if not upstream_common.is_absolute():
            upstream_common = (upstream / upstream_common).resolve()
        if not target_common.is_absolute():
            target_common = (target / target_common).resolve()
        if top != target or head != PIN or upstream_common != target_common:
            raise ValueError("Resume refused: target is not the expected pinned upstream worktree")
    elif resume:
        raise ValueError(f"Resume target does not exist: {target}")
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        run("git", "-C", str(upstream), "worktree", "add", "--detach", str(target), PIN)
    marker = target / ".yokefellow-native-yes-ready"
    if marker.exists():
        if resume and marker.read_text().strip() == PIN:
            print(f"Native YES worktree already patched: {target}")
            return
        raise ValueError("Unexpected completion marker in worktree")

    # The chain-specific Go files are versioned in this repository.
    # Fresh builds use the maintained source directly. The old exact-patch path
    # below remains only for recovering older, partially prepared worktrees.
    if not resume:
        overlay = Path(__file__).resolve().parents[1] / "chain" / "source"
        sources = (
            "evmd/config/bech32.go",
            "evmd/cmd/evmd/cmd/root.go",
            "evmd/cmd/evmd/cmd/testnet.go",
            "evmd/app.go",
            "evmd/export.go",
            "evmd/upgrades.go",
        )
        additions = (
            "evmd/yespolicy/issuance.go",
            "evmd/yespolicy/issuance_test.go",
            "evmd/yespolicy/plan.go",
            "evmd/yespolicy/plan_test.go",
            "evmd/yes_issuance.go",
            "evmd/yes_rewards.go",
            "evmd/infrastructure_fees.go",
            "evmd/yespolicy/rewards.go",
            "evmd/yespolicy/founding_buyout.go",
            "evmd/yespolicy/founding_buyout_test.go",
            "evmd/yespolicy/independence.go",
            "evmd/yespolicy/independence_test.go",
            "evmd/yespolicy/restaking.go",
            "evmd/yespolicy/restaking_test.go",
            "evmd/yespolicy/rewards_test.go",
            "evmd/yes_supply.go",
            "evmd/yespolicy/supply.go",
            "evmd/yespolicy/supply_test.go",
            "evmd/exchange/engine.go",
            "evmd/exchange/engine_test.go",
            "evmd/spot_exchange.go",
            "evmd/randomness_verifier.go",
            "evmd/randomness/beacon.go",
            "evmd/randomness/beacon_test.go",
        )
        prepared = []
        for rel in sources + additions:
            dest = target / rel
            if rel in sources:
                original = subprocess.check_output(["git", "-C", str(target), "show", f"{PIN}:{rel}"])
                if dest.read_bytes() != original:
                    raise ValueError(f"Pinned source drift: {dest}")
            elif dest.exists():
                raise ValueError(f"Unexpected existing Yokefellow source: {dest}")
            formatted = subprocess.check_output(["gofmt"], input=(overlay / rel).read_bytes())
            prepared.append((dest, formatted))
        for dest, formatted in prepared:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(formatted)
        marker.write_text(PIN + "\n")
        print(f"Isolated source fork: {target}\nNext: cd {target} && make build")
        return

    bech = target / "evmd/config/bech32.go"
    root = target / "evmd/cmd/evmd/cmd/root.go"
    testnet = target / "evmd/cmd/evmd/cmd/testnet.go"
    def patch(path: Path, old: str, new: str, count: int = 1):
        replace_once(path, old, new, count=count, resume=resume)

    patch(bech, 'Bech32Prefix = "cosmos"', 'Bech32Prefix = "yoke"')
    patch(root, '\t"github.com/cosmos/evm/x/vm/types"\n', '')
    patch(root,
                 'config.InitAppConfig(types.DefaultEVMExtendedDenom, types.DefaultEVMChainID)',
                 'config.InitAppConfig("yoke", 84532026)')
    patch(testnet, 'const TEST_DENOM = "atest"', 'const TEST_DENOM = "yoke"')
    patch(testnet, 'evm.EVMChainID = evmtypes.DefaultEVMChainID',
                 'evm.EVMChainID = 84532026')
    patch(testnet, 'fmt.Sprintf("0.000006%s", sdk.DefaultBondDenom)',
                 'fmt.Sprintf("0.000006%s", TEST_DENOM)')
    patch(testnet, 'sdk.NewCoin(sdk.DefaultBondDenom, valTokens)',
                 'sdk.NewCoin(TEST_DENOM, valTokens)')
    patch(testnet,
                 'accTokens := sdk.TokensFromConsensusPower(1000, sdk.DefaultPowerReduction)',
                 'accTokens := math.NewIntWithDecimal(1_000, 18)', count=2)
    patch(testnet,
                 'accStakingTokens := sdk.TokensFromConsensusPower(500, sdk.DefaultPowerReduction)\n',
                 '', count=2)
    patch(testnet,
                 'sdk.NewCoin(TEST_DENOM, accTokens),\n\t\t\tsdk.NewCoin(sdk.DefaultBondDenom, accStakingTokens),',
                 'sdk.NewCoin(TEST_DENOM, accTokens),', count=1)
    patch(testnet,
                 'sdk.NewCoin(TEST_DENOM, accTokens),\n\t\tsdk.NewCoin(sdk.DefaultBondDenom, accStakingTokens),',
                 'sdk.NewCoin(TEST_DENOM, accTokens),', count=1)
    patch(testnet,
                 '\t\tif i == 0 {\n\t\t\tbals, accs := addExtraAccounts(kb, algo)\n\t\t\tgenBalances = append(genBalances, bals...)\n\t\t\tgenAccounts = append(genAccounts, accs...)\n\t\t}\n',
                 '')
    # Validator messages are signed in yoke; fix staking *before* collecting gentxs.
    patch(testnet,
                 'appGenState := mbm.DefaultGenesis(clientCtx.Codec)\n',
                 'appGenState := mbm.DefaultGenesis(clientCtx.Codec)\n'
                 '\tvar stakingGenesis stakingtypes.GenesisState\n'
                 '\tclientCtx.Codec.MustUnmarshalJSON(appGenState[stakingtypes.ModuleName], &stakingGenesis)\n'
                 '\tstakingGenesis.Params.BondDenom = TEST_DENOM\n'
                 '\tappGenState[stakingtypes.ModuleName] = clientCtx.Codec.MustMarshalJSON(&stakingGenesis)\n')
    patch(testnet,
                 'bankGenState.DenomMetadata = append(bankGenState.DenomMetadata, evmnetwork.GenerateBankGenesisMetadata(evmtypes.DefaultEVMChainID)...)',
                 'bankGenState.DenomMetadata = nil // Canonical native YES metadata installed after init-files')
    patch(testnet, '\tevmnetwork "github.com/cosmos/evm/testutil/integration/evm/network"\n', '')
    # Independent local ports, avoiding upstream baseline and Anvil.
    for old, new in (
        ("sdkRPCPort  = 26657", "sdkRPCPort  = 36657"),
        ("sdkAPIPort  = 1317", "sdkAPIPort  = 2317"),
        ("sdkGRPCPort = 9090", "sdkGRPCPort = 19090"),
        ("evmJSONRPC         = 8545", "evmJSONRPC         = 28545"),
        ("evmJSONRPCWS       = 8546", "evmJSONRPCWS       = 28546"),
        ("evmJSONRPCMetrics  = 6065", "evmJSONRPCMetrics  = 16065"),
        ("evmGethMetricsPort = 8100", "evmGethMetricsPort = 18100"),
        ("p2pPortStart = 16656", "p2pPortStart = 37656"),
    ):
        patch(testnet, old, new)
    run("gofmt", "-w", str(bech), str(root), str(testnet))
    marker.write_text(PIN + "\n")
    print(f"Isolated source fork: {target}\nNext: cd {target} && make build")


def native_yes_metadata():
    return {
        "description": "Disposable Yokefellow local test YES; never production supply.",
        "denom_units": [
            {"denom": DENOM, "exponent": 0, "aliases": []},
            {"denom": TOKEN, "exponent": 18, "aliases": []},
        ],
        "base": DENOM,
        "display": TOKEN,
        "name": "Yokefellow Empowerment System (local test)",
        "symbol": TOKEN,
        "uri": YES_IMAGE_URI,
        # Optional integrity hash: do not assert one until hosted bytes are verified.
        "uri_hash": "",
    }


FAST_GOVERNANCE = {"voting_period": "300s", "expedited_voting_period": "60s", "max_deposit_period": "300s"}

def consensus_block_params(genesis: dict) -> dict:
    """Support SDK AppGenesis and legacy CometBFT genesis encodings."""
    modern = genesis.get("consensus")
    if modern is not None:
        params = modern.get("params")
    else:
        params = genesis.get("consensus_params")
    if not isinstance(params, dict) or not isinstance(params.get("block"), dict):
        raise ValueError("Missing genesis consensus block parameters")
    return params["block"]


def customize(genesis: dict, fast_governance=False) -> dict:
    g = copy.deepcopy(genesis)
    if g.get("chain_id") != CHAIN_ID:
        raise ValueError(f"Wrong chain ID in generated genesis: {g.get('chain_id')}")
    # Consensus gas limit applies to all transactions, not just EVM calls.
    block = consensus_block_params(g)
    block["max_gas"] = str(BLOCK_MAX_GAS)
    state = g["app_state"]
    state["staking"]["params"]["bond_denom"] = DENOM
    state["evm"]["params"]["evm_denom"] = DENOM
    state["mint"]["params"]["mint_denom"] = DENOM
    # No inflation until a supply/emission policy is approved.
    for k in ("inflation_min", "inflation_max", "inflation_rate_change"):
        state["mint"]["params"][k] = "0.000000000000000000"
    for k in ("inflation", "annual_provisions"):
        if k in state["mint"].get("minter", {}):
            state["mint"]["minter"][k] = "0.000000000000000000"
    for key in ("params", "deposit_params"):
        gov = state["gov"].get(key)
        if gov:
            for field in ("min_deposit", "expedited_min_deposit"):
                for coin in gov.get(field, []):
                    coin["denom"] = DENOM
    if fast_governance:
        # Explicit disposable development profile. Quorum, threshold, stake,
        # deposit amounts and all monetary policy fields remain unchanged.
        state["gov"]["params"].update(FAST_GOVERNANCE)
    state["bank"]["denom_metadata"] = [native_yes_metadata()]
    pairs = state["erc20"]
    pairs["native_precompiles"] = [NATIVE_ERC20]
    pairs["token_pairs"] = [{
        "contract_owner": 1, "erc20_address": NATIVE_ERC20,
        "denom": DENOM, "enabled": True,
    }]
    # Local test chain must not burn YES via EIP-1559 base fees.
    state["feemarket"]["params"]["no_base_fee"] = True
    return g


def evm_to_yoke(address: str) -> str:
    """Encode a nonzero 20-byte Ethereum account as a canonical yoke address."""
    if not isinstance(address, str) or not re.fullmatch(r"0x[0-9a-fA-F]{40}", address):
        raise ValueError("Explicit 20-byte Ethereum authority address required")
    raw = bytes.fromhex(address[2:])
    if not any(raw):
        raise ValueError("Zero authority address")
    alphabet = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
    bits = int.from_bytes(raw, "big")
    data = [(bits >> shift) & 31 for shift in range(155, -1, -5)]
    hrp = "yoke"
    values = [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp] + data + [0] * 6
    check = 1
    for value in values:
        top = check >> 25
        check = ((check & 0x1ffffff) << 5) ^ value
        for i, generator in enumerate((0x3b6a57b2, 0x26508e6d, 0x1ea119fa, 0x3d4233dd, 0x2a1462b3)):
            if (top >> i) & 1:
                check ^= generator
    check ^= 1
    return hrp + "1" + "".join(alphabet[d] for d in data + [(check >> shift) & 31 for shift in range(25, -1, -5)])


def authority_accounts(admin: str, treasury: str):
    a, t = evm_to_yoke(admin), evm_to_yoke(treasury)
    if a == t:
        raise ValueError("Administrator and treasury must be distinct")
    return a, t


def known_genesis_account(state: dict, address: str) -> bool:
    return any(b["address"] == address for b in state["bank"]["balances"]) or any(
        a.get("@type") == "/cosmos.auth.v1beta1.BaseAccount" and a.get("address") == address
        for a in state.get("auth", {}).get("accounts", [])
    )


def configure_authority_accounts(genesis: dict, admin: str, treasury: str):
    """Add explicit non-validator accounts without minting or reallocating YES."""
    a, t = authority_accounts(admin, treasury)
    state = genesis["app_state"]
    if any(known_genesis_account(state, address) for address in (a, t)):
        raise ValueError("Authority accounts must be separate from genesis validators and existing accounts")
    for address in (a, t):
        state["auth"]["accounts"].append({
            "@type": "/cosmos.auth.v1beta1.BaseAccount", "address": address,
            "pub_key": None, "account_number": "0", "sequence": "0",
        })
    return a, t


def configure_test_rewards(genesis: dict, treasury: str):
    """Enable the finalized native YES reward policy at fresh genesis.

    Issuance still requires the existing signed annual treasury transaction.
    The distribution module handles immediately claimable earned rewards;
    staking handles collateral and its independent unbonding period.
    """
    state = genesis["app_state"]
    if not known_genesis_account(state, treasury):
        raise ValueError("Reward treasury must be a funded genesis account or an explicit auth account")
    state["yokefellow_yes"] = {"treasury": treasury}
    # The native BeginBlock hook already sends the 20% treasury fee share directly to
    # treasury. Standard Cosmos community tax must not charge it a second time.
    state["distribution"]["params"]["community_tax"] = "0.000000000000000000"


def configure_mempool(out: Path):
    """Repair only the isolated validator CometBFT mempool configurations."""
    verify(out, check_toml=False, require_block_profile=False)
    planned = []
    for i in range(NODES):
        path = out / f"node{i}/evmd/config/config.toml"
        source = path.read_text()
        current = tomllib.loads(source).get("mempool", {}).get("type")
        if current not in ("app", "flood"):
            raise ValueError(f"Unknown CometBFT mempool.type for node {i}: {current!r}")
        if current == "app":
            planned.append((path, source))
            continue
        lines = source.splitlines(keepends=True)
        in_mempool = False
        changes = 0
        for j, line in enumerate(lines):
            if re.match(r"^\s*\[[^\]]+\]", line):
                in_mempool = line.strip() == "[mempool]"
            if in_mempool and re.match(r'^\s*type\s*=\s*"flood"\s*(?:#.*)?$', line):
                lines[j] = line.replace('"flood"', '"app"', 1)
                changes += 1
        if changes != 1:
            raise ValueError(f"Expected exactly one flood setting in node {i} [mempool]; got {changes}")
        revised = "".join(lines)
        if tomllib.loads(revised)["mempool"]["type"] != "app":
            raise ValueError(f"Invalid repaired CometBFT config for node {i}")
        planned.append((path, revised))
    # Do not write any file until all four pass validation.
    for path, revised in planned:
        if path.read_text() != revised:
            path.write_text(revised)
    print("All four isolated validator mempools configured for Cosmos EVM")


def configure_ports(out: Path):
    """Use distinct local P2P and RPC ranges, preserving validator IDs and genesis.

    Changes only the [p2p] laddr and persistent_peers keys in config.toml.
    Accepts either the original overlapping 36656-36659 ports or the corrected
    37656-37659 ports. Checks all four configurations before changing any.
    """
    verify(out, check_toml=False, require_block_profile=False)
    planned = []
    for i in range(NODES):
        path = out / f"node{i}/evmd/config/config.toml"
        source = path.read_text()
        parsed = tomllib.loads(source)
        rpc = parsed.get("rpc", {}).get("laddr", "")
        if not rpc.endswith(f":{RPC_PORT_START + i}"):
            raise ValueError(f"Unexpected CometBFT RPC listener for node {i}: {rpc!r}")

        p2p = parsed.get("p2p", {})
        if not p2p.get("laddr") or not p2p.get("persistent_peers"):
            raise ValueError(f"Missing P2P listener or persistent peers on node {i}")

        def move_port(value: str) -> str:
            host, sep, port_text = value.rpartition(":")
            if not sep or not port_text.isdecimal():
                raise ValueError(f"Invalid local P2P address for node {i}: {value!r}")
            port = int(port_text)
            if LEGACY_P2P_PORT_START <= port < LEGACY_P2P_PORT_START + NODES:
                port = P2P_PORT_START + (port - LEGACY_P2P_PORT_START)
            elif not P2P_PORT_START <= port < P2P_PORT_START + NODES:
                raise ValueError(f"Unrecognized local P2P port for node {i}: {port}")
            return f"{host}:{port}"

        expected_laddr = f"tcp://0.0.0.0:{P2P_PORT_START + i}"
        if move_port(p2p["laddr"]) != expected_laddr:
            raise ValueError(f"Unexpected node {i} P2P listen address")
        peers = p2p["persistent_peers"].split(",")
        if len(peers) != NODES - 1:
            raise ValueError(f"Unexpected persistent peer count on node {i}")
        updated_peers = [move_port(peer) for peer in peers]
        peer_ports = [int(peer.rpartition(":")[2]) for peer in updated_peers]
        if sorted(peer_ports) != [P2P_PORT_START + j for j in range(NODES) if j != i]:
            raise ValueError(f"Unexpected peer topology on node {i}")

        new_values = {
            "laddr": expected_laddr,
            "persistent_peers": ",".join(updated_peers),
        }
        changed = set()
        in_p2p = False
        lines = source.splitlines(keepends=True)
        for j, line in enumerate(lines):
            if re.match(r"^\s*\[[^\]]+\]", line):
                in_p2p = line.strip() == "[p2p]"
            if not in_p2p:
                continue
            newline = "\r\n" if line.endswith("\r\n") else "\n" if line.endswith("\n") else ""
            body = line[:-len(newline)] if newline else line
            match = re.match(r'^(\s*)(laddr|persistent_peers)(\s*=\s*)"([^"]*)"(.*)$', body)
            if match:
                prefix, key, equal, old_value, tail = match.groups()
                if key in changed:
                    raise ValueError(f"Duplicate [p2p] {key} on node {i}")
                if old_value != p2p[key]:
                    raise ValueError(f"Unrecognized P2P setting on node {i}")
                lines[j] = f'{prefix}{key}{equal}"{new_values[key]}"{tail}{newline}'
                changed.add(key)
        if changed != set(new_values):
            raise ValueError(f"Missing P2P keys on node {i}: {set(new_values) - changed}")
        revised = "".join(lines)
        parsed_revised = tomllib.loads(revised)
        if any(parsed_revised["p2p"][k] != val for k, val in new_values.items()):
            raise ValueError(f"Invalid postpatch P2P settings on node {i}")
        if parsed_revised["rpc"] != parsed["rpc"]:
            raise ValueError(f"RPC configuration changed unexpectedly on node {i}")
        planned.append((path, revised))
    for path, revised in planned:
        if path.read_text() != revised:
            path.write_text(revised)
    print("All four isolated validator P2P ports set to 37656-37659; RPC ports unchanged")


def genesis_paths(out: Path):
    return [out / f"node{i}" / "evmd" / "config" / "genesis.json" for i in range(NODES)]


def verify(out: Path, check_toml=True, require_block_profile=True) -> dict:
    paths = genesis_paths(out)
    bytes_list = [p.read_bytes() for p in paths]
    if len(set(bytes_list)) != 1:
        raise ValueError("The four validator genesis files differ")
    g = json.loads(bytes_list[0])
    s = g["app_state"]
    if g["chain_id"] != CHAIN_ID:
        raise ValueError("Unexpected Cosmos chain ID")
    block = consensus_block_params(g) if require_block_profile else None
    if require_block_profile and str(block.get("max_gas")) != str(BLOCK_MAX_GAS):
        raise ValueError("Genesis must set 30 million gas per block")
    for mod, path in (("staking", "bond_denom"), ("evm", "evm_denom"), ("mint", "mint_denom")):
        if s[mod]["params"][path] != DENOM:
            raise ValueError(f"{mod} is not denominated in native YES")
    issuance = s.get("yokefellow_yes")
    if issuance is not None:
        if not isinstance(issuance, dict) or not known_genesis_account(s, issuance.get("treasury")):
            raise ValueError("Native reward treasury missing from genesis accounts")
        if s["distribution"]["params"]["community_tax"] != "0.000000000000000000":
            raise ValueError("Native rewards require zero additional community tax")
    exchange = s.get("yokefellow_exchange")
    metadata = [native_yes_metadata()] + ([test_usd_metadata()] if exchange else [])
    if s["bank"]["denom_metadata"] != metadata:
        raise ValueError("Wrong bank YES metadata")
    if s["erc20"].get("token_pairs") != [{
        "contract_owner": 1, "erc20_address": NATIVE_ERC20,
        "denom": DENOM, "enabled": True,
    }]:
        raise ValueError("Native EVM token pair is not YES")
    if not s["feemarket"]["params"]["no_base_fee"]:
        raise ValueError("Unapproved base-fee burning is enabled")
    if any(s["mint"]["params"][k] != "0.000000000000000000"
           for k in ("inflation_min", "inflation_max", "inflation_rate_change")):
        raise ValueError("Unapproved inflation is enabled")
    for key in ("params", "deposit_params"):
        for field in ("min_deposit", "expedited_min_deposit"):
            for coin in (s["gov"].get(key) or {}).get(field, []) or []:
                if coin["denom"] != DENOM:
                    raise ValueError("Governance deposits do not use native YES")
    balances = s["bank"]["balances"]
    expected_coins = [{"denom": DENOM, "amount": str(TEST_ACCOUNT_YOKES)}]
    expected_supply = [{"denom": DENOM, "amount": str(NODES * TEST_ACCOUNT_YOKES)}]
    if exchange:
        expected_coins.append({"denom": TEST_USD_DENOM, "amount": str(TEST_USD_ATOMS)})
        expected_supply.append({"denom": TEST_USD_DENOM, "amount": str(NODES * TEST_USD_ATOMS)})
        expected_coins.sort(key=lambda coin: coin["denom"])
        expected_supply.sort(key=lambda coin: coin["denom"])
        if EXCHANGE not in s["evm"]["params"]["active_static_precompiles"]:
            raise ValueError("Exchange precompile not enabled")
        config = exchange.get("Config", {})
        authority, treasury = config.get("authority"), config.get("treasury")
        validator_addresses = {b["address"] for b in balances}
        # Read-only verification of historical disposable fixtures remains
        # supported; generation never selects a validator as an authority.
        legacy = exchange == {"Config": {"authority": balances[0]["address"], "treasury": balances[0]["address"]}}
        explicit = (set(exchange) == {"Config"} and set(config) == {"authority", "treasury"}
                    and authority != treasury and authority not in validator_addresses
                    and treasury not in validator_addresses
                    and known_genesis_account(s, authority) and known_genesis_account(s, treasury)
                    and (issuance is None or issuance.get("treasury") == treasury))
        if not (legacy or explicit):
            raise ValueError("Unexpected local exchange authority")
    if len(balances) != NODES or any(b["coins"] != expected_coins for b in balances):
        raise ValueError("Unexpected local-only YES allocations")
    if s["bank"]["supply"] != expected_supply:
        raise ValueError("Supply does not equal four allocated validator balances")
    txs = s["genutil"]["gen_txs"]
    validator_msgs = [msg for tx in txs for msg in tx.get("body", {}).get("messages", [])
                      if msg.get("@type", "").endswith("MsgCreateValidator")]
    if len(txs) != NODES or len(validator_msgs) != NODES or any(
        msg.get("value", {}).get("denom") != DENOM for msg in validator_msgs
    ):
        raise ValueError("Validator genesis transactions are missing or not native YES")
    if check_toml:
        for i in range(NODES):
            app = tomllib.loads((out / f"node{i}/evmd/config/app.toml").read_text())
            if int(app.get("evm", {}).get("evm-chain-id", -1)) != EVM_ID:
                raise ValueError(f"Node {i} does not configure EVM chain ID {EVM_ID}")
            if DENOM not in app.get("minimum-gas-prices", ""):
                raise ValueError(f"Node {i} gas pricing is not in yoke")
            comet = tomllib.loads((out / f"node{i}/evmd/config/config.toml").read_text())
            if comet.get("mempool", {}).get("type") != "app":
                raise ValueError(f"Node {i} requires CometBFT mempool.type = app")
            if require_block_profile:
                consensus = comet.get("consensus", {})
                if consensus.get("timeout_commit") != BLOCK_COMMIT_TIMEOUT:
                    raise ValueError(f"Node {i} requires a five-second commit timeout")
                if consensus.get("create_empty_blocks") is not True or consensus.get("create_empty_blocks_interval") != "0s":
                    raise ValueError(f"Node {i} must produce empty blocks without extra delay")
            if not comet.get("rpc", {}).get("laddr", "").endswith(f":{RPC_PORT_START + i}"):
                raise ValueError(f"Node {i} has unexpected CometBFT RPC port")
            if not comet.get("p2p", {}).get("laddr", "").endswith(f":{P2P_PORT_START + i}"):
                raise ValueError(f"Node {i} P2P port conflicts with RPC range")
            peers = comet.get("p2p", {}).get("persistent_peers", "").split(",")
            if sorted(int(peer.rpartition(":")[2]) for peer in peers) != [
                P2P_PORT_START + j for j in range(NODES) if j != i
            ]:
                raise ValueError(f"Node {i} has incorrect P2P peer addresses")
    return {
        "passed": True, "cosmos_chain_id": CHAIN_ID, "evm_chain_id": EVM_ID,
        "native_denom": DENOM, "genesis_sha256": hashlib.sha256(bytes_list[0]).hexdigest(),
        "validators": len(txs), "test_supply_yoke": str(NODES * TEST_ACCOUNT_YOKES),
        "block_max_gas": int(block["max_gas"]) if block is not None else None,
        "block_max_bytes": str(block.get("max_bytes")) if block is not None else None,
        "commit_timeout": BLOCK_COMMIT_TIMEOUT if check_toml and require_block_profile else None,
        "empty_blocks": True if check_toml and require_block_profile else None,
        "inflation_enabled": False, "base_fee_burn_enabled": False,
        "native_reward_policy_enabled": issuance is not None,
        "reward_treasury": issuance.get("treasury") if issuance is not None else None,
        "exchange_authority": exchange["Config"]["authority"] if exchange else None,
        "exchange_treasury": exchange["Config"]["treasury"] if exchange else None,
        "additional_community_tax": s.get("distribution", {}).get("params", {}).get("community_tax"),
        "staking_unbonding_time": s["staking"]["params"].get("unbonding_time"),
        "randomness_verifier_enabled": RANDOMNESS_VERIFIER in s["evm"]["params"].get("active_static_precompiles", []),
        "governance_periods": {k: s["gov"]["params"].get(k) for k in FAST_GOVERNANCE},
    }


def test_usd_metadata():
    return {
        "description": "Unbacked disposable development quote asset; not USD or USDC.",
        "denom_units": [{"denom": TEST_USD_DENOM, "exponent": 0, "aliases": []},
                        {"denom": "tUSD", "exponent": 6, "aliases": []}],
        "base": TEST_USD_DENOM, "display": "tUSD",
        "name": "Test USD (unbacked)", "symbol": "tUSD",
        "uri": "", "uri_hash": "",
    }


def generate(binary: Path, out: Path, enable_test_issuance=False, enable_test_exchange=False, fast_governance=False, enable_test_randomness=False, admin=None, treasury=None):
    if enable_test_issuance or enable_test_exchange:
        authority_accounts(admin, treasury)
    elif admin is not None or treasury is not None:
        raise ValueError("Authority addresses require issuance or exchange activation")
    if not binary.is_file():
        raise ValueError(f"Build the isolated evmd binary first: {binary}")
    if out.exists():
        raise ValueError(f"Refusing to overwrite generated chain data: {out}")
    out.parent.mkdir(parents=True, exist_ok=True)
    run(str(binary), "testnet", "init-files", "--validator-count", str(NODES),
        "--output-dir", str(out), "--chain-id", CHAIN_ID,
        "--minimum-gas-prices", "0.000006yoke", "--keyring-backend", "test", "--single-host",
        "--commit-timeout", BLOCK_COMMIT_TIMEOUT,
        "--config-changes", "consensus.create_empty_blocks=true,consensus.create_empty_blocks_interval=0s")
    originals = [json.loads(p.read_text()) for p in genesis_paths(out)]
    if any(g != originals[0] for g in originals):
        raise ValueError("Generated genesis files differ before customization")
    updated = customize(originals[0], fast_governance=fast_governance)
    if enable_test_issuance or enable_test_exchange:
        authority, treasury_bank = configure_authority_accounts(updated, admin, treasury)
    if enable_test_issuance:
        configure_test_rewards(updated, treasury_bank)
        print(f"Explicit issuance treasury: {treasury_bank}")
    if enable_test_exchange:
        state = updated["app_state"]
        state["yokefellow_exchange"] = {"Config": {"authority": authority, "treasury": treasury_bank}}
        state["evm"]["params"]["active_static_precompiles"] = sorted(
            set(state["evm"]["params"]["active_static_precompiles"] + [EXCHANGE]))
        state["bank"]["denom_metadata"].append(test_usd_metadata())
        for balance in state["bank"]["balances"]:
            balance["coins"].append({"denom": TEST_USD_DENOM, "amount": str(TEST_USD_ATOMS)})
            balance["coins"].sort(key=lambda coin: coin["denom"])
        state["bank"]["supply"].append({"denom": TEST_USD_DENOM, "amount": str(NODES * TEST_USD_ATOMS)})
        state["bank"]["supply"].sort(key=lambda coin: coin["denom"])
        print(f"Disposable exchange authority: {authority}")
    if enable_test_randomness:
        params = updated['app_state']['evm']['params']
        params['active_static_precompiles'] = sorted(set(params['active_static_precompiles'] + [RANDOMNESS_VERIFIER]))
    for p in genesis_paths(out):
        p.write_text(json.dumps(updated, sort_keys=True, indent=2) + "\n")
    configure_mempool(out)
    configure_ports(out)
    result = verify(out)
    if enable_test_randomness and not result["randomness_verifier_enabled"]:
        raise ValueError("Randomness verifier not enabled")
    for i in range(NODES):
        run(str(binary), "genesis", "validate-genesis", "--home", str(out / f"node{i}/evmd"))
    (out / "native-yes-verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest="command", required=True)
    p = cmd.add_parser("fork")
    p.add_argument("--upstream", type=Path, default=Path.home() / "cosmos-evm")
    p.add_argument("--target", type=Path, default=Path(__file__).resolve().parents[1] / ".sandbox/yokefellow-yokes")
    p.add_argument("--resume", action="store_true", help="Resume only an existing, pinned, isolated partial worktree")
    p = cmd.add_parser("genesis")
    p.add_argument("--binary", type=Path, default=Path(__file__).resolve().parents[1] / ".sandbox/yokefellow-yokes/build/evmd")
    p.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / ".sandbox/native-yes-yokes")
    p.add_argument("--enable-test-issuance", action="store_true", help="Enable issuance with explicit treasury")
    p.add_argument("--admin", help="Explicit Ethereum administrator address (separate from validators)")
    p.add_argument("--treasury", help="Explicit Ethereum treasury address (separate from validators)")
    p.add_argument("--enable-test-exchange", action="store_true", help="Enable native exchange with unbacked development tUSD")
    p.add_argument("--fast-governance", action="store_true", help="Disposable devnet only: 5-minute standard and 1-minute expedited votes")
    p.add_argument("--enable-test-randomness", action="store_true", help="Enable native BLS verifier on disposable genesis")
    p = cmd.add_parser("verify")
    p.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / ".sandbox/native-yes-yokes")
    p = cmd.add_parser("configure-mempool", help="Fix existing verified native YES validator configurations")
    p.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / ".sandbox/native-yes-yokes")
    p = cmd.add_parser("configure-ports", help="Safely fix isolated four-node P2P/RPC port conflicts")
    p.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / ".sandbox/native-yes-yokes")
    args = parser.parse_args()
    try:
        if args.command == "fork":
            fork(args.upstream.resolve(), args.target.resolve(), resume=args.resume)
        elif args.command == "genesis":
            generate(args.binary.resolve(), args.output.resolve(), args.enable_test_issuance, args.enable_test_exchange, args.fast_governance, args.enable_test_randomness, args.admin, args.treasury)
        elif args.command == "configure-mempool":
            configure_mempool(args.output.resolve())
            print(json.dumps(verify(args.output.resolve(), check_toml=False, require_block_profile=False), indent=2))
        elif args.command == "configure-ports":
            configure_ports(args.output.resolve())
            print(json.dumps(verify(args.output.resolve(), require_block_profile=False), indent=2))
        else:
            print(json.dumps(verify(args.output.resolve()), indent=2))
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Native YES preparation failed: {exc}\n")


if __name__ == "__main__":
    main()

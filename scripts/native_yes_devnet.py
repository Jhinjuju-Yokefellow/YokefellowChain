#!/usr/bin/env python3
"""Isolated native-YES Cosmos EVM devnet preparation (never modifies upstream)."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import tomllib

PIN = "b700a9e3c674efde774304da7528bc75c6652582"
CHAIN_ID = "yokefellow-dev-1"
EVM_ID = 84532026
DENOM = "ayes"
TOKEN = "YES"
NODES = 4
NATIVE_ERC20 = "0xEeeeeEeeeEeEeeEeEeEeeEEEeeeeEeeeeeeeEEeE"
# Strictly disposable 1,000 YES per locally-generated validator account. No public issuance.
TEST_ACCOUNT_AYES = 1000 * 10**18


def run(*args):
    subprocess.run(args, check=True)


def replace_once(path: Path, old: str, new: str, count: int = 1):
    source = path.read_text()
    found = source.count(old)
    if found != count:
        raise ValueError(f"Pinned source drift at {path}: expected {count} occurrences, found {found}: {old!r}")
    path.write_text(source.replace(old, new))


def fork(upstream: Path, target: Path):
    if not (upstream / ".git").exists():
        raise ValueError("Expected a local git checkout of pinned cosmos/evm")
    actual = subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip()
    if actual != PIN:
        raise ValueError(f"Upstream must be pinned to {PIN}; received {actual}")
    if target.exists():
        raise ValueError(f"Refusing to overwrite an existing fork: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    run("git", "-C", str(upstream), "worktree", "add", "--detach", str(target), PIN)

    bech = target / "evmd/config/bech32.go"
    root = target / "evmd/cmd/evmd/cmd/root.go"
    testnet = target / "evmd/cmd/evmd/cmd/testnet.go"
    replace_once(bech, 'Bech32Prefix = "cosmos"', 'Bech32Prefix = "yoke"')
    replace_once(root, '\t"github.com/cosmos/evm/x/vm/types"\n', '')
    replace_once(root,
                 'config.InitAppConfig(types.DefaultEVMExtendedDenom, types.DefaultEVMChainID)',
                 'config.InitAppConfig("ayes", 84532026)')
    replace_once(testnet, 'const TEST_DENOM = "atest"', 'const TEST_DENOM = "ayes"')
    replace_once(testnet, 'evmCfg.EVMChainID = evmtypes.DefaultEVMChainID',
                 'evmCfg.EVMChainID = 84532026')
    replace_once(testnet, 'fmt.Sprintf("0.000006%s", sdk.DefaultBondDenom)',
                 'fmt.Sprintf("0.000006%s", TEST_DENOM)')
    replace_once(testnet, 'sdk.NewCoin(sdk.DefaultBondDenom, valTokens)',
                 'sdk.NewCoin(TEST_DENOM, valTokens)')
    replace_once(testnet,
                 'accTokens := sdk.TokensFromConsensusPower(1000, sdk.DefaultPowerReduction)',
                 'accTokens := math.NewIntWithDecimal(1_000, 18)', count=2)
    replace_once(testnet,
                 'accStakingTokens := sdk.TokensFromConsensusPower(500, sdk.DefaultPowerReduction)\n',
                 '', count=2)
    replace_once(testnet,
                 'sdk.NewCoin(TEST_DENOM, accTokens),\n\t\t\tsdk.NewCoin(sdk.DefaultBondDenom, accStakingTokens),',
                 'sdk.NewCoin(TEST_DENOM, accTokens),', count=1)
    replace_once(testnet,
                 'sdk.NewCoin(TEST_DENOM, accTokens),\n\t\tsdk.NewCoin(sdk.DefaultBondDenom, accStakingTokens),',
                 'sdk.NewCoin(TEST_DENOM, accTokens),', count=1)
    replace_once(testnet,
                 '\t\tif i == 0 {\n\t\t\tbals, accs := addExtraAccounts(kb, algo)\n\t\t\tgenBalances = append(genBalances, bals...)\n\t\t\tgenAccounts = append(genAccounts, accs...)\n\t\t}\n',
                 '')
    # Validator messages are signed in ayes; fix staking *before* collecting gentxs.
    replace_once(testnet,
                 'appGenState := mbm.DefaultGenesis(clientCtx.Codec)\n',
                 'appGenState := mbm.DefaultGenesis(clientCtx.Codec)\n'
                 '\tvar stakingGenesis stakingtypes.GenesisState\n'
                 '\tclientCtx.Codec.MustUnmarshalJSON(appGenState[stakingtypes.ModuleName], &stakingGenesis)\n'
                 '\tstakingGenesis.Params.BondDenom = TEST_DENOM\n'
                 '\tappGenState[stakingtypes.ModuleName] = clientCtx.Codec.MustMarshalJSON(&stakingGenesis)\n')
    replace_once(testnet,
                 'bankGenState.DenomMetadata = append(bankGenState.DenomMetadata, evmnetwork.GenerateBankGenesisMetadata(evmtypes.DefaultEVMChainID)...)',
                 'bankGenState.DenomMetadata = nil // Canonical native YES metadata installed after init-files')
    replace_once(testnet, '\tevmnetwork "github.com/cosmos/evm/testutil/integration/evm/network"\n', '')
    # Independent local ports, avoiding upstream baseline and Anvil.
    for old, new in (
        ("sdkRPCPort  = 26657", "sdkRPCPort  = 36657"),
        ("sdkAPIPort  = 1317", "sdkAPIPort  = 2317"),
        ("sdkGRPCPort = 9090", "sdkGRPCPort = 19090"),
        ("evmJSONRPC         = 8545", "evmJSONRPC         = 28545"),
        ("evmJSONRPCWS       = 8546", "evmJSONRPCWS       = 28546"),
        ("evmJSONRPCMetrics  = 6065", "evmJSONRPCMetrics  = 16065"),
        ("evmGethMetricsPort = 8100", "evmGethMetricsPort = 18100"),
        ("p2pPortStart = 16656", "p2pPortStart = 36656"),
    ):
        replace_once(testnet, old, new)
    run("gofmt", "-w", str(bech), str(root), str(testnet))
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
        "name": "Yokefellow Empowerment Shekel (local test)",
        "symbol": TOKEN,
        "uri": "",
        "uri_hash": "",
    }


def customize(genesis: dict) -> dict:
    g = copy.deepcopy(genesis)
    if g.get("chain_id") != CHAIN_ID:
        raise ValueError(f"Wrong chain ID in generated genesis: {g.get('chain_id')}")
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


def genesis_paths(out: Path):
    return [out / f"node{i}" / "evmd" / "config" / "genesis.json" for i in range(NODES)]


def verify(out: Path, check_toml=True) -> dict:
    paths = genesis_paths(out)
    bytes_list = [p.read_bytes() for p in paths]
    if len(set(bytes_list)) != 1:
        raise ValueError("The four validator genesis files differ")
    g = json.loads(bytes_list[0])
    s = g["app_state"]
    if g["chain_id"] != CHAIN_ID:
        raise ValueError("Unexpected Cosmos chain ID")
    for mod, path in (("staking", "bond_denom"), ("evm", "evm_denom"), ("mint", "mint_denom")):
        if s[mod]["params"][path] != DENOM:
            raise ValueError(f"{mod} is not denominated in native YES")
    if s["bank"]["denom_metadata"] != [native_yes_metadata()]:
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
            for coin in s["gov"].get(key, {}).get(field, []):
                if coin["denom"] != DENOM:
                    raise ValueError("Governance deposits do not use native YES")
    balances = s["bank"]["balances"]
    if len(balances) != NODES or any(
        len(b["coins"]) != 1 or b["coins"][0]["denom"] != DENOM
        or int(b["coins"][0]["amount"]) != TEST_ACCOUNT_AYES
        for b in balances
    ):
        raise ValueError("Unexpected local-only YES allocations")
    if s["bank"]["supply"] != [{"denom": DENOM, "amount": str(NODES * TEST_ACCOUNT_AYES)}]:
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
                raise ValueError(f"Node {i} gas pricing is not in ayes")
    return {
        "passed": True, "cosmos_chain_id": CHAIN_ID, "evm_chain_id": EVM_ID,
        "native_denom": DENOM, "genesis_sha256": hashlib.sha256(bytes_list[0]).hexdigest(),
        "validators": len(txs), "test_supply_ayes": str(NODES * TEST_ACCOUNT_AYES),
        "inflation_enabled": False, "base_fee_burn_enabled": False,
    }


def generate(binary: Path, out: Path):
    if not binary.is_file():
        raise ValueError(f"Build the isolated evmd binary first: {binary}")
    if out.exists():
        raise ValueError(f"Refusing to overwrite generated chain data: {out}")
    out.parent.mkdir(parents=True, exist_ok=True)
    run(str(binary), "testnet", "init-files", "--validator-count", str(NODES),
        "--output-dir", str(out), "--chain-id", CHAIN_ID,
        "--minimum-gas-prices", "0.000006ayes", "--keyring-backend", "test", "--single-host")
    originals = [json.loads(p.read_text()) for p in genesis_paths(out)]
    if any(g != originals[0] for g in originals):
        raise ValueError("Generated genesis files differ before customization")
    updated = customize(originals[0])
    for p in genesis_paths(out):
        p.write_text(json.dumps(updated, sort_keys=True, indent=2) + "\n")
    result = verify(out)
    for i in range(NODES):
        run(str(binary), "genesis", "validate-genesis", "--home", str(out / f"node{i}/evmd"))
    (out / "native-yes-verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest="command", required=True)
    p = cmd.add_parser("fork")
    p.add_argument("--upstream", type=Path, default=Path.home() / "cosmos-evm")
    p.add_argument("--target", type=Path, default=Path(__file__).resolve().parents[1] / ".sandbox/yokefellow-evm")
    p = cmd.add_parser("genesis")
    p.add_argument("--binary", type=Path, default=Path(__file__).resolve().parents[1] / ".sandbox/yokefellow-evm/build/evmd")
    p.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / ".sandbox/native-yes-genesis")
    p = cmd.add_parser("verify")
    p.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / ".sandbox/native-yes-genesis")
    args = parser.parse_args()
    try:
        if args.command == "fork":
            fork(args.upstream.resolve(), args.target.resolve())
        elif args.command == "genesis":
            generate(args.binary.resolve(), args.output.resolve())
        else:
            print(json.dumps(verify(args.output.resolve()), indent=2))
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Native YES preparation failed: {exc}\n")


if __name__ == "__main__":
    main()

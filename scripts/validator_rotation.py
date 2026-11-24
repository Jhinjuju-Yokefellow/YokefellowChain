#!/usr/bin/env python3
"""Non-destructive fifth-node onboarding and validator rotation checks for local YES.

Never signs a transaction, resets a validator, or edits the four existing homes.
All keys, node data and validator manifests remain in the ignored .sandbox tree.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tomllib
import urllib.error
import urllib.request

import native_yes_devnet as native

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASE = ROOT / ".sandbox/native-yes-genesis-v2"
DEFAULT_BINARY = ROOT / ".sandbox/yokefellow-evm/build/evmd"
NEW_INDEX = 4
RPC = tuple(f"http://127.0.0.1:{native.RPC_PORT_START + i}" for i in range(NEW_INDEX + 1))
SUPPLY_FELLOWS = 4000 * 10**18
EXPECTED_GENESIS_SHA256 = "522eefb8d2d5c17b8e1311d9965232693f817dae0602a1a8f4aa939c908b4065"
MAXIMUM_INITIAL_BOND_FELLOWS = 100 * 10**18  # Up to the actual 100-YES original genesis bond; never exceed it.
PORTS = {
    ("api", "address"): (2320, 2321),
    ("grpc", "address"): (19093, 19094),
    ("json-rpc", "address"): (28575, 28585),
    ("json-rpc", "ws-address"): (28576, 28586),
    ("json-rpc", "metrics-address"): (16095, 16105),
    ("evm", "geth-metrics-address"): (18130, 18140),
}


def read_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=8) as reply:
        return json.load(reply)


def call_json(*args: str) -> dict:
    completed = subprocess.run(args, check=True, text=True, capture_output=True)
    try:
        return json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise ValueError(f"CLI did not return JSON for {args[1:4]!r}: {completed.stdout[:150]}") from exc


def baseline(base: Path) -> tuple[str, dict]:
    result = native.verify(base)
    if not result["passed"] or result["cosmos_chain_id"] != native.CHAIN_ID:
        raise ValueError("Four-validator native YES genesis did not verify")
    current_genesis = json.loads((base / "node0/evmd/config/genesis.json").read_text())
    genesis_sha = result["genesis_sha256"]
    if genesis_sha != EXPECTED_GENESIS_SHA256:
        raise ValueError("Genesis hash differs from the live-verified yokefellow-dev-1 chain; refusing to continue")
    if int(result["test_supply_fellow"]) != SUPPLY_FELLOWS:
        raise ValueError("Unrecognized four-validator test YES supply")
    return genesis_sha, current_genesis


def test_bond_fellow(genesis: dict) -> int:
    bonds = []
    for tx in genesis["app_state"]["genutil"]["gen_txs"]:
        for msg in tx.get("body", {}).get("messages", []):
            if msg.get("@type", "").endswith("MsgCreateValidator"):
                value = msg["value"]
                if value["denom"] != native.DENOM:
                    raise ValueError("Genesis validator bonds are not native YES")
                bonds.append(int(value["amount"]))
    if len(bonds) != NEW_INDEX or len(set(bonds)) != 1:
        raise ValueError("Genesis validators have unexpected or differing initial self-bonds")
    amount = bonds[0]
    if not 0 < amount <= MAXIMUM_INITIAL_BOND_FELLOWS:
        raise ValueError(f"Genesis bond {amount} fellow is outside the approved 1..{MAXIMUM_INITIAL_BOND_FELLOWS} test bounds")
    return amount


def original_valopers(genesis: dict) -> set[str]:
    original = set()
    for tx in genesis["app_state"]["genutil"]["gen_txs"]:
        for msg in tx.get("body", {}).get("messages", []):
            if msg.get("@type", "").endswith("MsgCreateValidator"):
                operator = msg.get("validator_address")
                if not isinstance(operator, str) or not re.fullmatch(
                        r"yokevaloper1[0-9a-z]{20,100}", operator):
                    raise ValueError("Missing original genesis validator operator identity")
                original.add(operator)
    if len(original) != NEW_INDEX:
        raise ValueError("Expected exactly four distinct genesis validator identities")
    return original


def live_agreement(endpoints: tuple[str, ...]) -> dict:
    rows = []
    for url in endpoints:
        status = read_json(url + "/status")["result"]
        sync = status["sync_info"]
        row = {
            "url": url,
            "node_id": status["node_info"]["id"],
            "chain_id": status["node_info"]["network"],
            "height": int(sync["latest_block_height"]),
            "catching_up": bool(sync["catching_up"]),
        }
        if row["chain_id"] != native.CHAIN_ID or row["height"] < 1 or row["catching_up"]:
            raise ValueError(f"Node is not ready for {native.CHAIN_ID}: {row}")
        if not re.fullmatch(r"[0-9a-fA-F]{40}", row["node_id"]):
            raise ValueError(f"Unexpected CometBFT node ID at {url}")
        rows.append(row)
    height = min(row["height"] for row in rows)
    hashes = [read_json(f"{row['url']}/block?height={height}")["result"]["block_id"]["hash"]
              for row in rows]
    if len(set(hashes)) != 1:
        raise ValueError(f"Nodes disagree at common height {height}: {hashes}")
    if len({row["node_id"] for row in rows}) != len(rows):
        raise ValueError("Duplicate P2P node identities detected")
    return {"height": height, "hash": hashes[0], "nodes": rows}


def update_toml(text: str, changes: dict[tuple[str, str], tuple[str, str]]) -> str:
    """Exact table/key substitutions; fail closed on unknown source or duplicate keys."""
    data = tomllib.loads(text)
    for (section, key), (old, _) in changes.items():
        obj = data if not section else data.get(section)
        if not isinstance(obj, dict) or obj.get(key) != old:
            raise ValueError(f"TOML source mismatch for [{section}].{key}: expected {old!r}")
    found = set()
    table = ""
    lines = text.splitlines(keepends=True)
    for index, line in enumerate(lines):
        table_match = re.match(r"^\s*\[([^\]]+)\]\s*(?:#.*)?$", line.strip())
        if table_match:
            table = table_match.group(1)
            continue
        match = re.match(r'^(\s*)([\w-]+)(\s*=\s*)"([^"]*)"(.*)$',
                         line.rstrip("\r\n"))
        if not match:
            continue
        indent, key, equal, old_value, suffix = match.groups()
        name = (table, key)
        if name not in changes:
            continue
        if name in found or old_value != changes[name][0]:
            raise ValueError(f"Unexpected repeated or modified TOML entry {name}")
        newline = "\r\n" if line.endswith("\r\n") else "\n" if line.endswith("\n") else ""
        lines[index] = f'{indent}{key}{equal}"{changes[name][1]}"{suffix}{newline}'
        found.add(name)
    if found != set(changes):
        raise ValueError(f"Unable to rewrite expected TOML keys: {set(changes) - found}")
    updated = "".join(lines)
    reparsed = tomllib.loads(updated)
    for (section, key), (_, new) in changes.items():
        obj = reparsed if not section else reparsed[section]
        if obj[key] != new:
            raise ValueError(f"Invalid TOML rewrite for {section}.{key}")
    return updated


def replace_port(address: str, old_port: int, new_port: int) -> tuple[str, str]:
    if not isinstance(address, str) or not address.endswith(f":{old_port}"):
        raise ValueError(f"Unexpected source address: {address!r}; expected :{old_port}")
    return address, address[:-len(str(old_port))] + str(new_port)


def candidate_path(base: Path) -> Path:
    return base / "node4" / "evmd"


def prepare(base: Path, binary: Path, check_live: bool = True) -> dict:
    """Stage a fifth node; the only new target is base/node4, never nodes 0-3."""
    if not binary.is_file():
        raise ValueError(f"Missing compiled evmd binary: {binary}")
    sha, genesis = baseline(base)
    if check_live:
        agreement = live_agreement(RPC[:4])
        peer_ids = [node["node_id"] for node in agreement["nodes"]]
    else:
        # Unit tests only. Real local preparation always requires live peers.
        raise ValueError("Live peer verification required to prepare a new node")
    target_root = base / "node4"
    stage_root = base / ".node4-preparing"
    if target_root.exists() or stage_root.exists():
        raise ValueError("Refusing to replace an existing node4 or partial staging directory")
    base = base.resolve()
    if not str(base).endswith("/.sandbox/native-yes-genesis-v2"):
        raise ValueError("Only the isolated native-yes-genesis-v2 sandbox is authorized")
    if not 0 < test_bond_fellow(genesis) <= MAXIMUM_INITIAL_BOND_FELLOWS:
        raise ValueError("Unapproved validator bond size")

    source_home = base / "node3/evmd"
    source_app = (source_home / "config/app.toml").read_text()
    source_comet = (source_home / "config/config.toml").read_text()
    app_data = tomllib.loads(source_app)
    config_data = tomllib.loads(source_comet)
    app_changes = {}
    for key, (old_port, new_port) in PORTS.items():
        section, field = key
        if section not in app_data or field not in app_data[section]:
            raise ValueError(f"Missing expected application networking setting: {section}.{field}")
        app_changes[key] = replace_port(app_data[section][field], old_port, new_port)

    peers = ",".join(f"{peer_ids[i]}@127.0.0.1:{native.P2P_PORT_START + i}"
                     for i in range(NEW_INDEX))
    conf_changes = {
        ("", "moniker"): (config_data["moniker"], "node4"),
        ("rpc", "laddr"): replace_port(config_data["rpc"]["laddr"],
                                       native.RPC_PORT_START + 3, native.RPC_PORT_START + NEW_INDEX),
        ("p2p", "laddr"): replace_port(config_data["p2p"]["laddr"],
                                       native.P2P_PORT_START + 3, native.P2P_PORT_START + NEW_INDEX),
        ("p2p", "persistent_peers"): (config_data["p2p"]["persistent_peers"], peers),
    }
    if config_data["mempool"]["type"] != "app":
        raise ValueError("Source node does not use Cosmos EVM application mempool")
    app_result = update_toml(source_app, app_changes)
    comet_result = update_toml(source_comet, conf_changes)

    stage_home = stage_root / "evmd"
    original_umask = os.umask(0o077)
    try:
        subprocess.run([str(binary), "init", "node4", "--chain-id", native.CHAIN_ID,
                        "--home", str(stage_home)], check=True, capture_output=True, text=True)
        # The new node keeps its own generated P2P and consensus private keys.
        cfg = stage_home / "config"
        if not (cfg / "node_key.json").is_file() or not (cfg / "priv_validator_key.json").is_file():
            raise ValueError("New node keys were not generated")
        shutil.copyfile(source_home / "config/genesis.json", cfg / "genesis.json")
        (cfg / "app.toml").write_text(app_result)
        (cfg / "config.toml").write_text(comet_result)
        if hashlib.sha256((cfg / "genesis.json").read_bytes()).hexdigest() != sha:
            raise ValueError("Candidate genesis differs from the verified original")
        if tomllib.loads((cfg / "config.toml").read_text())["p2p"]["persistent_peers"] != peers:
            raise ValueError("Incorrect new node P2P peer list")
        subprocess.run([str(binary), "genesis", "validate-genesis", "--home", str(stage_home)],
                       check=True, capture_output=True, text=True)
        if target_root.exists():
            raise ValueError("Target appeared while staging: refusing replacement")
        stage_root.rename(target_root)
    finally:
        os.umask(original_umask)

    return {"prepared": True, "node_home": str(candidate_path(base)),
            "genesis_sha256": sha, "cosmos_chain_id": native.CHAIN_ID,
            "rpc": RPC[4], "p2p_port": native.P2P_PORT_START + NEW_INDEX,
            "bond_fellow": str(test_bond_fellow(genesis)),
            "note": "Node4 is a full node, not yet an active validator; no existing validator modified."}


def validator_file(base: Path, binary: Path) -> dict:
    sha, genesis = baseline(base)
    home = candidate_path(base)
    conf = home / "config"
    if not (conf / "genesis.json").is_file():
        raise ValueError("Prepare node4 before generating validator.json")
    if hashlib.sha256((conf / "genesis.json").read_bytes()).hexdigest() != sha:
        raise ValueError("Candidate genesis differs from existing chain")
    key = json.loads((conf / "priv_validator_key.json").read_text())
    consensus_pubkey = key.get("pub_key", {})
    if consensus_pubkey.get("type") != "tendermint/PubKeyEd25519":
        raise ValueError("Unexpected consensus pubkey type")
    raw = base64.b64decode(consensus_pubkey["value"], validate=True)
    if len(raw) != 32:
        raise ValueError("Invalid ed25519 consensus pubkey length")
    address = subprocess.run(
        [str(binary), "keys", "show", "node4", "-a", "--home", str(home),
         "--keyring-backend", "test"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    if not re.fullmatch(r"yoke1[0-9a-z]{20,100}", address):
        raise ValueError("New validator operator account missing or incorrectly encoded")
    manifest = {
        "pubkey": {"@type": "/cosmos.crypto.ed25519.PubKey",
                   "key": consensus_pubkey["value"]},
        "amount": f"{test_bond_fellow(genesis)}fellow",
        "moniker": "yokefellow-node4",
        "website": "",
        "security": "",
        "details": "Disposable Yokefellow native YES devnet validator #5",
        "commission-rate": "0.10",
        "commission-max-rate": "0.20",
        "commission-max-change-rate": "0.01",
        "min-self-delegation": "1",
    }
    path = conf / "validator.json"
    if path.exists():
        if json.loads(path.read_text()) != manifest:
            raise ValueError("Existing validator manifest differs; refusing overwrite")
    else:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as output:
            json.dump(manifest, output, indent=2)
            output.write("\n")
    return {"prepared": True, "account": address, "validator_file": str(path),
            "self_bond_fellow": str(test_bond_fellow(genesis)),
            "note": "Validator registration NOT broadcast. Fund account and inspect manifest before signing."}


def validator_status(base: Path, binary: Path, operator: str) -> dict:
    sha, _ = baseline(base)
    if not re.fullmatch(r"yokevaloper1[0-9a-z]{20,100}", operator):
        raise ValueError("Provide a specific yokevaloper address for the new validator")
    home = candidate_path(base)
    if hashlib.sha256((home / "config/genesis.json").read_bytes()).hexdigest() != sha:
        raise ValueError("Candidate does not have the original genesis")
    agreement = live_agreement(RPC)
    query = call_json(str(binary), "query", "staking", "validators", "--node",
                      f"tcp://127.0.0.1:{native.RPC_PORT_START}", "--output", "json")
    validators = query.get("validators", [])
    matching = [v for v in validators if v.get("operator_address") == operator]
    if len(matching) != 1:
        raise ValueError("New validator not found in staking state")
    candidate = matching[0]
    if candidate.get("status") != "BOND_STATUS_BONDED" or candidate.get("jailed"):
        raise ValueError("New validator exists but is not bonded and active")
    ed = json.loads((home / "config/priv_validator_key.json").read_text())["pub_key"]["value"]
    consensus = read_json(RPC[0] + "/validators?per_page=100")["result"].get("validators", [])
    power = [int(v["voting_power"]) for v in consensus]
    matches = [v for v in consensus if v.get("pub_key", {}).get("value") == ed]
    if len(matches) != 1 or int(matches[0]["voting_power"]) <= 0:
        raise ValueError("New validator does not have voting power in the active CometBFT set")
    supply = call_json(str(binary), "query", "bank", "total", "--node",
                       f"tcp://127.0.0.1:{native.RPC_PORT_START}", "--output", "json")
    fellow = [int(coin["amount"]) for coin in supply.get("supply", [])
            if coin["denom"] == native.DENOM]
    if fellow != [SUPPLY_FELLOWS]:
        raise ValueError("Native YES total supply differs from the original 4,000 test YES")
    return {
        "passed": True, "chain_id": native.CHAIN_ID,
        "common_height": agreement["height"], "common_hash": agreement["hash"],
        "nodes": len(agreement["nodes"]), "genesis_sha256": sha,
        "validator": operator, "bond_status": candidate["status"],
        "consensus_voting_power": int(matches[0]["voting_power"]),
        "active_consensus_validators": len(consensus),
        "largest_validator_share": max(power) / sum(power) if power else None,
        "test_supply_fellow": str(fellow[0]),
        "notice": "No rotation performed; do not stop a bonded validator solely because this report passes.",
    }


def rotation_plan(base: Path, binary: Path, incoming: str, retiring: str) -> dict:
    report = validator_status(base, binary, incoming)
    _, genesis = baseline(base)
    if retiring not in original_valopers(genesis):
        raise ValueError("Retiring validator must be one of the four original genesis validators")
    if not re.fullmatch(r"yokevaloper1[0-9a-z]{20,100}", retiring) or retiring == incoming:
        raise ValueError("Specify a different bonded validator to retire")
    query = call_json(str(binary), "query", "staking", "validators", "--node",
                      f"tcp://127.0.0.1:{native.RPC_PORT_START}", "--output", "json")
    active = [v for v in query.get("validators", [])
              if v.get("status") == "BOND_STATUS_BONDED" and not v.get("jailed")]
    original = [v for v in active if v.get("operator_address") == retiring]
    if len(original) != 1 or len(active) < 5:
        raise ValueError("Five bonded validators and a known retiring operator are required")
    # This is only a plan. Validate current voting power; delegations can change since genesis.
    remaining = [v for v in active if v.get("operator_address") != retiring]
    if len(remaining) < 4:
        raise ValueError("Retirement would leave fewer than four bonded validators")
    total_bond = sum(int(v["tokens"]) for v in active)
    retiring_bond = int(original[0]["tokens"])
    if retiring_bond * 3 >= total_bond:
        raise ValueError("Refusing retirement plan: selected validator controls at least one-third of bonded voting power")
    return {
        "ready_for_manual_review": True,
        "incoming": incoming,
        "retiring": retiring,
        "active_before": len(active),
        "expected_active_after": len(remaining),
        "retiring_bonded_fellow": original[0]["tokens"],
        "retiring_share": retiring_bond / total_bond,
        "largest_current_power_fraction": report["largest_validator_share"],
        "warning": (
            "Not an automatic retirement: verify owner self-delegation, all other delegations, "
            "CometBFT voting power, liveness and full transaction receipt first. "
            "Stopping any validator with >=1/3 of voting power can halt finality; evaluate the current set."
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=DEFAULT_BASE)
    parser.add_argument("--binary", type=Path, default=DEFAULT_BINARY)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prepare", help="Add a fifth independent full-node home without genesis reset")
    commands.add_parser("validator-file", help="Prepare unsigned validator.json after node4 key is added")
    verify = commands.add_parser("verify-join", help="Verify fifth node and new bonded consensus validator")
    verify.add_argument("--operator", required=True)
    rotate = commands.add_parser("plan-retire", help="Read-only checks before retiring an original validator")
    rotate.add_argument("--incoming", required=True)
    rotate.add_argument("--retiring", required=True)
    args = parser.parse_args()
    try:
        base = args.base.resolve()
        binary = args.binary.resolve()
        if args.command == "prepare":
            output = prepare(base, binary)
        elif args.command == "validator-file":
            output = validator_file(base, binary)
        elif args.command == "verify-join":
            output = validator_status(base, binary, args.operator)
        else:
            output = rotation_plan(base, binary, args.incoming, args.retiring)
        print(json.dumps(output, indent=2))
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError,
            urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
        print(json.dumps({"passed": False, "error": str(error)}, indent=2), file=sys.stderr)
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()

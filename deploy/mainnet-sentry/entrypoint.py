"""Non-voting mainnet sentry. Never use a validator wallet or consensus key here."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import shutil
import subprocess
import sys
import urllib.request

sys.path.insert(0, "/opt/yokefellow/deploy/node")
import node

BASE = Path("/data/yokefellow")
HOME = BASE / "node"
BIN = Path("/opt/yokefellow/evmd")
CHAIN = "yokefellow-1"
BINARY_HASH = "417a0ef47be5ea4a3ae317a99518550f680d9db2c5b38de342aa5fbf39ac311d"

def run(*args, **kwargs):
    return subprocess.run([str(a) for a in args], check=True, **kwargs)

MIN_FREE_BYTES = 10 * 1024**3

def check_upgrade(home):
    # This image is pinned to the genesis release; no automatic upgrade.
    if (home / "data" / "upgrade-info.json").exists():
        raise RuntimeError("Scheduled upgrade marker present; reviewed replacement image required")

def check_fresh(home):
    data = home / "data"
    state = json.loads((data / "priv_validator_state.json").read_text())
    if str(state.get("height")) != "0" or any(p.name != "priv_validator_state.json" for p in data.iterdir()):
        raise RuntimeError("Unapproved existing chain state; refusing genesis replacement")

def check_space(base):
    if shutil.disk_usage(base).free < MIN_FREE_BYTES:
        raise RuntimeError("At least 10 GiB free storage required for unpruned activation")

def peer_config(env, node_id):
    peers = env["YF_PERSISTENT_PEERS"].split(",")
    ids = node.peer_ids(peers)
    hidden = env["YF_PRIVATE_PEER_IDS"].split(",")
    if not hidden or any(not re.fullmatch(r"[a-f0-9]{40}", x) for x in hidden) or len(set(hidden)) != len(hidden):
        raise ValueError("Distinct protected validator peer IDs required")
    if node_id in ids or node_id in hidden:
        raise ValueError("Sentry cannot peer with or hide itself")
    if set(ids) & set(hidden):
        raise ValueError("Use public sentry peers, not protected validator dial addresses")
    external = env["YF_EXTERNAL_ADDRESS"]
    if not re.fullmatch(r"[A-Za-z0-9.-]+:[0-9]{1,5}", external) or not 1 <= int(external.rsplit(":", 1)[1]) <= 65535:
        raise ValueError("Valid public TCP proxy address required")
    if any(p.split("@", 1)[1].lower() == external.lower() for p in peers):
        raise ValueError("Sentry cannot dial its own advertised address")
    gas = env["YF_MIN_GAS_PRICES"]
    if not re.fullmatch(r"[0-9]+(?:[.][0-9]{1,18})?yoke", gas) or not any(c in "123456789" for c in gas[:-4]):
        raise ValueError("Positive native minimum gas price required")
    return argparse.Namespace(role="sentry", peer=peers, private_peer_id=hidden,
                              sentry_ip=[], external_address=external, evm_chain_id=9653,
                              min_gas_prices=gas, bootstrap_local=False)

def check_nonvoting(home, genesis):
    # Reject any accidental use of a genesis validator signing key.
    key = json.loads((home / "config" / "priv_validator_key.json").read_text())["pub_key"]["value"]
    def contains(value):
        if isinstance(value, dict):
            return any(contains(v) for v in value.values())
        if isinstance(value, list):
            return any(contains(v) for v in value)
        return value == key
    if contains(genesis):
        raise RuntimeError("Sentry consensus public key appears in genesis; refusing to start")

def main():
    os.umask(0o077)
    lock = (BASE / "node.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    node.require_hash(BIN, BINARY_HASH)
    if not HOME.exists():
        run(BIN, "init", "yf-sentry-2", "--chain-id", CHAIN, "--home", HOME, stdout=subprocess.DEVNULL)
    for name in ("node_key.json", "priv_validator_key.json", "genesis.json"):
        if not (HOME / "config" / name).is_file():
            raise RuntimeError("Incomplete persistent identity; do not regenerate automatically")
    node_id = run(BIN, "comet", "show-node-id", "--home", HOME, capture_output=True, text=True).stdout.strip()
    if not re.fullmatch(r"[a-f0-9]{40}", node_id):
        raise RuntimeError("Unexpected node ID")
    print("PUBLIC_SENTRY_NODE_ID=" + node_id, flush=True)
    if os.environ.get("YF_START_APPROVED") != "YES":
        print("PREPARED ONLY: waiting for approved genesis and peers; no consensus or public listener", flush=True)
        while True:
            signal.pause()
    check_upgrade(HOME)
    check_space(BASE)
    args = peer_config(os.environ, node_id)
    expected = os.environ["YF_GENESIS_SHA256"].lower()
    if not re.fullmatch(r"[a-f0-9]{64}", expected):
        raise ValueError("Invalid approved genesis digest")
    genesis = HOME / "config" / "genesis.json"
    marker = BASE / "approved-genesis.sha256"
    if marker.exists():
        if marker.read_text().strip() != expected:
            raise RuntimeError("Genesis change forbidden for existing node state")
        node.require_hash(genesis, expected)
    else:
        check_fresh(HOME)
        url = os.environ["YF_GENESIS_URL"]
        if not url.startswith("https://"):
            raise ValueError("HTTPS genesis URL required")
        with urllib.request.urlopen(url, timeout=30) as response:
            if not response.geturl().startswith("https://"):
                raise ValueError("Insecure genesis redirect")
            raw = response.read(8_000_001)
        if len(raw) > 8_000_000 or hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("Genesis size or checksum mismatch")
        g = json.loads(raw)
        if g.get("chain_id") != CHAIN:
            raise ValueError("Wrong chain ID")
        check_nonvoting(HOME, g)
        node.atomic(genesis, raw.decode("utf-8"), 0o600)
        run(BIN, "genesis", "validate-genesis", "--home", HOME)
        node.atomic(marker, expected + "\n", 0o600)
    g = json.loads(genesis.read_text())
    if g.get("chain_id") != CHAIN:
        raise ValueError("Wrong chain ID")
    check_nonvoting(HOME, g)
    node.configure(HOME, args, g)
    check_upgrade(HOME)
    node.require_hash(genesis, expected)
    node.require_hash(BIN, BINARY_HASH)
    # Railway routes only the P2P port. All RPC/API listeners are disabled or loopback.
    print("Approved genesis verified; starting non-voting sentry", flush=True)
    os.set_inheritable(lock.fileno(), True)
    os.execv(str(BIN), [str(BIN), "start", "--home", str(HOME), "--chain-id", CHAIN, "--minimum-gas-prices", args.min_gas_prices])

if __name__ == "__main__":
    main()

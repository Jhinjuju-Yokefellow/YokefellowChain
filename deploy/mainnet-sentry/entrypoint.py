"""Non-voting mainnet sentry. Never use a validator wallet or consensus key here."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import signal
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

def main():
    os.umask(0o077)
    lock = (BASE / "node.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    node.require_hash(BIN, BINARY_HASH)
    if not HOME.exists():
        run(BIN, "init", "yf-sentry-2", "--chain-id", CHAIN, "--home", HOME)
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
        node.atomic(genesis, raw.decode("utf-8"), 0o600)
        run(BIN, "genesis", "validate-genesis", "--home", HOME)
        node.atomic(marker, expected + "\n", 0o600)
    peers = os.environ["YF_PERSISTENT_PEERS"].split(",")
    hidden = os.environ["YF_PRIVATE_PEER_IDS"].split(",")
    if not all(hidden):
        raise ValueError("Protected validator peer IDs required")
    external = os.environ["YF_EXTERNAL_ADDRESS"]
    if not external:
        raise ValueError("Public TCP proxy address required")
    gas = os.environ["YF_MIN_GAS_PRICES"]
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?yoke", gas):
        raise ValueError("Explicit native minimum gas price required")
    args = argparse.Namespace(role="sentry", peer=peers, private_peer_id=hidden,
                              sentry_ip=[], external_address=external, evm_chain_id=9653,
                              min_gas_prices=gas, bootstrap_local=False)
    node.configure(HOME, args, json.loads(genesis.read_text()))
    # Railway routes only the P2P port. All RPC/API listeners are disabled or loopback.
    print("Approved genesis verified; starting non-voting sentry", flush=True)
    os.set_inheritable(lock.fileno(), True)
    os.execv(str(BIN), [str(BIN), "start", "--home", str(HOME)])

if __name__ == "__main__":
    main()

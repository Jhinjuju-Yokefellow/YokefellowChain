"""Non-voting persistent testnet sentry or RPC. The exact release is checked at build and start."""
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
import time
import urllib.request

sys.path.insert(0, "/opt/yokefellow/deploy/node")
import node

BASE = Path("/data/yokefellow-testnet")
HOME = BASE / "node"
BIN = Path("/opt/yokefellow/evmd")
MANIFEST = BIN.parent / "manifest.json"
CHAIN = "yokefellow-testnet-1"
EVM_ID = 9653001
GAS = "100000000000yoke"
SOURCE = "e052bfaf8f2538ee8c4aa94b35ba19389e652d2e"
MIN_FREE_BYTES = 10 * 1024**3
# Containers own their network namespace, so use standard P2P/RPC ports.
# The instance name is only used by the release's testnet profile guard.
node.INSTANCE = "testnet-container"

def run(*args, **kwargs):
    return subprocess.run([str(a) for a in args], check=True, **kwargs)

def read_manifest(path):
    m = json.loads(path.read_text())
    expected = dict(status="OFFLINE_VERIFIED_CANDIDATE_NOT_LAUNCH_APPROVAL",
                    network="testnet", chain_id=CHAIN, evm_chain_id=EVM_ID,
                    architecture="linux-amd64", source_commit=SOURCE,
                    min_gas_price_atomic_yoke="100000000000")
    if any(m.get(k) != v for k, v in expected.items()) or not re.fullmatch(r"[a-f0-9]{64}", m.get("binary_sha256", "")):
        raise ValueError("Unexpected testnet release manifest")
    return m

def role_config(base, env):
    role = env.get("YF_ROLE", "sentry")
    moniker = env.get("YF_MONIKER", "yf-testnet-" + role)
    if role not in {"sentry", "rpc"} or not re.fullmatch(r"yf-testnet-[A-Za-z0-9._-]{1,48}", moniker):
        raise ValueError("Only explicitly testnet-named sentry or RPC roles allowed")
    marker = base / "identity.json"
    expected = {"chain_id": CHAIN, "role": role, "moniker": moniker}
    if marker.exists():
        if json.loads(marker.read_text()) != expected:
            raise RuntimeError("Existing volume identity/role cannot change")
    elif (base / "node").exists():
        raise RuntimeError("Unidentified existing node; preserve for review")
    else:
        node.atomic(marker, json.dumps(expected) + "\n", 0o600)
    return role, moniker

def check_upgrade(home):
    if (home / "data" / "upgrade-info.json").exists():
        raise RuntimeError("Scheduled upgrade marker present; approved replacement required")

def check_storage(base):
    if shutil.disk_usage(base).free < MIN_FREE_BYTES:
        raise RuntimeError("At least 10 GiB free storage required for unpruned node activation")

def check_fresh(home):
    data = home / "data"
    s = json.loads((data / "priv_validator_state.json").read_text())
    if str(s.get("height")) != "0" or any(p.name != "priv_validator_state.json" for p in data.iterdir()):
        raise RuntimeError("Existing chain state; refusing genesis replacement")

def peers_config(env, node_id, role):
    peers = env["YF_PERSISTENT_PEERS"].split(",")
    ids = node.peer_ids(peers)
    hidden = [s for s in env.get("YF_PRIVATE_PEER_IDS", "").split(",") if s]
    if role == "sentry" and not hidden:
        raise ValueError("Sentry requires reviewed protected validator node IDs")
    if role == "rpc" and hidden:
        raise ValueError("RPC may not receive protected validator identities")
    if len(set(hidden)) != len(hidden) or any(not re.fullmatch(r"[a-f0-9]{40}", s) for s in hidden):
        raise ValueError("Invalid protected validator identities")
    if node_id in ids or node_id in hidden or set(ids) & set(hidden):
        raise ValueError("Use only other public peers, not protected validator dial addresses")
    external = env.get("YF_EXTERNAL_ADDRESS", "")
    if not re.fullmatch(r"[A-Za-z0-9.-]+:[0-9]{1,5}", external) or not 1 <= int(external.rsplit(":", 1)[1]) <= 65535:
        raise ValueError("Public P2P TCP proxy address required")
    if any(p.split("@", 1)[1].lower() == external.lower() for p in peers):
        raise ValueError("Node cannot dial its own advertised address")
    return argparse.Namespace(role=role, peer=peers, private_peer_id=hidden,
        sentry_ip=[], external_address=external, chain_id=CHAIN, evm_chain_id=EVM_ID,
        min_gas_prices=GAS, bootstrap_local=False)

def check_nonvoting(home, genesis):
    key = json.loads((home / "config" / "priv_validator_key.json").read_text())["pub_key"]["value"]
    def contains(v):
        if isinstance(v, dict):
            return any(contains(x) for x in v.values())
        if isinstance(v, list):
            return any(contains(x) for x in v)
        return v == key
    if contains(genesis):
        raise RuntimeError("Non-voting node key appears in genesis; refusing to start")

def check_final_genesis(home, args, g):
    node.check_launch_profile(args, g)
    check_nonvoting(home, g)
    state = g["app_state"]
    metadata = state["bank"].get("denom_metadata", [])
    if not any(m.get("base") == "yoke" and m.get("symbol") == "TYES" for m in metadata):
        raise ValueError("Missing test-only TYES denomination metadata")
    txs = state["genutil"]["gen_txs"]
    if not 5 <= len(txs) <= 12 or any(not t.get("signatures") or not all(t["signatures"]) for t in txs):
        raise ValueError("Final signed founding genesis required; unsigned templates never start")

def approve_genesis(base, home, env, args):
    expected = env["YF_GENESIS_SHA256"].lower()
    if not re.fullmatch(r"[a-f0-9]{64}", expected):
        raise ValueError("Invalid approved genesis checksum")
    gpath = home / "config" / "genesis.json"
    marker = base / "approved-genesis.sha256"
    if marker.exists():
        if marker.read_text().strip() != expected:
            raise RuntimeError("Genesis cannot change on an initialized volume")
        node.require_hash(gpath, expected)
    else:
        check_fresh(home)
        url = env["YF_GENESIS_URL"]
        if not url.startswith("https://"):
            raise ValueError("HTTPS genesis URL required")
        with urllib.request.urlopen(url, timeout=30) as response:
            if not response.geturl().startswith("https://"):
                raise ValueError("Insecure genesis redirect")
            raw = response.read(8_000_001)
        if len(raw) > 8_000_000 or hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("Genesis size or checksum mismatch")
        g = json.loads(raw)
        check_final_genesis(home, args, g)
        node.atomic(gpath, raw.decode("utf-8"), 0o600)
        run(BIN, "genesis", "validate-genesis", "--home", home)
        node.atomic(marker, expected + "\n", 0o600)
    g = json.loads(gpath.read_text())
    check_final_genesis(home, args, g)
    return g

def supervise_rpc(command):
    # Both processes belong to this one RPC node. Stop both if either dies.
    procs = []
    def stop(*_):
        for p in procs:
            if p.poll() is None:
                p.terminate()
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        procs.append(subprocess.Popen(command))
        procs.append(subprocess.Popen(["nginx", "-c", "/opt/yokefellow/nginx.conf", "-g", "daemon off;"]))
        while all(p.poll() is None for p in procs):
            time.sleep(.5)
        return 1 if any(p.poll() not in (None, 0) for p in procs) else 0
    finally:
        stop()
        for p in procs:
            try:
                p.wait(timeout=15)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()

def main():
    os.umask(0o077)
    lock = (BASE / "node.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    m = read_manifest(MANIFEST)
    node.require_hash(BIN, m["binary_sha256"])
    role, moniker = role_config(BASE, os.environ)
    if not HOME.exists():
        run(BIN, "init", moniker, "--chain-id", CHAIN, "--home", HOME, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for name in ("node_key.json", "priv_validator_key.json", "genesis.json", "app.toml", "config.toml"):
        if not (HOME / "config" / name).is_file():
            raise RuntimeError("Incomplete persistent identity; never regenerate automatically")
    node.check_binary_identity(HOME, EVM_ID)
    node_id = run(BIN, "comet", "show-node-id", "--home", HOME, capture_output=True, text=True).stdout.strip()
    if not re.fullmatch(r"[a-f0-9]{40}", node_id):
        raise RuntimeError("Unexpected public node ID")
    print(f"PUBLIC_TESTNET_NODE_ID={node_id} ROLE={role} CHAIN={CHAIN}", flush=True)
    if os.environ.get("YF_START_APPROVED") != "YES":
        print("PREPARED ONLY: awaiting approved genesis and peers; no public listener or consensus", flush=True)
        while True:
            signal.pause()
    check_upgrade(HOME)
    check_storage(BASE)
    args = peers_config(os.environ, node_id, role)
    g = approve_genesis(BASE, HOME, os.environ, args)
    node.configure(HOME, args, g)
    node.require_hash(HOME / "config" / "genesis.json", os.environ["YF_GENESIS_SHA256"])
    node.require_hash(BIN, m["binary_sha256"])
    check_upgrade(HOME)
    print("Approved testnet genesis verified; starting non-voting " + role, flush=True)
    cmd = [str(BIN), "start", "--home", str(HOME), "--chain-id", CHAIN, "--minimum-gas-prices", GAS]
    if role == "rpc":
        raise SystemExit(supervise_rpc(cmd))
    os.set_inheritable(lock.fileno(), True)
    os.execv(str(BIN), cmd)

if __name__ == "__main__":
    main()

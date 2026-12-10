#!/usr/bin/env python3
"""Loopback-only independent-chain Hermes acceptance rehearsal, never mainnet."""
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import time
import tomllib
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import native_yes_devnet as native

YF = "yokefellow-relay-1"
CP = "counterparty-relay-1"
ASSET = "rehearsalusd"
TOTAL = 100_000_000
AMOUNT = 2_000_000
PROCS = []
ENV = os.environ.copy()

def run(*args, timeout=180):
    p = subprocess.run([str(x) for x in args], env=ENV, text=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    if p.returncode:
        raise RuntimeError(f"{args[0]} {args[1:3]} failed ({p.returncode}):\n{p.stdout[-4000:]}\n{p.stderr[-4000:]}")
    return p.stdout.strip()

def patch_toml(path, changes):
    lines = path.read_text().splitlines()
    section = ""
    seen = set()
    for i, line in enumerate(lines):
        match = re.match(r"^\s*\[([^\]]+)\]", line)
        if match:
            section = match[1]
        match = re.match(r"^\s*([A-Za-z0-9_-]+)\s*=", line)
        if match and (section, match[1]) in changes:
            key = (section, match[1])
            assert key not in seen, key
            lines[i] = f"{key[1]} = {json.dumps(changes[key])}"
            seen.add(key)
    assert seen == set(changes), (path, set(changes) - seen)
    result = "\n".join(lines) + "\n"
    tomllib.loads(result)
    path.write_text(result)

def wait(check, label, seconds=150):
    deadline = time.monotonic() + seconds
    error = None
    while time.monotonic() < deadline:
        for p, name in PROCS:
            if p.poll() is not None:
                raise RuntimeError(f"{name} exited unexpectedly: {p.returncode}")
        try:
            if check():
                return
        except Exception as e:
            error = e
        time.sleep(2)
    raise RuntimeError(f"Timeout: {label}; last query error: {error}")

def spawn(args, log, name):
    with log.open("w") as output:
        p = subprocess.Popen([str(x) for x in args], env=ENV,
                             stdout=output, stderr=subprocess.STDOUT)
    PROCS.append((p, name))
    return p

def stop(p):
    PROCS[:] = [(proc, name) for proc, name in PROCS if proc != p]
    p.terminate()
    try:
        p.wait(timeout=15)
    except subprocess.TimeoutExpired:
        p.kill()
        p.wait()

def rpc_status(port):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/status", timeout=5) as r:
        return json.load(r)["result"]

def prepare(binary, folder, chain, prefix, denom, rpc, grpc, p2p):
    run(binary, "testnet", "init-files", "--validator-count", "1",
        "--output-dir", folder, "--chain-id", chain,
        "--minimum-gas-prices", f"0.000006{denom}", "--keyring-backend", "test",
        "--single-host", "--commit-timeout", "5s",
        "--config-changes", "consensus.create_empty_blocks=true,consensus.create_empty_blocks_interval=0s")
    home = folder / "node0/evmd"
    address = run(binary, "keys", "show", "node0", "-a", "--keyring-backend", "test", "--home", home)
    assert address.startswith(prefix + "1"), address
    # These keys are newly generated disposable validator transaction accounts;
    # never import a real operator or validator key into Hermes.
    seed = home / "key_seed.json"
    mnemonic = folder / "disposable.mnemonic"
    mnemonic.write_text(json.loads(seed.read_text())["secret"] + "\n")
    mnemonic.chmod(0o600)
    genesis = home / "config/genesis.json"
    g = json.loads(genesis.read_text())
    assert g["chain_id"] == chain
    if chain == YF:
        native.CHAIN_ID = YF
        g = native.customize(g)
    state = g["app_state"]
    state["feemarket"]["params"]["no_base_fee"] = True
    if chain == CP:
        bank = state["bank"]
        account = next(b for b in bank["balances"] if b["address"] == address)
        assert all(c["denom"] != ASSET for c in bank["supply"])
        account["coins"].append({"denom": ASSET, "amount": str(TOTAL)})
        bank["supply"].append({"denom": ASSET, "amount": str(TOTAL)})
        account["coins"].sort(key=lambda c: c["denom"])
        bank["supply"].sort(key=lambda c: c["denom"])
    genesis.write_text(json.dumps(g, indent=2) + "\n")
    patch_toml(home / "config/config.toml", {
        ("rpc", "laddr"): f"tcp://127.0.0.1:{rpc}",
        ("rpc", "pprof_laddr"): "",
        ("p2p", "laddr"): f"tcp://127.0.0.1:{p2p}",
        ("p2p", "persistent_peers"): "",
        ("tx_index", "indexer"): "kv",
        # Cosmos EVM uses the application-managed CometBFT mempool.
        ("mempool", "type"): "app",
    })
    patch_toml(home / "config/app.toml", {
        ("grpc", "address"): f"127.0.0.1:{grpc}",
        ("grpc", "enable"): True,
        ("api", "enable"): False,
        ("json-rpc", "enable"): False,
        ("", "pruning"): "nothing",
    })
    run(binary, "genesis", "validate-genesis", "--home", home)
    # Explicitly bind BaseApp chain ID before InitChain; do not rely on home discovery.
    spawn([binary, "start", "--home", home, "--chain-id", chain], folder / "node.log", chain)
    def ready():
        s = rpc_status(rpc)
        return (s["node_info"]["network"] == chain and
                int(s["sync_info"]["latest_block_height"]) >= 3 and
                not s["sync_info"]["catching_up"])
    wait(ready, chain + " finality")
    print(f"{chain}: independent node ready, prefix={prefix}, CometBFT={rpc_status(rpc)['node_info']['version']}", flush=True)
    return {"binary": binary, "home": home, "chain": chain, "prefix": prefix,
            "denom": denom, "rpc": rpc, "grpc": grpc, "address": address,
            "mnemonic": mnemonic}

def balance(c, denom):
    data = json.loads(run(c["binary"], "query", "bank", "balances", c["address"],
                         "--node", f'tcp://127.0.0.1:{c["rpc"]}', "--home", c["home"], "-o", "json", timeout=20))
    return sum(int(x["amount"]) for x in data["balances"] if x["denom"] == denom)

def config(c, keys):
    rpc = c["rpc"]
    return f"""
[[chains]]
id = '{c["chain"]}'
type = 'CosmosSdk'
rpc_addr = 'http://127.0.0.1:{rpc}'
grpc_addr = 'http://127.0.0.1:{c["grpc"]}'
event_source = {{ mode = 'push', url = 'ws://127.0.0.1:{rpc}/websocket', batch_delay = '500ms' }}
rpc_timeout = '20s'
trusted_node = false
account_prefix = '{c["prefix"]}'
key_name = 'disposable'
key_store_folder = {json.dumps(str(keys))}
store_prefix = 'ibc'
address_type = {{ derivation = 'ethermint', proto_type = {{ pk_type = '/cosmos.evm.crypto.v1.ethsecp256k1.PubKey' }} }}
default_gas = 500000
max_gas = 5000000
gas_price = {{ price = 0.000006, denom = '{c["denom"]}' }}
gas_multiplier = 1.4
max_msg_num = 10
max_tx_size = 1048576
clock_drift = '10s'
max_block_time = '30s'
trusting_period = '7days'
trust_threshold = '2/3'
# Experimental RPC compatibility candidate; never interpreted as certified support.
compat_mode = '0.37'
[chains.packet_filter]
policy = 'allow'
list = [['transfer', 'channel-0']]
"""

def main():
    if len(sys.argv) != 4:
        raise SystemExit("Usage: rehearse.py YOKEFELLOW_BINARY COUNTERPARTY_BINARY HERMES_BINARY")
    yfbin, cpbin, hermes = [Path(x).resolve(strict=True) for x in sys.argv[1:]]
    if yfbin == cpbin:
        raise ValueError("Require separate prepared Yokefellow and upstream binaries")
    for port in (45657, 45656, 45090, 46657, 46656, 46090):
        with socket.socket() as s:
            s.bind(("127.0.0.1", port))
    with tempfile.TemporaryDirectory(prefix="yf-hermes-disposable-") as temp:
        base = Path(temp)
        os.chmod(base, 0o700)
        ENV["HOME"] = str(base)
        try:
            version = run(hermes, "version")
            print(version, flush=True)
            assert "1.13.2" in version, "Use reviewed candidate Hermes 1.13.2"
            yf = prepare(yfbin, base/"yf", YF, "yoke", "yoke", 45657, 45090, 45656)
            cp = prepare(cpbin, base/"cp", CP, "cosmos", "atest", 46657, 46090, 46656)
            cfg = base/"config.toml"
            cfg.write_text("""
[global]
log_level = 'info'
[mode.clients]
enabled = true
refresh = true
misbehaviour = true
[mode.connections]
enabled = false
[mode.channels]
enabled = false
[mode.packets]
enabled = true
clear_interval = 5
clear_on_start = true
tx_confirmation = true
""" + config(yf, base/"keys") + config(cp, base/"keys"))
            tomllib.loads(cfg.read_text())
            def h(*args):
                return run(hermes, "--config", cfg, *args, timeout=240)
            print(h("config", "validate"), flush=True)
            for c in (yf, cp):
                result = h("keys", "add", "--chain", c["chain"], "--mnemonic-file", c["mnemonic"],
                           "--hd-path", "m/44'/60'/0'/0/0")
                assert c["address"] in result, "Relayer derivation does not match funded account"
                c["mnemonic"].unlink()
            print(h("health-check"), flush=True)
            print(h("create", "channel", "--a-chain", YF, "--b-chain", CP,
                    "--a-port", "transfer", "--b-port", "transfer", "--order", "unordered",
                    "--channel-version", "ics20-1", "--new-client-connection", "--yes"), flush=True)
            # Fresh isolated genesis permits channel-0 only; confirm both ends.
            for c in (yf, cp):
                result = h("query", "channel", "end", "--chain", c["chain"], "--port", "transfer", "--channel", "channel-0")
                assert "Open" in result or "OPEN" in result, result
            voucher = "ibc/" + hashlib.sha256(f"transfer/channel-0/{ASSET}".encode()).hexdigest().upper()
            def send(src, dst, denom, amount, timeout=300):
                result = h("tx", "ft-transfer", "--src-chain", src["chain"], "--dst-chain", dst["chain"],
                           "--src-port", "transfer", "--src-channel", "channel-0", "--denom", denom,
                           "--amount", str(amount), "--receiver", dst["address"], "--timeout-seconds", str(timeout))
                assert "SendPacket" in result, result
            def clear(c):
                print(h("clear", "packets", "--chain", c["chain"], "--port", "transfer", "--channel", "channel-0"), flush=True)
            assert balance(cp, ASSET) == TOTAL and balance(yf, voucher) == 0
            send(cp, yf, ASSET, AMOUNT)
            assert balance(cp, ASSET) == TOTAL - AMOUNT and balance(yf, voucher) == 0
            # Packet sent while Hermes is offline: daemon startup must clear it.
            relay = spawn([hermes, "--config", cfg, "start"], base/"relay.log", "Hermes")
            wait(lambda: balance(yf, voucher) == AMOUNT, "offline packet recovery")
            stop(relay)
            clear(cp)
            print("PASS: independent cross-prefix receive and startup recovery", flush=True)
            send(yf, cp, voucher, AMOUNT)
            relay = spawn([hermes, "--config", cfg, "start"], base/"relay-restart.log", "Hermes restart")
            wait(lambda: balance(cp, ASSET) == TOTAL and balance(yf, voucher) == 0, "return transfer")
            stop(relay)
            clear(yf)
            print("PASS: restart and exact return transfer", flush=True)
            send(cp, yf, ASSET, AMOUNT, timeout=45)
            assert balance(cp, ASSET) == TOTAL - AMOUNT and balance(yf, voucher) == 0
            time.sleep(55)
            clear(cp)
            wait(lambda: balance(cp, ASSET) == TOTAL and balance(yf, voucher) == 0, "timeout refund")
            print("PASS: proof-based timeout refund via external Hermes", flush=True)
            print("PASS: independent-chain Hermes rehearsal; no actual Injective or production funds", flush=True)
        except Exception:
            # Only process stdout logs, never database WAL or private-key files.
            for log in [base/"yf/node.log", base/"cp/node.log", base/"relay.log", base/"relay-restart.log"]:
                if log.is_file():
                    print(f"--- {log.relative_to(base)} tail ---\n{log.read_text(errors='replace')[-9000:]}", file=sys.stderr)
            raise
        finally:
            for p, _ in reversed(PROCS.copy()):
                stop(p)

if __name__ == "__main__":
    main()

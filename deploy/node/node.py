#!/usr/bin/env python3
"""Isolated node installer; Linux/systemd, Python 3.11+.
No wallet private keys, genesis allocations, automatic staking or consensus-key restore.
"""
import argparse
import base64
import datetime as dt
import fcntl
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import urllib.request

USER = "yokefellow"
HOME = Path("/var/lib/yokefellow/node")
CONF = Path("/etc/yokefellow")
BIN = Path("/opt/yokefellow/releases")
UNIT = "yokefellow-node.service"
LOCAL_RPC = "http://127.0.0.1:26657"
HERE = Path(__file__).resolve().parent
INSTANCE = None
OFFSET = 0
MAINNET_IDENTITY = ("yokefellow-1", 9653)
TESTNET_IDENTITY = ("yokefellow-testnet-2", 9653002)
GAS_PRICE = "100000000000yoke"

def check_network(chain_id, evm_id, bootstrap_local=False):
    identity=(chain_id,evm_id)
    if identity not in {MAINNET_IDENTITY,TESTNET_IDENTITY,("yokefellow-dev-1",84532026)}:
        raise ValueError("Unrecognized or mismatched Yokefellow chain identity.")
    if identity==TESTNET_IDENTITY:
        if INSTANCE is None or not INSTANCE.startswith("testnet-") or bootstrap_local:
            raise ValueError("Testnet requires a separate testnet-* instance and port slot; no mainnet bootstrap mode.")
    elif INSTANCE is not None and INSTANCE.startswith("testnet-"):
        raise ValueError("Testnet instance names cannot be used for another network.")
    return identity

def check_binary_identity(home, evm_id):
    cfg=tomllib.loads((home/"config/app.toml").read_text())
    if int(cfg["evm"]["evm-chain-id"])!=evm_id:
        raise ValueError("Binary-generated EVM identity does not match selected network.")

def check_launch_profile(a,g):
    identity=check_network(a.chain_id,a.evm_chain_id,a.bootstrap_local)
    if g["chain_id"]!=a.chain_id or g["app_state"]["staking"]["params"]["bond_denom"]!="yoke":
        raise ValueError("Genesis chain or bond denom mismatch.")
    if g["app_state"]["evm"]["params"]["evm_denom"]!="yoke":
        raise ValueError("Genesis EVM denom mismatch.")
    if identity in {MAINNET_IDENTITY,TESTNET_IDENTITY}:
        consensus=g.get("consensus_params") or g.get("consensus",{}).get("params",{})
        if str(consensus.get("block",{}).get("max_gas"))!="30000000":
            raise ValueError("Candidate genesis gas limit must be 30,000,000.")
        if any(c.get("denom")!="yoke" for c in g["app_state"]["bank"].get("supply",[])):
            raise ValueError("Candidate initial bank supply must contain only native YES.")
        fee=g["app_state"]["feemarket"]["params"]
        if fee.get("min_gas_price")!="100000000000.000000000000000000" or fee.get("no_base_fee") is not True or a.min_gas_prices!=GAS_PRICE:
            raise ValueError("Candidate requires the reviewed consensus/local gas floor and no base fee.")
    return identity


def port(base):
    return base + OFFSET

def select_instance(name,slot):
    global USER,HOME,CONF,UNIT,LOCAL_RPC,INSTANCE,OFFSET
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,19}",name) or not 1<=slot<=9:
        raise ValueError("Use a lowercase instance name and port slot 1 through 9.")
    INSTANCE=name
    OFFSET=100*slot
    USER="yf-"+name
    HOME=Path("/var/lib/yokefellow-instances")/name/"node"
    CONF=Path("/etc/yokefellow/instances")/name
    UNIT="yokefellow-node-"+name+".service"
    LOCAL_RPC=f"http://127.0.0.1:{port(26657)}"


def run(*args, **kw):
    return subprocess.run([str(a) for a in args], check=True, **kw)

def run_node(binary, home, *args, **kw):
    # evmd may touch relative paths (including data/) before its --home
    # configuration is fully loaded. Never inherit the administrator's cwd.
    # The node home has already been created and assigned to the service user.
    return run("runuser","-u",USER,"--",binary,*args,"--home",home,cwd=home,**kw)

def read_json(p):
    return json.loads(Path(p).read_text())

def digest(p):
    with Path(p).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def require_hash(p, expected):
    if not re.fullmatch(r"[a-fA-F0-9]{64}", expected) or digest(p) != expected.lower():
        raise ValueError(f"SHA256 mismatch: {p}")

def atomic(path, contents, mode=0o644):
    path = Path(path)
    fd, name = tempfile.mkstemp(prefix="."+path.name+".", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as f:
            os.fchmod(f.fileno(), mode)
            f.write(contents)
            f.flush()
            os.fsync(f.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)

def put_json(path, obj, mode=0o644):
    atomic(path, json.dumps(obj, indent=2)+"\n", mode)

def root():
    if os.geteuid() != 0 or not Path("/run/systemd/system").is_dir():
        raise ValueError("Use sudo on a Linux host booted with systemd.")

def set_toml(path, changes):
    # Change only named keys in the exact generated template; fail on drift.
    path = Path(path)
    lines = path.read_text().splitlines()
    found = set()
    section = ""
    for i, line in enumerate(lines):
        h = re.match(r"^\s*\[([^\]]+)\]\s*(?:#.*)?$", line)
        if h:
            section = h.group(1)
            continue
        m = re.match(r"^\s*([A-Za-z0-9_-]+)\s*=", line)
        if not m:
            continue
        key = (section, m.group(1))
        if key not in changes:
            continue
        if key in found:
            raise ValueError(f"Duplicate configuration field {key}")
        val = changes[key]
        lines[i] = m.group(1)+" = "+json.dumps(val)
        found.add(key)
    missing = set(changes)-found
    if missing:
        raise ValueError(f"Missing configuration fields in {path}: {sorted(missing)}")
    result = "\n".join(lines)+"\n"
    parsed = tomllib.loads(result)
    for (section, key), expected in changes.items():
        cur = parsed
        if section:
            for part in section.split("."):
                cur = cur[part]
        if cur[key] != expected:
            raise ValueError(f"Configuration verification failed for {section}.{key}")
    atomic(path, result, 0o600)

def peer_ids(peers):
    ids = []
    for p in peers:
        if not re.fullmatch(r"[a-f0-9]{40}@[A-Za-z0-9.-]+:[0-9]{1,5}", p):
            raise ValueError("Peers must be nodeID@IPv4-or-DNS:port (no IPv6 peer syntax yet).")
        if not 1 <= int(p.rsplit(":", 1)[1]) <= 65535:
            raise ValueError("Invalid peer port.")
        ids.append(p.split("@")[0])
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate peer identity.")
    return ids

def configure(home, a, genesis):
    ids = peer_ids(a.peer)
    hidden = a.private_peer_id
    if any(not re.fullmatch(r"[a-f0-9]{40}", i) for i in hidden):
        raise ValueError("Invalid private peer ID.")
    is_validator = a.role == "validator"
    local=getattr(a,"bootstrap_local",False)
    reviewed=getattr(a,"validator_network","sentries")=="reviewed"
    if reviewed and (not is_validator or local):
        raise ValueError("Reviewed validator networking is only for non-bootstrap validators.")
    if local and is_validator:
        if not ids or any(p.split("@",1)[1].rsplit(":",1)[0]!="127.0.0.1" for p in a.peer) or a.sentry_ip!=["127.0.0.1"]:
            raise ValueError("Local bootstrap validators must use loopback peers only.")
    elif is_validator and not reviewed and (len(ids) < 2 or len(set(a.sentry_ip)) < 2):
        raise ValueError("Validators require at least two sentry peers and distinct source IPv4 addresses.")
    if a.role != "sentry" and hidden:
        raise ValueError("Only sentries accept --private-peer-id.")
    if not ids:
        raise ValueError("Specify known persistent peers; do not create an isolated chain.")
    if a.role != "validator" and a.sentry_ip:
        raise ValueError("--sentry-ip is for validator hosts only.")
    for ip in a.sentry_ip:
        ipaddress.IPv4Address(ip)
    if a.external_address and (is_validator or not re.fullmatch(r"[A-Za-z0-9.-]+:[0-9]{1,5}", a.external_address) or not 1<=int(a.external_address.rsplit(":",1)[1])<=65535):
        raise ValueError("Only public peers may advertise a valid DNS-or-IPv4 endpoint.")
    set_toml(home/"config/config.toml", {
        ("rpc","laddr"):f"tcp://127.0.0.1:{port(26657)}", ("rpc","unsafe"):False,
        ("rpc","cors_allowed_origins"):[],
        ("p2p","laddr"):f"tcp://{'127.0.0.1' if is_validator and (local or (reviewed and not a.sentry_ip)) else '0.0.0.0'}:{port(26656)}",
        ("p2p","allow_duplicate_ip"):local,
        ("rpc","pprof_laddr"):"",
        ("p2p","external_address"):a.external_address or "",
        ("p2p","seeds"):"",
        ("p2p","persistent_peers"): ",".join(a.peer),
        ("p2p","private_peer_ids"): ",".join(hidden),
        ("p2p","unconditional_peer_ids"): ",".join(sorted(set(ids+hidden))),
        ("p2p","pex"):not is_validator,
        ("p2p","addr_book_strict"):not (local or is_validator or a.role=="sentry"),
        ("mempool","type"):"app",
        ("consensus","timeout_commit"):"5s",
        ("consensus","create_empty_blocks"):True,
        ("consensus","create_empty_blocks_interval"):"0s",
        ("statesync","enable"):False,
        ("instrumentation","prometheus"):True,
        ("instrumentation","prometheus_listen_addr"):f"127.0.0.1:{port(26660)}",
    })
    # Keep full historical blocks and application state during initial rollout.
    # Disk requirements must be measured before changing pruning.
    set_toml(home/"config/app.toml", {
        ("","minimum-gas-prices"):a.min_gas_prices,
        ("","pruning"):"nothing",
        ("","min-retain-blocks"):0,
        ("api","enable"):False, ("api","address"):f"tcp://127.0.0.1:{port(1317)}",
        ("api","enabled-unsafe-cors"):False,
        ("grpc","enable"):False, ("grpc","address"):f"127.0.0.1:{port(9090)}",
        ("grpc-web","enable"):False,
        ("evm","evm-chain-id"):a.evm_chain_id,
        ("evm","geth-metrics-address"):f"127.0.0.1:{port(8100)}",
        ("json-rpc","enable"):a.role=="rpc",
        ("json-rpc","address"):f"127.0.0.1:{port(8545)}",
        ("json-rpc","ws-address"):f"127.0.0.1:{port(8546)}",
        ("json-rpc","ws-origins"):["localhost"],
        ("json-rpc","api"):"eth,net,web3",
        ("json-rpc","allow-insecure-unlock"):False,
        ("json-rpc","allow-unprotected-txs"):False,
        ("json-rpc","enable-indexer"):a.role=="rpc",
        ("json-rpc","enable-profiling"):False,
        ("json-rpc","metrics-address"):f"127.0.0.1:{port(6060)}",
        ("json-rpc","gas-cap"):10_000_000,
        ("json-rpc","http-body-limit"):1_048_576,
        ("json-rpc","max-open-connections"):128,
        ("json-rpc","batch-request-limit"):25,
        ("json-rpc","batch-response-max-size"):4_194_304,
        ("json-rpc","block-range-cap"):2000,
        ("json-rpc","logs-cap"):2000,
    })

def firewall(a):
    # Narrow filter: leaves SSH and other existing firewall policy untouched.
    # IPv6 is not used for validator peer allowlists and is blocked there.
    allowed = ""
    if a.role=="validator":
        ips = ", ".join(str(ipaddress.IPv4Address(ip)) for ip in a.sentry_ip)
        allowed = (f"    ip saddr {{ {ips} }} tcp dport {port(26656)} accept\n" if ips else "") + f"    tcp dport {port(26656)} drop\n"
    table="yokefellow" if INSTANCE is None else "yf_"+INSTANCE.replace("-","_")
    blocked=", ".join(str(port(n)) for n in (26657,26658,26660,8545,8546,1317,9090,9091,8100,6060))
    return (f"table inet {table} {{\n  chain input {{\n    type filter hook input priority -10; policy accept;\n"
            "    iifname \"lo\" accept\n"+allowed+
            f"    tcp dport {{ {blocked} }} drop\n  }}\n}}\n")

def install_binary(source, sha):
    require_hash(source, sha)
    # Explicit modes are required even when sudo inherits a group-writable
    # umask. Never relax or repair the permissions of an existing directory.
    BIN.parent.mkdir(mode=0o755,parents=True,exist_ok=True)
    BIN.mkdir(mode=0o755,exist_ok=True)
    if BIN.stat().st_uid != 0 or BIN.stat().st_mode & 0o022:
        raise ValueError("Release directory must be root-controlled.")
    release=BIN/sha.lower()
    release.mkdir(mode=0o755, exist_ok=True)
    target=release/"evmd"
    if target.exists():
        require_hash(target,sha)
    else:
        shutil.copyfile(source,target)
        os.chmod(target,0o555)
        require_hash(target,sha)
    return target

def public_identity(binary,home):
    node_id=run_node(binary,home,"comet","show-node-id",
                capture_output=True,text=True).stdout.strip()
    key=read_json(home/"config/priv_validator_key.json")["pub_key"]
    if not re.fullmatch(r"[a-f0-9]{40}",node_id) or key.get("type")!="tendermint/PubKeyEd25519":
        raise ValueError("Unexpected node or validator public key format.")
    if len(base64.b64decode(key["value"],validate=True))!=32:
        raise ValueError("Unexpected consensus public key length.")
    return {"node_id":node_id,"consensus_public_key":{"type":key["type"],"value":key["value"]}}

def prepare(a):
    """Initialize a separate network identity without starting consensus."""
    root()
    identity=check_network(*(TESTNET_IDENTITY if a.network=="testnet" else MAINNET_IDENTITY),a.bootstrap_local)
    if INSTANCE is not None and a.role=="validator" and not a.bootstrap_local and identity!=TESTNET_IDENTITY:
        raise ValueError("Named validators require explicit --bootstrap-local acknowledgement.")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}",a.moniker):
        raise ValueError("Invalid node moniker.")
    staging=HOME.parent/".prepared"
    if HOME.exists() or staging.exists() or (HOME.parent/".initializing").exists() or (CONF/"node.json").exists() or (CONF/"prepared.json").exists():
        raise ValueError("Existing node or prepared identity found; refusing replacement.")
    binary=install_binary(a.binary,a.binary_sha)
    if subprocess.run(["id","-u",USER],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode:
        run("useradd","--system","--user-group","--home-dir",HOME.parent,"--shell","/usr/sbin/nologin",USER)
    HOME.parent.mkdir(mode=0o750,parents=True,exist_ok=True)
    shutil.chown(HOME.parent,USER,USER)
    staging.mkdir(mode=0o700)
    shutil.chown(staging,USER,USER)
    run_node(binary,staging,"init",a.moniker,"--chain-id",identity[0])
    check_binary_identity(staging,identity[1])
    identity={"role":a.role,"moniker":a.moniker,"chain_id":identity[0],"evm_chain_id":identity[1],
              "binary_sha":a.binary_sha.lower(),**public_identity(binary,staging)}
    CONF.mkdir(mode=0o755,parents=True,exist_ok=True)
    put_json(CONF/"prepared.json",identity)
    if INSTANCE is not None:
        put_json(CONF/"instance.json",{"name":INSTANCE,"slot":OFFSET//100})
    print(json.dumps(identity,indent=2))
    # This home is NOT installed as a service and must never be started directly.


def validate_unused_preparation(staging, record):
    """Check an installer-prepared, never-started testnet home; no key export."""
    old_network=(record.get("chain_id"),record.get("evm_chain_id"))
    if old_network not in {("yokefellow-testnet-1",9653001),TESTNET_IDENTITY} or record.get("role")!="validator":
        raise ValueError("Only an existing testnet validator preparation is eligible.")
    if not staging.is_dir() or staging.is_symlink() or any(p.is_symlink() for p in staging.rglob("*")):
        raise ValueError("Missing or linked preparation; use a new testnet instance.")
    data=staging/"data"
    state_file=data/"priv_validator_state.json"
    if not data.is_dir() or set(data.iterdir())!={state_file} or not state_file.is_file():
        raise ValueError("Prepared node has consensus history or unexpected data; use a new identity.")
    state=read_json(state_file)
    if (str(state.get("height"))!="0" or str(state.get("round"))!="0" or
            str(state.get("step"))!="0" or state.get("signature") or state.get("signbytes")):
        raise ValueError("Prepared signer is not unused; use a new identity without resetting signing state.")
    check_binary_identity(staging,old_network[1])
    if read_json(staging/"config/genesis.json").get("chain_id")!=old_network[0]:
        raise ValueError("Existing genesis does not match the preparation record.")
    for name in ("priv_validator_key.json","node_key.json"):
        if not (staging/"config"/name).is_file():
            raise ValueError("Missing prepared identity key.")
    return old_network

def reprepare_testnet(a):
    """Adopt RC.3 configuration on an unused isolated preparation in place."""
    root()
    check_network(*TESTNET_IDENTITY)
    if not a.confirm_unused:
        raise ValueError("Confirm keys have never signed consensus, no node is running, and no other instance has these keys.")
    staging=HOME.parent/".prepared"
    prepared=CONF/"prepared.json"
    if (HOME.exists() or (HOME.parent/".initializing").exists() or
            (CONF/"node.json").exists() or (CONF/"enrolled-public-identity.json").exists() or
            Path("/etc/systemd/system",UNIT).exists() or
            not (CONF/"instance.json").is_file() or not prepared.is_file() or prepared.is_symlink()):
        raise ValueError("Only an uninstalled, installer-prepared testnet instance is eligible.")
    if read_json(CONF/"instance.json")!={"name":INSTANCE,"slot":OFFSET//100}:
        raise ValueError("Prepared instance slot does not match.")
    record=read_json(prepared)
    validate_unused_preparation(staging,record)
    # Do not touch either key file, keyring, or private validator state.
    # A fresh temporary init verifies the supplied binary's compiled network
    # and provides an EMPTY placeholder genesis; temporary keys are discarded.
    binary=install_binary(a.binary,a.binary_sha)
    actual=public_identity(binary,staging)
    if any(actual[k]!=record.get(k) for k in actual):
        raise ValueError("Prepared node public identity changed.")
    with tempfile.TemporaryDirectory(prefix=".verify-testnet-",dir=HOME.parent) as tmp:
        scratch=Path(tmp)
        shutil.chown(scratch,USER,USER)
        run_node(binary,scratch,"init",record["moniker"],"--chain-id",TESTNET_IDENTITY[0])
        check_binary_identity(scratch,TESTNET_IDENTITY[1])
        new_genesis=(scratch/"config/genesis.json").read_text()
        if json.loads(new_genesis).get("chain_id")!=TESTNET_IDENTITY[0]:
            raise ValueError("Verified binary did not generate the replacement chain identity.")
    # Recheck immediately before changing configuration. The operator must
    # ensure the node is stopped and the keys do not exist on another signer.
    validate_unused_preparation(staging,record)
    app=staging/"config/app.toml"
    genesis=staging/"config/genesis.json"
    originals={p:p.read_text() for p in (app,genesis,prepared)}
    key_paths=[staging/"config"/"node_key.json",staging/"config"/"priv_validator_key.json",staging/"data"/"priv_validator_state.json"]
    key_hashes=[digest(p) for p in key_paths]
    try:
        set_toml(app,{("evm","evm-chain-id"):TESTNET_IDENTITY[1]})
        shutil.chown(app,USER,USER)
        atomic(genesis,new_genesis,0o600)
        shutil.chown(genesis,USER,USER)
        check_binary_identity(staging,TESTNET_IDENTITY[1])
        updated={**record,"chain_id":TESTNET_IDENTITY[0],"evm_chain_id":TESTNET_IDENTITY[1],"binary_sha":a.binary_sha.lower()}
        if public_identity(binary,staging)!=actual or [digest(p) for p in key_paths]!=key_hashes:
            raise ValueError("Identity or signing state changed during preparation; investigate before proceeding.")
        put_json(prepared,updated)
    except BaseException:
        for path,contents in originals.items():
            atomic(path,contents,0o600 if path!=prepared else 0o644)
            if path!=prepared:shutil.chown(path,USER,USER)
        raise
    print(json.dumps(updated,indent=2))
    # No install, no consensus start, no signing. Only use the new approved template.

def install(a):
    root()
    if INSTANCE is not None and a.role=="validator" and not a.bootstrap_local and (a.chain_id,a.evm_chain_id)!=TESTNET_IDENTITY:
        raise ValueError("Named validators require explicit --bootstrap-local acknowledgement.")
    if a.bootstrap_local and (not a.prepared or a.chain_id!="yokefellow-1" or a.evm_chain_id!=9653):
        raise ValueError("Local bootstrap requires a prepared mainnet identity.")
    if INSTANCE is not None and (CONF/"instance.json").exists() and read_json(CONF/"instance.json")!={"name":INSTANCE,"slot":OFFSET//100}:
        raise ValueError("Prepared instance slot does not match.")
    if HOME.exists() or (CONF/"node.json").exists():
        raise ValueError("Existing node found; refusing overwrite or consensus-key reuse.")
    require_hash(a.genesis,a.genesis_sha)
    g=read_json(a.genesis)
    check_launch_profile(a,g)
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?yoke",a.min_gas_prices):
        raise ValueError("Set the reviewed minimum gas price in yoke.")
    from decimal import Decimal
    if a.role=="validator" and Decimal(a.min_gas_prices.removesuffix('yoke'))<=0:
        raise ValueError("Zero gas price prohibited for validators.")
    peer_ids(a.peer)
    binary=install_binary(a.binary,a.binary_sha)
    if subprocess.run(["id","-u",USER],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode:
        run("useradd","--system","--user-group","--home-dir",HOME.parent,"--shell","/usr/sbin/nologin",USER)
    HOME.parent.mkdir(mode=0o750,parents=True,exist_ok=True)
    shutil.chown(HOME.parent,USER,USER)
    prepared=CONF/"prepared.json"
    if a.prepared:
        staging=HOME.parent/".prepared"
        identity=read_json(prepared)
        expected={"role":a.role,"moniker":a.moniker,"chain_id":a.chain_id,"evm_chain_id":a.evm_chain_id,
                  "binary_sha":a.binary_sha.lower()}
        if any(identity.get(k)!=v for k,v in expected.items()):
            raise ValueError("Prepared node identity does not match installation arguments.")
        state=read_json(staging/"data/priv_validator_state.json")
        if str(state.get("height"))!="0" or any(p.name!="priv_validator_state.json" for p in (staging/"data").iterdir()):
            raise ValueError("Prepared node has consensus history; refusing reuse.")
        actual=public_identity(binary,staging)
        if any(actual[k]!=identity[k] for k in actual):
            raise ValueError("Prepared node public identity changed.")
    else:
        if prepared.exists() or (HOME.parent/".prepared").exists():
            raise ValueError("Prepared identity exists; use --prepared rather than generating new keys.")
        staging=HOME.parent/".initializing"
        if staging.exists():
            raise ValueError("An incomplete installation exists; inspect it manually.")
        staging.mkdir(mode=0o700)
        shutil.chown(staging,USER,USER)
        run_node(binary,staging,"init",a.moniker,"--chain-id",a.chain_id)
    check_binary_identity(staging,a.evm_chain_id)
    shutil.copyfile(a.genesis,staging/"config/genesis.json")
    require_hash(staging/"config/genesis.json",a.genesis_sha)
    configure(staging,a,g)
    for p in staging.rglob("*"):
        if p.is_symlink():
            raise ValueError("Unexpected symlink in fresh node home.")
        shutil.chown(p,USER,USER)
        os.chmod(p,0o700 if p.is_dir() else 0o600)
    run_node(binary,staging,"genesis","validate-genesis")
    os.rename(staging,HOME)
    CONF.mkdir(mode=0o755,parents=True,exist_ok=True)
    settings={"role":a.role,"chain_id":a.chain_id,"evm_chain_id":a.evm_chain_id,"bootstrap_local":a.bootstrap_local,"validator_network":getattr(a,"validator_network","sentries"),
              "genesis_sha":a.genesis_sha.lower(),"binary":str(binary),"binary_sha":a.binary_sha.lower(),
              "min_gas_prices":a.min_gas_prices,"approved_upgrade":None}
    put_json(CONF/"node.json",settings)
    if a.prepared:
        os.replace(prepared,CONF/"enrolled-public-identity.json")
    atomic(CONF/"firewall.nft",firewall(a))
    run("install","-d","-m","0755","/usr/local/lib/yokefellow")
    run("install","-m","0755",__file__,"/usr/local/lib/yokefellow/node.py")
    for unit in ("yokefellow-node.service","yokefellow-health.service","yokefellow-health.timer"):
        if INSTANCE is None:
            run("install","-m","0644",HERE/unit,"/etc/systemd/system/"+unit)
        else:
            content=(HERE/unit).read_text().replace("User=yokefellow","User="+USER).replace("Group=yokefellow","Group="+USER)
            content=content.replace("/var/lib/yokefellow/node",str(HOME)).replace("/var/lib/yokefellow",str(HOME.parent),1) if unit!="yokefellow-node.service" else content.replace("WorkingDirectory=/var/lib/yokefellow/node","WorkingDirectory="+str(HOME)).replace("Environment=HOME=/var/lib/yokefellow","Environment=HOME="+str(HOME.parent)).replace("ReadWritePaths=/var/lib/yokefellow","ReadWritePaths="+str(HOME.parent))
            content=content.replace("node.py ","node.py --instance "+INSTANCE+" --slot "+str(OFFSET//100)+" ")
            content=content.replace("After=yokefellow-node.service","After="+UNIT)
            name=unit.replace(".service","-"+INSTANCE+".service").replace(".timer","-"+INSTANCE+".timer")
            atomic(Path("/etc/systemd/system")/name,content)
    if INSTANCE is not None:
        put_json(CONF/"instance.json",{"name":INSTANCE,"slot":OFFSET//100})
    run("systemctl","daemon-reload")
    print("Installed node; not started. Apply reviewed host/cloud firewall first.")
    print("Node ID:",run_node(binary,HOME,"comet","show-node-id",capture_output=True,text=True).stdout.strip())
    timer="yokefellow-health.timer" if INSTANCE is None else "yokefellow-health-"+INSTANCE+".timer"
    print(f"Then: sudo systemctl enable --now {UNIT} {timer}")

def settings():
    return read_json(CONF/"node.json")

def marker():
    p=HOME/"data/upgrade-info.json"
    return read_json(p) if p.exists() else None

def check_marker(s):
    m=marker()
    if m is None:
        return
    approved=s.get("approved_upgrade")
    if not approved or m.get("name")!=approved["name"] or str(m.get("height"))!=str(approved["height"]):
        raise ValueError("Scheduled upgrade reached. Install the reviewed release; refusing automatic restart.")
    if s["binary_sha"]!=approved["binary_sha"]:
        raise ValueError("Approved upgrade binary hash mismatch.")

def launch():
    # Hold lock across exec. Prevent this supervisor from starting the same home
    # twice, and prevent backup/upgrade while this process is active.
    s=settings()
    lock=(HOME/".node.lock").open("a+")
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    os.set_inheritable(lock.fileno(),True)
    try:
        require_hash(HOME/"config/genesis.json",s["genesis_sha"])
        require_hash(s["binary"],s["binary_sha"])
        check_marker(s)
        check_network(s["chain_id"],s["evm_chain_id"],s.get("bootstrap_local",False))
        check_binary_identity(HOME,s["evm_chain_id"])
    except (ValueError,OSError) as e:
        print(str(e),file=sys.stderr)
        sys.exit(78)
    os.execv(s["binary"],[s["binary"],"start","--home",str(HOME),"--chain-id",s["chain_id"],
                         "--minimum-gas-prices",s["min_gas_prices"]])

def stopped():
    root()
    state=run("systemctl","show",UNIT,"--property=ActiveState","--value",capture_output=True,text=True).stdout.strip()
    if state not in ("inactive","failed"):
        raise ValueError("Stop node service and confirm it is inactive before proceeding.")
    lock=(HOME/".node.lock").open("a+")
    shutil.chown(HOME/".node.lock",USER,USER)
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    return lock

def sentry_peers(a):
    with stopped():
        if settings()["role"]!="sentry":
            raise ValueError("Only a sentry can update protected peer IDs using this command.")
        ids=peer_ids(a.peer)
        hidden=a.private_peer_id
        if not ids or not hidden or any(not re.fullmatch(r"[a-f0-9]{40}", i) for i in hidden):
            raise ValueError("Specify trusted persistent peers and protected validator IDs.")
        path=HOME/"config/config.toml"
        set_toml(path,{("p2p","persistent_peers"):",".join(a.peer),
                       ("p2p","private_peer_ids"):",".join(hidden),
                       ("p2p","unconditional_peer_ids"):",".join(sorted(set(ids+hidden)))})
        shutil.chown(path,USER,USER)
        print("Sentry peer policy updated; restart before connecting protected validator.")

def upgrade(a):
    with stopped():
        s=settings()
        m=marker()
        if not m or m.get("name")!=a.name or str(m.get("height"))!=str(a.height):
            raise ValueError("Upgrade marker does not match requested name/height; do not switch early.")
        binary=install_binary(a.binary,a.binary_sha)
        s.update(binary=str(binary),binary_sha=a.binary_sha.lower(),
                 approved_upgrade={"name":a.name,"height":a.height,"binary_sha":a.binary_sha.lower()})
        put_json(CONF/"node.json",s)
        print("Release installed. Start node explicitly after confirming validator coordination.")

def rpc(path):
    with urllib.request.urlopen(LOCAL_RPC+path,timeout=5) as r:
        result=json.load(r)
    if "error" in result:
        raise ValueError(str(result["error"]))
    return result["result"]

def health(a):
    s=settings()
    check_marker(s)
    status=rpc("/status")
    sync=status["sync_info"]
    if status["node_info"]["network"]!=s["chain_id"]:
        raise ValueError("Unexpected live chain ID.")
    height=int(sync["latest_block_height"])
    age=(dt.datetime.now(dt.timezone.utc)-dt.datetime.fromisoformat(sync["latest_block_time"].replace("Z","+00:00"))).total_seconds()
    net=rpc("/net_info")
    peer_count=int(net["n_peers"])
    print(json.dumps({"role":s["role"],"height":height,"latest_app_hash":sync["latest_app_hash"],
                      "catching_up":sync["catching_up"],"block_age_seconds":age,"peers":peer_count,
                      "local_consensus_voting_power":status["validator_info"]["voting_power"]},indent=2))
    if height<=0 or sync["catching_up"] or age>a.max_age or age < -30 or peer_count<1:
        raise ValueError("Node not healthy/synchronized; inspect logs and connectivity.")
    disk=shutil.disk_usage(HOME)
    if disk.free<max(10*1024**3,disk.total//10):
        raise ValueError("Low disk headroom.")

def validator_file(a):
    s=settings()
    if s["role"]!="validator":
        raise ValueError("Only a validator host may prepare a validator registration.")
    status=rpc("/status")
    if status["node_info"]["network"]!=s["chain_id"] or status["sync_info"]["catching_up"] or int(status["sync_info"]["latest_block_height"])<=0:
        raise ValueError("Wait for verified synchronization before registration.")
    if int(status["validator_info"]["voting_power"])!=0:
        raise ValueError("Node already has consensus voting power.")
    key=read_json(HOME/"config/priv_validator_key.json")["pub_key"]
    if key["type"]!="tendermint/PubKeyEd25519" or len(base64.b64decode(key["value"],validate=True))!=32:
        raise ValueError("Unexpected consensus public key.")
    if not re.fullmatch(r"[1-9][0-9]*yoke",a.amount):
        raise ValueError("Specify the self-bond in integer yoke.")
    from decimal import Decimal
    rate,maximum,change=map(Decimal,(a.commission_rate,a.commission_max,a.commission_change))
    if not 0<=rate<=maximum<=1 or not 0<=change<=maximum:
        raise ValueError("Invalid commission policy.")
    v={"pubkey":{"@type":"/cosmos.crypto.ed25519.PubKey","key":key["value"]},
       "amount":a.amount,"moniker":a.moniker,"identity":"","website":"","security":"","details":"",
       "commission-rate":a.commission_rate,"commission-max-rate":a.commission_max,
       "commission-max-change-rate":a.commission_change,"min-self-delegation":a.min_self_delegation}
    if not re.fullmatch(r"[1-9][0-9]*",a.min_self_delegation) or int(a.min_self_delegation)>int(a.amount.removesuffix("yoke")):
        raise ValueError("Invalid minimum self-delegation.")
    print(json.dumps(v,indent=2))

def backup(a):
    # Never restore a stale validator sign-state backup onto an active signer.
    # Encrypt streaming tar; no plaintext archive is created.
    with stopped():
        destination=Path(a.output).resolve()
        if destination.is_relative_to(HOME.parent) or destination.exists():
            raise ValueError("Choose a new output path outside the node data directory.")
        if not a.recipient.startswith("age1"):
            raise ValueError("Supply an age public recipient (not a private key).")
        fd=os.open(destination,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        try:
            with os.fdopen(fd,"wb") as out:
                tar=subprocess.Popen(["tar","-C",str(HOME.parent),"-cf","-","node"],stdout=subprocess.PIPE)
                try:
                    run("age","-r",a.recipient,stdin=tar.stdout,stdout=out)
                finally:
                    tar.stdout.close()
                    rc=tar.wait()
                if rc:
                    raise ValueError("Backup tar failed.")
            print("Encrypted backup:",destination,"SHA256:",digest(destination))
        except BaseException:
            destination.unlink(missing_ok=True)
            raise

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--instance",help="Separate node instance on the same host")
    p.add_argument("--slot",type=int,help="Unique port slot (1-9) on this host")
    sub=p.add_subparsers(dest="cmd",required=True)
    pre=sub.add_parser("prepare",help="Prepare isolated network keys on the final host; no genesis or service startup")
    pre.add_argument("--network",choices=["mainnet","testnet"],default="mainnet")
    pre.add_argument("--bootstrap-local",action="store_true",help="Explicitly permit temporary co-hosted genesis validators")
    pre.add_argument("--role",choices=["validator","sentry","rpc"],required=True)
    pre.add_argument("--moniker",required=True)
    pre.add_argument("--binary",type=Path,required=True)
    pre.add_argument("--binary-sha",required=True)
    rp=sub.add_parser("reprepare-testnet",help="Upgrade an unused installer-prepared testnet validator in place; retain keys")
    rp.add_argument("--binary",type=Path,required=True)
    rp.add_argument("--binary-sha",required=True)
    rp.add_argument("--confirm-unused",action="store_true",help="Confirm no consensus history, running signer, copied keys or mainnet key reuse")
    i=sub.add_parser("install")
    i.add_argument("--bootstrap-local",action="store_true",help="Temporary mainnet bootstrap; validators bind only to loopback")
    i.add_argument("--prepared",action="store_true",help="Reuse the identity prepared on this host")
    i.add_argument("--role",choices=["validator","sentry","rpc"],required=True)
    for k in ("binary","genesis"):
        i.add_argument("--"+k,type=Path,required=True)
        i.add_argument("--"+k+"-sha",required=True)
    i.add_argument("--chain-id",required=True)
    i.add_argument("--evm-chain-id",type=int,required=True)
    i.add_argument("--moniker",required=True)
    i.add_argument("--min-gas-prices",required=True)
    i.add_argument("--peer",action="append",default=[])
    i.add_argument("--private-peer-id",action="append",default=[])
    i.add_argument("--sentry-ip",action="append",default=[])
    i.add_argument("--validator-network",choices=["sentries","reviewed"],default="sentries",help="Reviewed alternative: trusted persistent peers, optional inbound IPv4 allowlist; no inbound P2P without allowlist")
    i.add_argument("--external-address")
    sp=sub.add_parser("sentry-peers");sp.add_argument("--peer",action="append",required=True);sp.add_argument("--private-peer-id",action="append",required=True)
    sub.add_parser("run")
    h=sub.add_parser("health");h.add_argument("--max-age",type=int,default=60)
    v=sub.add_parser("validator-file")
    for k in ("moniker","amount","commission-rate","commission-max","commission-change","min-self-delegation"):
        v.add_argument("--"+k,required=True)
    u=sub.add_parser("upgrade")
    u.add_argument("--name",required=True);u.add_argument("--height",type=int,required=True)
    u.add_argument("--binary",type=Path,required=True);u.add_argument("--binary-sha",required=True)
    z=sub.add_parser("backup");z.add_argument("--recipient",required=True);z.add_argument("--output",required=True)
    a=p.parse_args()
    if (a.instance is None)!=(a.slot is None):
        p.error("--instance and --slot must be used together")
    if a.instance is not None:
        select_instance(a.instance,a.slot)
        if (CONF/"instance.json").exists() and read_json(CONF/"instance.json")!={"name":INSTANCE,"slot":OFFSET//100}:
            raise ValueError("Instance slot mismatch.")
        # Reject a slot already reserved by another prepared/installed instance.
        for other in CONF.parent.glob("*/instance.json"):
            if other.parent!=CONF and read_json(other).get("slot")==a.slot:
                raise ValueError("Port slot already reserved by "+other.parent.name)
    {"prepare":lambda:prepare(a),"reprepare-testnet":lambda:reprepare_testnet(a),"install":lambda:install(a),"run":launch,"health":lambda:health(a),"sentry-peers":lambda:sentry_peers(a),
     "validator-file":lambda:validator_file(a),"upgrade":lambda:upgrade(a),"backup":lambda:backup(a)}[a.cmd]()

if __name__=="__main__":
    try:
        main()
    except (ValueError,OSError,KeyError,subprocess.CalledProcessError) as exc:
        print(f"ERROR: {exc}",file=sys.stderr)
        sys.exit(1)

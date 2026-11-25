#!/usr/bin/env python3
"""Replay node: exact fast-devnet genesis and approved historical releases."""
import argparse
import base64
import hashlib
import gzip
import io
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import urllib.request
import fcntl
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"node"))
from node import set_toml, peer_ids
from enrollment import prepare, enroll

GENESIS_SHA="4b049871e98d246d0b41ea8dd16d7cda2808815be32163b7f8a62efe280bf857"
FIRST="BADF0292079646DCDB08294359DA265EF284F82E6CD56016644EC334F0443C7E"
CHAIN="yokefellow-dev-1"
UPGRADE="yokefellow-spot-public-queries-v1"
HEIGHT=96
TUSD_UPGRADE="yokefellow-test-usd-interface-v1"
ATOMIC_UPGRADE="yokefellow-spot-atomic-yes-v1"
ATOMIC_HEIGHT=3620
def call(*args):
    return subprocess.check_output([str(x) for x in args],text=True).strip()
def rpc(port,path):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}"+path,timeout=3) as r:
        return json.load(r)["result"]
def marker(home):
    f=home/"data/upgrade-info.json"
    if not f.exists(): return 0
    m=json.loads(f.read_text())
    if m.get("name")==UPGRADE and str(m.get("height"))==str(HEIGHT):
        return 1
    if m.get("name")==TUSD_UPGRADE and str(m.get("height","")).isdigit() and int(m["height"])>HEIGHT:
        return 2
    if m.get("name")==ATOMIC_UPGRADE and str(m.get("height"))==str(ATOMIC_HEIGHT):
        return 3
    raise ValueError("Unknown upgrade marker: "+str(m))
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--home",type=Path,required=True)
    p.add_argument("--old",type=Path,required=True)
    p.add_argument("--new",type=Path,required=True)
    p.add_argument("--tusd",type=Path)
    p.add_argument("--atomic-yes",type=Path)
    p.add_argument("--genesis",type=Path)
    p.add_argument("--peer",action="append",default=[])
    p.add_argument("--p2p-port",type=int,default=26656)
    p.add_argument("--rpc-port",type=int,default=26657)
    p.add_argument("--bind",choices=["127.0.0.1","0.0.0.0"],default="127.0.0.1")
    a=p.parse_args()
    home=a.home.resolve()
    a.old=a.old.resolve(); a.new=a.new.resolve()
    peer_ids(a.peer)
    if not 1024<=a.p2p_port<=65535 or not 1024<=a.rpc_port<=65535 or a.p2p_port==a.rpc_port:
        raise ValueError("Invalid ports")
    if not a.old.is_file() or not a.new.is_file(): raise ValueError("Both historical release binaries required")
    if a.tusd and not a.tusd.is_file(): raise ValueError("tUSD upgrade executable missing")
    if a.atomic_yes and not a.atomic_yes.is_file(): raise ValueError("Atomic YES upgrade executable missing")
    binaries=[a.old,a.new,a.tusd.resolve() if a.tusd else None,a.atomic_yes.resolve() if a.atomic_yes else None]
    releases=["genesis","upgrade-v1","upgrade-tusd","upgrade-atomic-yes"]
    if os.getenv("RAILWAY_ENVIRONMENT_ID") and os.getenv("RAILWAY_VOLUME_MOUNT_PATH")!="/data":
        raise ValueError("Railway persistent /data volume required")
    raw=a.genesis.read_bytes() if a.genesis else base64.b64decode(os.environ["YF_GENESIS_BASE64"],validate=True)
    if not a.genesis and raw.startswith(b"\x1f\x8b"):
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as compressed:
            raw=compressed.read(20064)
    if hashlib.sha256(raw).hexdigest()!=GENESIS_SHA:
        raise ValueError("Wrong fast-devnet genesis checksum")
    home.parent.mkdir(parents=True,exist_ok=True)
    lock=(home.parent/("."+home.name+".lock")).open("a+")
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if not home.exists():
        # Initialize atomically in a new directory; do not copy any validator secrets.
        with tempfile.TemporaryDirectory(prefix=".init-",dir=home.parent) as tmp:
            staged=Path(tmp)/"node"
            subprocess.run([str(a.old),"init","yokefellow-full-node","--chain-id",CHAIN,"--home",str(staged)],check=True)
            (staged/"config/genesis.json").write_bytes(raw)
            subprocess.run([str(a.old),"genesis","validate-genesis","--home",str(staged)],check=True)
            os.rename(staged,home)
    if (home/"config/genesis.json").read_bytes()!=raw:
        raise ValueError("Existing home belongs to another chain")
    # Refuse a genesis validator key, including if someone copied a node home.
    key=json.loads((home/"config/priv_validator_key.json").read_text())["pub_key"]["value"]
    g=json.loads(raw)
    for tx in g["app_state"]["genutil"]["gen_txs"]:
        for msg in tx["body"]["messages"]:
            if msg.get("pubkey",{}).get("key")==key:
                raise ValueError("Genesis validator key prohibited")
    validator_mode=os.getenv("YF_DEVNET_VALIDATOR")=="1"
    if validator_mode and not os.getenv("RAILWAY_ENVIRONMENT_ID"):
        raise ValueError("This disposable enrollment mode is restricted to Railway")
    if os.getenv("YF_REGISTER_VALIDATOR_ACCOUNT") and not validator_mode:
        raise ValueError("Registration requires explicit validator mode")
    identity=prepare(a.new,home) if validator_mode else None
    set_toml(home/"config/config.toml",{
        ("rpc","laddr"):f"tcp://127.0.0.1:{a.rpc_port}",("rpc","unsafe"):False,
        ("rpc","cors_allowed_origins"):[],
        ("p2p","laddr"):f"tcp://{a.bind}:{a.p2p_port}",
        ("p2p","external_address"):"",("p2p","persistent_peers"):",".join(a.peer),
        ("p2p","seeds"):"",("p2p","pex"):False,("p2p","addr_book_strict"):False,
        ("p2p","private_peer_ids"): "",("mempool","type"):"app",
        ("statesync","enable"):False,("instrumentation","prometheus"):False,
    })
    set_toml(home/"config/app.toml",{
        ("","minimum-gas-prices"):"0.000006fellow",("","pruning"):"nothing",("","min-retain-blocks"):0,
        ("api","enable"):False,("grpc","enable"):False,("grpc-web","enable"):False,
        ("evm","evm-chain-id"):84532026,("evm","geth-metrics-address"):"127.0.0.1:8100",
        ("json-rpc","enable"):False,("json-rpc","enable-indexer"):False,
    })
    print("NODE_ID="+call(a.old,"comet","show-node-id","--home",home),flush=True)
    stop=False
    child=None
    def shutdown(*_):
        nonlocal stop
        stop=True
        if child and child.poll() is None: child.terminate()
    signal.signal(signal.SIGTERM,shutdown);signal.signal(signal.SIGINT,shutdown)
    try:
        while not stop:
            release=marker(home)
            binary=binaries[release]
            if binary is None: raise ValueError("Approved upgrade binary not configured: "+releases[release])
            print("Starting release "+releases[release],flush=True)
            child=subprocess.Popen([str(binary),"start","--home",str(home),"--chain-id",CHAIN,
                                    "--minimum-gas-prices","0.000006fellow"])
            next_log=0
            while not stop:
                observed=marker(home)
                if observed!=release:
                    if observed!=release+1 or binaries[observed] is None:
                        raise ValueError("Unexpected or unavailable upgrade transition")
                    print("Approved upgrade marker found; switching to "+releases[observed],flush=True)
                    if child.poll() is None: child.terminate()
                    child.wait(timeout=120)
                    break
                if child.poll() is not None:
                    raise RuntimeError("Node exited unexpectedly: "+str(child.returncode))
                if time.monotonic()>=next_log:
                    next_log=time.monotonic()+15
                    try:
                        s=rpc(a.rpc_port,"/status")
                        h=int(s["sync_info"]["latest_block_height"])
                        power=int(s["validator_info"]["voting_power"])
                        if s["node_info"]["network"]!=CHAIN or (power!=0 and not validator_mode):
                            raise ValueError("Unexpected chain or voting power")
                        if h>0:
                            first=rpc(a.rpc_port,"/block?height=1")["block_id"]["hash"]
                            if first.upper()!=FIRST: raise ValueError("Wrong block-one hash")
                        peers=rpc(a.rpc_port,"/net_info")["n_peers"]
                        print("SYNC "+json.dumps({"height":h,"app_hash":s["sync_info"]["latest_app_hash"],
                             "catching_up":s["sync_info"]["catching_up"],"peers":peers,
                             "voting_power":power,"release":releases[release]}),flush=True)
                        if identity and release>0:
                            try:
                                enroll(binary,home,a.rpc_port,identity,s,peers)
                            except (OSError,ValueError,KeyError,subprocess.SubprocessError) as e:
                                print("REGISTRATION_CHECK_FAILED "+type(e).__name__,flush=True)
                    except (OSError,KeyError):
                        pass
                time.sleep(1)
            if stop: break
    finally:
        if child and child.poll() is None:
            child.terminate()
            child.wait(timeout=120)
if __name__=="__main__":
    main()

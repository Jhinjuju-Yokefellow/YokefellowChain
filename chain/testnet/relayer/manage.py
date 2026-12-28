#!/usr/bin/env python3
"""Generate and check a dedicated Testnet-2 Hermes configuration. No transactions."""
import argparse
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tomllib
from urllib.parse import urlsplit
from urllib.request import urlopen

EXPECTED = {"yokefellow-testnet-2": ("yoke", "yoke"), "injective-888": ("inj", "inj")}
VERSION = "1.13.2"

def require(ok, message):
    if not ok:
        raise ValueError(message)

def endpoint(value, schemes):
    require(isinstance(value, str), "Explicit endpoint required")
    u = urlsplit(value)
    require(u.scheme in schemes and u.hostname and not u.username and not u.password
            and not u.query and not u.fragment, "Invalid endpoint or embedded credentials")
    require(u.scheme in ("https", "wss") or u.hostname in ("127.0.0.1", "localhost", "::1"),
            "Use TLS for remote endpoints or a local trusted tunnel")
    return value

def address(value, prefix):
    alphabet = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
    require(isinstance(value, str) and value.startswith(prefix+"1")
            and len(value) == len(prefix)+39, "Expected a canonical 20-byte signer address")
    tail = value[len(prefix)+1:]
    require(all(c in alphabet for c in tail), "Invalid Bech32 alphabet")
    check = 1
    for v in [ord(c)>>5 for c in prefix]+[0]+[ord(c)&31 for c in prefix]+[alphabet.index(c) for c in tail]:
        top = check>>25
        check = ((check&0x1ffffff)<<5)^v
        for i,g in enumerate((0x3b6a57b2,0x26508e6d,0x1ea119fa,0x3d4233dd,0x2a1462b3)):
            if (top>>i)&1: check ^= g
    require(check == 1, "Invalid Bech32 checksum")
    return tuple(alphabet.index(c) for c in tail[:-6])

def positive_int(v, name):
    require(type(v) is int and v > 0, "Specify positive integer "+name)
    return v

def validate(p):
    require(p["schema_version"] == 1 and p["mode"] in ("bootstrap","active"), "Invalid profile")
    require(p["hermes_version"] == VERSION, "Unreviewed Hermes version")
    require(re.fullmatch(r"[0-9a-f]{64}", p.get("hermes_sha256") or ""), "Authenticate executable SHA-256 before use")
    cs = p["chains"]
    require(len(cs)==2 and {c["id"] for c in cs} == set(EXPECTED), "Only intended Testnet-2 chain IDs are allowed")
    signers = []
    for c in cs:
        prefix, denom = EXPECTED[c["id"]]
        require((c["account_prefix"], c["gas_denom"]) == (prefix,denom), "Wrong native asset or prefix")
        for key, schemes in (("rpc",("http","https")),("grpc",("http","https")),("websocket",("ws","wss"))):
            endpoint(c[key], schemes)
        signers.append(address(c["public_signer"],prefix))
        positive_int(c["min_balance_atoms"], "minimum gas balance")
        positive_int(c["max_block_age_seconds"], "maximum block age")
        v=c["gas_price"]
        require(type(v) in (int,float) and math.isfinite(v) and v>0, "Explicit reviewed gas price required")
        if c["id"]=="yokefellow-testnet-2":
            require(v>=100000000000, "Gas price below RC.3 configured minimum (atomic yoke)")
        require(re.fullmatch(r"[1-9][0-9]*(days|h|s)", c["trusting_period"] or ""), "Explicit reviewed trusting period required")
        require(c["compat_mode"] in (None,"0.34","0.37","0.38"), "Unknown RPC compatibility mode")
        require(re.fullmatch(r"/[A-Za-z0-9_.]+\.PubKey", c["pubkey_type"] or ""), "Confirm actual signing protobuf type")
        if c["id"]=="yokefellow-testnet-2":
            require(c["pubkey_type"]=="/cosmos.evm.crypto.v1.ethsecp256k1.PubKey", "Wrong Yokefellow signing type")
        else:
            require(c["pubkey_type"]=="/injective.crypto.v1beta1.ethsecp256k1.PubKey", "Wrong Injective signing type")
        for key, pattern in (("channel",r"channel-[0-9]+"),("client",r"07-tendermint-[0-9]+"),("connection",r"connection-[0-9]+")):
            if p["mode"]=="active":
                require(re.fullmatch(pattern,c[key] or ""), "Record observed "+key+" identifier")
            else:
                require(c[key] is None, "Bootstrap has no approved path")
    require(signers[0]!=signers[1],"Use separate keys, not the same Ethereum account on both chains")
    if p["mode"]=="active":
        require(re.fullmatch(r"[0-9a-f]{64}",p["path_evidence_sha256"] or ""),"Approve recorded path evidence first")
    else:
        require(p["path_evidence_sha256"] is None,"Bootstrap has no approved path evidence")
    positive_int(p["maximum_pending_packets"],"maximum pending packet threshold")
    return cs

def render(p, keydir):
    cs=validate(p)
    active=p["mode"]=="active"
    q=json.dumps
    b=lambda value: "true" if value else "false"
    # Hermes 1.13.2 refuses every mode disabled. Keep packet mode enabled,
    # deny all channels in bootstrap, and disable periodic/startup clearing.
    # start-check separately requires an explicitly approved active profile.
    s=f"""[global]
log_level = 'info'
[mode.clients]
enabled = {b(active)}
refresh = {b(active)}
misbehaviour = {b(active)}
[mode.connections]
enabled = false
[mode.channels]
enabled = false
[mode.packets]
enabled = true
clear_interval = {10 if active else 0}
clear_on_start = {b(active)}
tx_confirmation = true
[rest]
enabled = false
host = '127.0.0.1'
port = 39003
[telemetry]
enabled = true
host = '127.0.0.1'
port = 39002
"""
    for c in cs:
        s+=f"""
[[chains]]
id = {q(c["id"])}
type = 'CosmosSdk'
rpc_addr = {q(c["rpc"])}
grpc_addr = {q(c["grpc"])}
event_source = {{ mode = 'push', url = {q(c["websocket"])}, batch_delay = '500ms' }}
rpc_timeout = '20s'
trusted_node = false
account_prefix = {q(c["account_prefix"])}
key_name = 'relayer'
key_store_folder = {q(str(keydir))}
store_prefix = 'ibc'
address_type = {{ derivation = 'ethermint', proto_type = {{ pk_type = {q(c["pubkey_type"])} }} }}
default_gas = 500000
max_gas = 5000000
gas_price = {{ price = {q(c["gas_price"])}, denom = {q(c["gas_denom"])} }}
gas_multiplier = 1.4
max_msg_num = 10
max_tx_size = 1048576
clock_drift = '10s'
max_block_time = '30s'
trusting_period = {q(c["trusting_period"])}
trust_threshold = '2/3'
"""
        if c["compat_mode"]:
            s+=f'compat_mode = {q(c["compat_mode"])}\n'
        s+="[chains.packet_filter]\npolicy = 'allow'\n"
        s+="list = "+q([["transfer",c["channel"]]] if active else [])+"\n"
    tomllib.loads(s)
    return s

def check_binary(binary,p):
    require(hashlib.sha256(binary.read_bytes()).hexdigest()==p["hermes_sha256"],"Hermes executable checksum mismatch")
    version=subprocess.check_output([str(binary),"version"],text=True,timeout=15)
    require(re.search(r"\b"+re.escape(VERSION)+r"(?:[+\s]|$)",version),"Unexpected Hermes executable version")

def hermes_json(binary,cfg,*args):
    proc=subprocess.run([str(binary),"--config",str(cfg),"--json",*args],capture_output=True,text=True,timeout=60)
    for line in reversed(proc.stdout.splitlines()):
        try: result=json.loads(line)
        except ValueError: continue
        if isinstance(result,dict) and result.get("status")=="success" and proc.returncode==0:
            return result["result"]
    raise RuntimeError("Hermes query failed: "+" ".join(args))

def rpc_check(c):
    with urlopen(c["rpc"].rstrip("/")+"/status",timeout=12) as response:
        s=json.load(response)["result"]
    require(s["node_info"]["network"]==c["id"],"RPC chain identity mismatch")
    info=s["sync_info"]
    require(info["catching_up"] is False and int(info["latest_block_height"])>1,"Node catching up or not started")
    when=dt.datetime.fromisoformat(info["latest_block_time"].replace("Z","+00:00"))
    age=(dt.datetime.now(dt.timezone.utc)-when).total_seconds()
    require(-10<=age<=c["max_block_age_seconds"],"Stale block or clock drift")
    return int(info["latest_block_height"])

def pending_count(result):
    # Hermes Summary has two directional PendingPackets lists.
    return sum(len(result[d][k]) for d in ("forward","reverse")
               for k in ("unreceived_packets","unreceived_acks"))

def check(binary,cfg,p,monitor=False):
    validate(p)
    check_binary(binary,p)
    actual=tomllib.loads(cfg.read_text())
    require(actual==tomllib.loads(render(p,Path(actual["chains"][0]["key_store_folder"]))),
            "Config does not match approved profile")
    subprocess.run([str(binary),"--config",str(cfg),"config","validate"],check=True,timeout=30)
    checks=[]
    def record(label,fn):
        try: checks.append({"check":label,"ok":True,"result":fn()})
        except Exception as e: checks.append({"check":label,"ok":False,"error":str(e)})
    def health():
        subprocess.run([str(binary),"--config",str(cfg),"health-check"],check=True,timeout=90,
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        return "command succeeded; inspect full health-check output at commissioning"
    record("Hermes health check",health)
    for c in p["chains"]:
        cid=c["id"]
        record(cid+" RPC finality",lambda:rpc_check(c))
        def funds():
            r=hermes_json(binary,cfg,"keys","balance","--chain",cid,"--denom",c["gas_denom"])
            require(r["denom"]==c["gas_denom"] and int(r["amount"])>=c["min_balance_atoms"],"Insufficient relayer gas reserve")
            return {"amount":r["amount"],"denom":r["denom"]}
        record(cid+" gas balance",funds)
        # JSON key list contains secret fields; consume in memory and never print it.
        def signer():
            r=hermes_json(binary,cfg,"keys","list","--chain",cid)
            require(r["relayer"]["account"]==c["public_signer"],"Relayer public address mismatch")
            return c["public_signer"]
        record(cid+" signer match",signer)
        if p["mode"]=="active":
            def client():
                r=hermes_json(binary,cfg,"query","client","status","--chain",cid,"--client",c["client"])
                require(isinstance(r,str) and r.lower()=="active","IBC client not active")
                return "active"
            record(cid+" light client",client)
            def route():
                r=hermes_json(binary,cfg,"query","channel","end","--chain",cid,"--port","transfer","--channel",c["channel"])
                other=next(x for x in p["chains"] if x["id"]!=cid)
                require(str(r["state"]).lower()=="open" and str(r["ordering"]).lower()=="unordered"
                        and r["version"]=="ics20-1" and r["connection_hops"]==[c["connection"]],"Unexpected channel state")
                remote=r.get("remote",r.get("counterparty"))
                require(remote["port_id"]=="transfer" and remote["channel_id"]==other["channel"],"Unexpected channel counterparty")
                conn=hermes_json(binary,cfg,"query","connection","end","--chain",cid,"--connection",c["connection"])
                require(str(conn["state"]).lower()=="open" and conn["client_id"]==c["client"],"Unexpected connection or client")
                remote=conn.get("counterparty",conn.get("remote"))
                require(remote["client_id"]==other["client"] and remote["connection_id"]==other["connection"],"Unexpected remote connection")
                cl=hermes_json(binary,cfg,"query","client","state","--chain",cid,"--client",c["client"])
                target=cl["chain_id"]
                require((target.get("id") if isinstance(target,dict) else target)==other["id"],"Wrong counterparty chain")
                return c["channel"]
            record(cid+" direct ICS-20 path",route)
    if p["mode"]=="active" and monitor:
        c=p["chains"][0]
        def backlog():
            r=hermes_json(binary,cfg,"query","packet","pending","--chain",c["id"],"--port","transfer","--channel",c["channel"])
            n=pending_count(r)
            require(n<=p["maximum_pending_packets"],f"Pending packets exceed threshold: {n}")
            return n
        record("packet backlog",backlog)
        def telemetry():
            with urlopen("http://127.0.0.1:39002/metrics",timeout=5) as response:
                require(response.status==200 and bool(response.read(1024)),"Empty metrics")
            return "reachable"
        record("local Hermes telemetry",telemetry)
    print(json.dumps({"checked_at":dt.datetime.now(dt.timezone.utc).isoformat(),"mode":p["mode"],"checks":checks},indent=2))
    return all(x["ok"] for x in checks)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=["render","preflight","start-check","monitor"])
    parser.add_argument("--profile",type=Path,required=True)
    parser.add_argument("--config",type=Path,required=True)
    parser.add_argument("--keydir",type=Path)
    parser.add_argument("--hermes",type=Path)
    args=parser.parse_args()
    p=json.loads(args.profile.read_text())
    if args.stage=="render":
        require(args.keydir is not None and args.keydir.is_absolute(),"Explicit absolute private key directory required")
        contents=render(p,args.keydir)
        fd=os.open(args.config,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"w") as f:f.write(contents)
        print("Created configuration; no node, signer or transaction started")
    else:
        require(args.hermes is not None,"Supply reviewed Hermes binary")
        if args.stage in ("start-check","monitor"):require(p["mode"]=="active","Service requires approved active path")
        raise SystemExit(0 if check(args.hermes.resolve(strict=True),args.config,p,args.stage=="monitor") else 1)

if __name__=="__main__":
    main()

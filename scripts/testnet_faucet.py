#!/usr/bin/env python3
"""Coordinator-only testnet faucet; no public HTTP listener or mainnet signing."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import time
import urllib.request
from testnet_qualification import CHAIN, rpc_origin
from network_profile import MIN_GAS_PRICE

AMOUNT = 5*10**18
GAS = 200000
DAILY_LIMIT = 100
ALPHABET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"

def address(value):
    # Cosmos account addresses (20 bytes, verified bech32 checksum).
    if not re.fullmatch(r"yoke1[0-9a-z]{38}",value):
        raise ValueError("Expected a testnet yoke account address")
    hrp, data = value.rsplit("1",1)
    vals = [ord(c)>>5 for c in hrp]+[0]+[ord(c)&31 for c in hrp]+[ALPHABET.index(c) for c in data]
    chk=1
    for v in vals:
        top=chk>>25
        chk=((chk&0x1ffffff)<<5)^v
        for i,g in enumerate((0x3b6a57b2,0x26508e6d,0x1ea119fa,0x3d4233dd,0x2a1462b3)):
            if (top>>i)&1: chk^=g
    if chk!=1:
        raise ValueError("Invalid account checksum")
    return value

def reserve(db,wallet,now):
    day=now//86400
    db.execute("BEGIN IMMEDIATE")
    try:
        db.execute("CREATE TABLE IF NOT EXISTS claims(day INTEGER, wallet TEXT, state TEXT, tx TEXT, PRIMARY KEY(day,wallet))")
        if db.execute("SELECT count(*) FROM claims WHERE day=?",(day,)).fetchone()[0]>=DAILY_LIMIT:
            raise ValueError("Daily testnet faucet allocation exhausted")
        db.execute("INSERT INTO claims VALUES(?,?,'reserved',NULL)",(day,wallet))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return day

def check_chain(home, rpc, anchor):
    g=json.loads((home/"config/genesis.json").read_text())
    if g["chain_id"]!=CHAIN:
        raise ValueError("Faucet home is not testnet")
    with urllib.request.urlopen(rpc+"/status",timeout=10) as r:
        status=json.load(r)["result"]
    if status["node_info"]["network"]!=CHAIN or status["sync_info"]["catching_up"]:
        raise ValueError("Wrong network or unsynchronized RPC")
    with urllib.request.urlopen(rpc+"/commit?height=1",timeout=10) as r:
        commit=json.load(r)["result"]
    if commit["canonical"] is not True or commit["signed_header"]["header"]["chain_id"]!=CHAIN or commit["signed_header"]["commit"]["block_id"]["hash"].lower()!=anchor:
        raise ValueError("Wrong approved testnet genesis anchor")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--binary",type=Path,required=True)
    p.add_argument("--binary-sha",required=True)
    p.add_argument("--home",type=Path,required=True,help="Dedicated disposable faucet signer home")
    p.add_argument("--rpc",required=True)
    p.add_argument("--anchor",required=True,help="Approved testnet height-one block hash")
    p.add_argument("--wallet",required=True)
    p.add_argument("--send-test-only",action="store_true",required=True)
    args=p.parse_args()
    os.umask(0o077)
    home=args.home.resolve(strict=True)
    if not home.name.startswith("testnet-faucet") or home.stat().st_mode&0o077:
        raise ValueError("Use dedicated testnet-faucet* home with mode 0700")
    binary=args.binary.resolve(strict=True)
    if hashlib.sha256(binary.read_bytes()).hexdigest()!=args.binary_sha or not re.fullmatch("[a-f0-9]{64}",args.anchor):
        raise ValueError("Unapproved binary or anchor")
    rpc=rpc_origin(args.rpc)
    wallet=address(args.wallet)
    check_chain(home,rpc,args.anchor)
    with sqlite3.connect(home/"claims.sqlite3") as db:
        day=reserve(db,wallet,int(time.time()))
        # A timeout or rejected broadcast consumes today's slot; review manually.
        cmd=[str(binary),"tx","bank","send","testnet-faucet",wallet,str(AMOUNT)+"yoke","--home",str(home),"--keyring-backend","test","--chain-id",CHAIN,"--node",rpc.replace("http://","tcp://",1),"--gas",str(GAS),"--fees",str(GAS*MIN_GAS_PRICE)+"yoke","--broadcast-mode","sync","--output","json","--yes"]
        out=subprocess.run(cmd,check=True,capture_output=True,text=True,timeout=60)
        r=json.loads(out.stdout)
        if int(r.get("code",-1)) or not re.fullmatch("[0-9a-fA-F]{64}",r.get("txhash","")):
            raise ValueError("Broadcast rejected or uncertain; review faucet ledger before retry")
        db.execute("UPDATE claims SET state='submitted',tx=? WHERE day=? AND wallet=?",(r["txhash"],day,wallet))
        db.commit()
        print(json.dumps({"chain_id":CHAIN,"amount_test_yes":5,"status":"submitted_not_confirmed","txhash":r["txhash"]}))

if __name__=="__main__":
    try: main()
    except (ValueError,KeyError,OSError,sqlite3.Error,subprocess.SubprocessError) as e:
        raise SystemExit(f"Testnet faucet blocked: {e}")

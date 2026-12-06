#!/usr/bin/env python3
"""Prepare a production source worktree, without starting a chain or generating allocations."""
import argparse
import json
from pathlib import Path
import subprocess
from native_yes_devnet import fork, replace_once

ROOT=Path(__file__).resolve().parents[1]
PROFILE=ROOT/"chain/mainnet/profile.json"

def prepare_source(upstream, target):
    profile=json.loads(PROFILE.read_text())
    if profile["evm_chain_id"]!=9653 or profile["cosmos_chain_id"]!="yokefellow-1":
        raise ValueError("Unexpected mainnet identity")
    fork(upstream, target)
    root=target/"evmd/cmd/evmd/cmd/root.go"
    testnet=target/"evmd/cmd/evmd/cmd/testnet.go"
    replace_once(root, 'config.InitAppConfig("yoke", 84532026)', 'config.InitAppConfig("yoke", 9653)')
    replace_once(testnet, 'evm.EVMChainID = 84532026', 'evm.EVMChainID = 9653')
    subprocess.run(["gofmt","-w",str(root),str(testnet)],check=True)
    (target/".yokefellow-mainnet-profile").write_text(PROFILE.read_text())
    print("Production source prepared. No genesis created; no node started.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--upstream",type=Path,default=ROOT/".sandbox/cosmos-evm")
    p.add_argument("--target",type=Path,default=ROOT/".sandbox/yokefellow-mainnet")
    a=p.parse_args()
    prepare_source(a.upstream.resolve(),a.target.resolve())

if __name__=="__main__":
    main()

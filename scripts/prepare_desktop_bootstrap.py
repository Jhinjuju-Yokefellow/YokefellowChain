#!/usr/bin/env python3
"""Prepare independent node identities on the founder's desktop; never start them."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
NODES=[("validator-2",1,"validator"),("validator-3",2,"validator"),("validator-4",3,"validator"),("sentry-1",4,"sentry"),("rpc-1",5,"rpc")]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--binary",type=Path,required=True)
    p.add_argument("--binary-sha",required=True)
    a=p.parse_args()
    primary=Path("/etc/yokefellow/prepared.json")
    identities=[json.loads(primary.read_text())]
    if identities[0]["moniker"]!="yf-validator-1" or identities[0]["role"]!="validator" or identities[0]["binary_sha"]!=a.binary_sha.lower():
        raise ValueError("Existing primary validator must match the reviewed binary")
    for name,slot,role in NODES:
        identity=Path("/etc/yokefellow/instances")/name/"prepared.json"
        if not identity.exists():
            subprocess.run(["sudo",sys.executable,str(ROOT/"deploy/node/node.py"),"--instance",name,"--slot",str(slot),"prepare","--bootstrap-local","--role",role,"--moniker","yf-"+name,"--binary",str(a.binary.resolve()),"--binary-sha",a.binary_sha],check=True,stdout=sys.stderr)
        item=json.loads(identity.read_text())
        if item["moniker"]!="yf-"+name or item["role"]!=role or item["chain_id"]!="yokefellow-1" or item["evm_chain_id"]!=9653 or item["binary_sha"]!=a.binary_sha.lower():
            raise ValueError("Prepared instance mismatch: "+name)
        identities.append(item)
    if len({x["node_id"] for x in identities})!=len(identities) or len({x["consensus_public_key"]["value"] for x in identities})!=len(identities):
        raise ValueError("Duplicate node identities; do not proceed")
    print(json.dumps(identities,indent=2))

if __name__=="__main__":
    main()

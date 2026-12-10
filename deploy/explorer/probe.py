#!/usr/bin/env python3
"""Off-host read-only health probe. Nonzero exit is a monitoring signal, not an alert delivery service."""
import argparse
import json
import time
from pathlib import Path
from explorer import CHAIN,EVM,HASH,COMET_HASH,MAX_RESPONSE,pin,endpoint,require,RPC

def verify_status(s,cfg,now):
    require(s.get("chain_id")==CHAIN and s.get("evm_chain_id")==EVM,"Chain identity mismatch")
    require(s.get("status")=="healthy","Explorer reports unavailable or degraded")
    require(s.get("evm_first_block_hash")==pin(cfg.get("evm_first_block_hash"),HASH) and s.get("comet_first_block_hash")==pin(cfg.get("comet_first_block_hash"),COMET_HASH),"Block-one fingerprint mismatch")
    require(isinstance(s.get("observed_at"),(int,float)) and -10<=now-s["observed_at"]<=90,"Explorer sample stale or future dated")
    require(isinstance(s.get("height"),int) and s["height"]>=1,"No committed sample")
    require(isinstance(s.get("block_age_seconds"),(int,float)) and -10<=s["block_age_seconds"]<=60,"Chain freshness threshold exceeded")
    if cfg.get("require_independent_comparison",True):require(s.get("independent_comparison")=="matched","Independent comparison missing")
    flags=cfg.get("required_platform_flags",[])
    allowed={"contractGraphVerified","indexHealthy","spotAvailable","spotIndexHealthy","walletPlansEnabled","auctionAutomationEnabled","bucketSaleAutomationEnabled","poolLeakyAutomationEnabled","nativePathSponsorshipEnabled"}
    require(isinstance(flags,list) and all(k in allowed for k in flags),"Unsupported monitoring flags")
    require(all((s.get("platform") or {}).get(k) is True for k in flags),"Required application service not ready")
    return {"status":"healthy","height":s["height"],"observed_at":s["observed_at"],"independent_comparison":s.get("independent_comparison")}

def main():
    p=argparse.ArgumentParser();p.add_argument("--config",required=True);a=p.parse_args()
    try:
        cfg=json.loads(Path(a.config).read_text())
        origin=endpoint(cfg["explorer_origin"])
        require(origin.startswith("https://"),"Off-host probe requires HTTPS")
        rpc=RPC(origin,origin)
        with rpc.opener.open(origin+"/api/status",timeout=10) as r:raw=r.read(MAX_RESPONSE+1)
        require(len(raw)<=MAX_RESPONSE,"Response exceeds bound")
        print(json.dumps(verify_status(json.loads(raw),cfg,time.time())))
    except Exception:
        print(json.dumps({"status":"failed","reason":"Explorer identity, freshness, availability or required service check failed"}))
        raise SystemExit(1)
if __name__=="__main__":main()

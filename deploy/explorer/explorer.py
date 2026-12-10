#!/usr/bin/env python3
"""Bounded read-only Yokefellow explorer. No keys, signing or raw RPC proxy."""
import argparse
import datetime as dt
import json
import re
import threading
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

CHAIN="yokefellow-1"
EVM=9653
NATIVE="0xeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee"
HASH=re.compile(r"0x[0-9a-fA-F]{64}\Z")
COMET_HASH=re.compile(r"[0-9a-fA-F]{64}\Z")
ADDR=re.compile(r"0x[0-9a-fA-F]{40}\Z")
MAX_RESPONSE=4*1024*1024

def require(ok,message):
    if not ok: raise ValueError(message)

def endpoint(value):
    u=urllib.parse.urlsplit(value)
    require(u.hostname and not u.username and not u.password and not u.query and not u.fragment and u.path in ("","/") and
            (u.scheme=="https" or u.scheme=="http" and u.hostname=="127.0.0.1"),"Use an explicit HTTPS or loopback origin")
    return value.rstrip("/")

def integer(x):
    require(isinstance(x,str) and bool(re.fullmatch(r"0|[1-9][0-9]{0,79}",x)),"Invalid decimal integer")
    return int(x)

def quantity(x):
    require(isinstance(x,str) and bool(re.fullmatch(r"0x(?:0|[1-9a-fA-F][0-9a-fA-F]{0,63})",x)),"Invalid EVM quantity")
    return int(x,16)

def timestamp(x):
    return dt.datetime.fromisoformat(x.replace("Z","+00:00")).timestamp()

def pin(value,pattern):
    require(isinstance(value,str) and pattern.fullmatch(value) and int(value,16)!=0,"Invalid nonzero hash")
    return value.lower()

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError("Unexpected upstream redirect")

class RPC:
    def __init__(self,evm,comet):
        self.evm=endpoint(evm)
        self.comet=endpoint(comet)
        self.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def request(self,url,body=None):
        data=None if body is None else json.dumps(body).encode()
        req=urllib.request.Request(url,data=data,headers={"Accept":"application/json","Content-Type":"application/json"})
        with self.opener.open(req,timeout=5) as r:
            raw=r.read(MAX_RESPONSE+1)
        require(len(raw)<=MAX_RESPONSE,"Upstream response too large")
        j=json.loads(raw)
        require(isinstance(j,dict) and "error" not in j and "result" in j,"Upstream RPC error")
        if body is not None: require(j.get("id")==1,"RPC response ID mismatch")
        return j["result"]
    def eth(self,method,params):
        return self.request(self.evm,{"jsonrpc":"2.0","id":1,"method":method,"params":params})
    def query(self,path,**params):
        return self.request(self.comet+path+("?"+urllib.parse.urlencode(params) if params else ""))

def read_config(path):
    cfg=json.loads(Path(path).read_text())
    require(cfg.get("chain_id")==CHAIN and cfg.get("evm_chain_id")==EVM,"Wrong configured chain")
    cfg["evm_first_block_hash"]=pin(cfg.get("evm_first_block_hash"),HASH)
    cfg["comet_first_block_hash"]=pin(cfg.get("comet_first_block_hash"),COMET_HASH)
    for k in ("evm_rpc","comet_rpc"):cfg[k]=endpoint(cfg[k])
    for k in ("independent_evm_rpc","independent_comet_rpc","network_origin"):
        if cfg.get(k):cfg[k]=endpoint(cfg[k])
    require(bool(cfg.get("independent_evm_rpc"))==bool(cfg.get("independent_comet_rpc")),"Both comparison endpoints required")
    if cfg.get("independent_evm_rpc"):
        require(cfg["independent_evm_rpc"]!=cfg["evm_rpc"] and cfg["independent_comet_rpc"]!=cfg["comet_rpc"],"Comparison endpoints must differ")
    return cfg

class Explorer:
    def __init__(self,cfg,rpc=None,independent=None,now=time.time):
        self.cfg=cfg
        self.rpc=rpc or RPC(cfg["evm_rpc"],cfg["comet_rpc"])
        self.independent=independent or (RPC(cfg["independent_evm_rpc"],cfg["independent_comet_rpc"]) if cfg.get("independent_evm_rpc") else None)
        self.now=now
        self.lock=threading.Lock()
        self.cached={"status":"unavailable","reason":"Awaiting verified chain","chain_id":CHAIN,"evm_chain_id":EVM}
    def attest(self,rpc):
        require(quantity(rpc.eth("eth_chainId",[]))==EVM,"Wrong EVM chain")
        first=rpc.eth("eth_getBlockByNumber",["0x1",False])
        require(first and quantity(first["number"])==1 and pin(first["hash"],HASH)==self.cfg["evm_first_block_hash"],"Wrong EVM block-one fingerprint")
        first=rpc.query("/block",height=1)
        require(first["block"]["header"]["chain_id"]==CHAIN and integer(first["block"]["header"]["height"])==1 and pin(first["block_id"]["hash"],COMET_HASH)==self.cfg["comet_first_block_hash"],"Wrong Comet block-one fingerprint")
    def block(self,height,rpc=None):
        rpc=rpc or self.rpc
        b=rpc.query("/block",height=height)
        header=b["block"]["header"]
        require(header["chain_id"]==CHAIN and integer(header["height"])==height,"Block identity mismatch")
        txs=b["block"]["data"].get("txs") or []
        require(isinstance(txs,list),"Invalid transaction list")
        return {"height":height,"hash":pin(b["block_id"]["hash"],COMET_HASH),"app_hash":header["app_hash"],"time":header["time"],"proposer":header["proposer_address"],"transactions":len(txs)}
    def validators(self,height,block_hash):
        entries=[]
        for page in range(1,11):
            r=self.rpc.query("/validators",height=height,page=page,per_page=100)
            require(integer(r["block_height"])==height,"Validator height mismatch")
            total=integer(r["total"])
            require(0<total<=1000,"Validator set exceeds explorer bound")
            entries.extend(r["validators"])
            if len(entries)==total:break
            require(len(entries)<total and len(r["validators"])>0,"Invalid validator pagination")
        require(len(entries)==total,"Incomplete validator set")
        commit=self.rpc.query("/commit",height=height)
        signed=commit["signed_header"]
        require(signed["header"]["chain_id"]==CHAIN and integer(signed["header"]["height"])==height and pin(signed["commit"]["block_id"]["hash"],COMET_HASH)==block_hash,"Commit identity mismatch")
        signers={s["validator_address"].upper() for s in signed["commit"]["signatures"] if s.get("block_id_flag")==2}
        rows=[{"address":v["address"].upper(),"voting_power":integer(v["voting_power"]),"signed_commit":v["address"].upper() in signers} for v in entries]
        require(len({v["address"] for v in rows})==total and all(COMET_HASH.fullmatch(v["address"].rjust(64,"0")) and len(v["address"])==40 and v["voting_power"]>0 for v in rows),"Invalid validator set")
        power=sum(v["voting_power"] for v in rows)
        signed_power=sum(v["voting_power"] for v in rows if v["signed_commit"])
        return rows,power,signed_power
    def collect(self):
        self.attest(self.rpc)
        s=self.rpc.query("/status")
        require(s["node_info"]["network"]==CHAIN,"Wrong Comet chain")
        sync=s["sync_info"]
        head=integer(sync["latest_block_height"])
        evm_head=quantity(self.rpc.eth("eth_blockNumber",[]))
        height=min(head,evm_head)-1
        require(height>=1,"Waiting for first committed blocks")
        recent=[self.block(h) for h in range(max(1,height-5),height+1)]
        b=recent[-1]
        age=self.now()-timestamp(sync["latest_block_time"])
        rows,power,signed_power=self.validators(height,b["hash"])
        evm=self.rpc.eth("eth_getBlockByNumber",[hex(height),False])
        require(evm and quantity(evm["number"])==height,"EVM block unavailable")
        evm_hash=pin(evm["hash"],HASH)
        supply=self.rpc.eth("eth_call",[{"to":NATIVE,"data":"0x18160ddd"},hex(height)])
        require(isinstance(supply,str) and re.fullmatch(r"0x[0-9a-fA-F]{64}",supply),"Invalid YES supply response")
        elapsed=timestamp(recent[-1]["time"])-timestamp(recent[0]["time"])
        comparison="not_configured"
        if self.independent:
            self.attest(self.independent)
            other=self.block(height,self.independent)
            other_evm=self.independent.eth("eth_getBlockByNumber",[hex(height),False])
            require(other["hash"]==b["hash"] and other["app_hash"]==b["app_hash"] and other_evm and pin(other_evm["hash"],HASH)==evm_hash,"Independent node disagreement")
            comparison="matched"
        require(self.block(height)["hash"]==b["hash"],"Block changed during sampling")
        healthy=sync["catching_up"] is False and -10<=age<=60 and abs(head-evm_head)<=2 and signed_power*3>power*2
        result={"status":"healthy" if healthy else "degraded","chain_id":CHAIN,"evm_chain_id":EVM,
            "observed_at":self.now(),"evm_first_block_hash":self.cfg["evm_first_block_hash"],"comet_first_block_hash":self.cfg["comet_first_block_hash"],"height":height,"latest_comet_height":head,"latest_evm_height":evm_head,
            "block_age_seconds":round(age,1),"independent_comparison":comparison,"evm_block_hash":evm_hash,
            "yes_supply_atoms":str(int(supply,16)),"validator_count":len(rows),"voting_power":str(power),
            "signed_voting_power":str(signed_power),"validators":rows,"recent_blocks":list(reversed(recent)),
            "sample_mean_block_seconds":round(elapsed/(len(recent)-1),2) if elapsed>0 and len(recent)>1 else None,
            "sample_consensus_tx_per_second":round(sum(x["transactions"] for x in recent[1:])/elapsed,3) if elapsed>0 else None,
            "limitations":["Latest sampled commit only, not historical uptime or slashing statistics","Consensus transaction rate is not EVM-only TPS","Supply is current bank-backed YES, not scheduled issuance or circulating supply","Fee totals, issuance reserve progress and relayer delivery require separate indexed evidence"]}
        if self.cfg.get("network_origin"):
            try:
                # Request a fixed path; no browser-controlled upstream URL.
                reader=RPC(self.cfg["network_origin"],self.cfg["network_origin"])
                with reader.opener.open(self.cfg["network_origin"]+"/v1/status",timeout=5) as r:
                    raw=r.read(MAX_RESPONSE+1)
                require(len(raw)<=MAX_RESPONSE,"Network response too large")
                n=json.loads(raw)
                require(n["chainId"]==EVM and n["deployment"].lower()==self.cfg["evm_first_block_hash"],"Network identity mismatch")
                result["platform"]={k:n.get(k) is True for k in ("contractGraphVerified","indexHealthy","spotAvailable","spotIndexHealthy","walletPlansEnabled","auctionAutomationEnabled","bucketSaleAutomationEnabled","poolLeakyAutomationEnabled","nativePathSponsorshipEnabled")}
            except Exception:result["platform"]=None
        else:result["platform"]=None
        return result
    def refresh(self):
        try:result=self.collect()
        except Exception:
            # Never expose private endpoint addresses or RPC error payloads.
            result={"status":"unavailable","reason":"Chain identity, consistency or availability check failed","observed_at":self.now(),"chain_id":CHAIN,"evm_chain_id":EVM}
        with self.lock:self.cached=result
    def snapshot(self):
        with self.lock:r=dict(self.cached)
        if self.now()-r.get("observed_at",0)>90:
            return {"status":"unavailable","reason":"Health sample stale","chain_id":CHAIN,"evm_chain_id":EVM}
        return r
    def lookup(self,kind,value):
        s=self.snapshot()
        require(s["status"]=="healthy","Verified chain sample unavailable")
        self.attest(self.rpc)
        if kind=="block":
            require(re.fullmatch(r"[1-9][0-9]{0,15}",value),"Invalid block height")
            h=int(value);require(h<=s["height"],"Height exceeds confirmed sample")
            return self.block(h)
        if kind=="transaction":
            require(HASH.fullmatch(value),"Invalid transaction hash")
            tx=self.rpc.eth("eth_getTransactionByHash",[value])
            receipt=self.rpc.eth("eth_getTransactionReceipt",[value])
            require(tx and receipt and tx["hash"].lower()==value.lower() and receipt["transactionHash"].lower()==value.lower(),"Transaction not found or pending")
            h=quantity(receipt["blockNumber"])
            require(1<=h<=s["height"] and quantity(tx["blockNumber"])==h,"Transaction not yet confirmed in sample")
            b=self.rpc.eth("eth_getBlockByNumber",[hex(h),False])
            require(b and b["hash"].lower()==receipt["blockHash"].lower()==tx["blockHash"].lower() and value.lower() in {x.lower() for x in b["transactions"]},"Transaction not canonical")
            require(receipt.get("status") in ("0x0","0x1"),"Invalid receipt status")
            gas=quantity(receipt["gasUsed"]);price=quantity(receipt["effectiveGasPrice"])
            return {"hash":value.lower(),"height":h,"block_hash":b["hash"],"from":tx["from"],"to":tx["to"],"value_yes_atoms":str(quantity(tx["value"])),"gas_used":gas,"fee_yes_atoms":str(gas*price),"success":receipt["status"]=="0x1"}
        if kind=="account":
            require(ADDR.fullmatch(value),"Invalid EVM address")
            h=s["height"];b=self.rpc.eth("eth_getBlockByNumber",[hex(h),False])
            require(b and b["hash"].lower()==s["evm_block_hash"],"Sample block changed")
            balance=quantity(self.rpc.eth("eth_getBalance",[value,hex(h)]))
            require(self.rpc.eth("eth_getBlockByNumber",[hex(h),False])["hash"].lower()==s["evm_block_hash"],"Account block changed")
            return {"address":value.lower(),"height":h,"balance_yes_atoms":str(balance)}
        raise ValueError("Unknown lookup")

def server_for(explorer,port):
    slots=threading.BoundedSemaphore(4)
    html=Path(__file__).with_name("index.html").read_bytes()
    js=Path(__file__).with_name("explorer.js").read_bytes()
    css=Path(__file__).with_name("explorer.css").read_bytes()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def setup(self):
            super().setup()
            self.connection.settimeout(10)
        def send(self,status,data,ctype):
            self.send_response(status)
            self.send_header("Content-Type",ctype)
            self.send_header("Content-Length",str(len(data)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(data)
        def reply(self,status,data):
            self.send(status,json.dumps(data,separators=(",",":")).encode(),"application/json")
        def do_GET(self):
            if self.path=="/":return self.send(200,html,"text/html; charset=utf-8")
            if self.path=="/explorer.js":return self.send(200,js,"text/javascript; charset=utf-8")
            if self.path=="/explorer.css":return self.send(200,css,"text/css; charset=utf-8")
            if self.path=="/api/status":return self.reply(200,explorer.snapshot())
            if self.path=="/healthz":
                s=explorer.snapshot()
                return self.reply(200 if s["status"]=="healthy" else 503,{"status":s["status"],"independent_comparison":s.get("independent_comparison")})
            m=re.fullmatch(r"/api/(block|transaction|account)/([0-9a-fA-Fx]{1,66})",self.path)
            if not m:return self.reply(404,{"error":"Unknown endpoint"})
            if not slots.acquire(blocking=False):return self.reply(503,{"error":"Busy"})
            try:self.reply(200,explorer.lookup(*m.groups()))
            except Exception:self.reply(503,{"error":"Lookup unavailable, invalid or not confirmed"})
            finally:slots.release()
        def do_POST(self):self.reply(405,{"error":"Read only"})
    return ThreadingHTTPServer(("127.0.0.1",port),Handler)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--config",required=True);p.add_argument("--port",type=int,default=8077)
    a=p.parse_args();require(1024<=a.port<=65535,"Invalid service port")
    explorer=Explorer(read_config(a.config))
    def poll():
        while True:
            explorer.refresh()
            time.sleep(20)
    threading.Thread(target=poll,daemon=True).start()
    server_for(explorer,a.port).serve_forever()
if __name__=="__main__":main()

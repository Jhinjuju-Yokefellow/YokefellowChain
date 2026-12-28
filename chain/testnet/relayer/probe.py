#!/usr/bin/env python3
"""Read-only Testnet-2 and Injective USDC commissioning checks; no signing."""
import json
from urllib.parse import urlencode
from urllib.request import urlopen, Request
import sys

YF = "http://127.0.0.1:26757"
INJ = "https://testnet.sentry.tm.injective.network:443"
LCD = "https://testnet.sentry.lcd.injective.network:443"
EVM = "https://k8s.testnet.json-rpc.injective.network/"
CONTRACT = "0x0C382e685bbeeFE5d3d9C29e29E341fEE8E84C5d"
FIRST_BLOCK = "E5C63C05B2FC96FD4E3F739CA8BD0D6A81EC8976748B43C735A6A8B73DC74D4D"

def get(url, body=None):
    req=Request(url, data=json.dumps(body).encode() if body else None,
                headers={"Content-Type":"application/json"} if body else {})
    with urlopen(req,timeout=20) as res:
        r=json.load(res)
    if "error" in r:
        raise ValueError(f"RPC error: {r['error']}")
    return r

def rpc_status(url, expected):
    s=get(url+"/status")["result"]
    if s["node_info"]["network"]!=expected or s["sync_info"]["catching_up"] is not False or int(s["sync_info"]["latest_block_height"])<2:
        raise ValueError("Wrong chain or unsynchronized node: "+expected)
    return {"chain":expected,"version":s["node_info"]["version"],
            "height":s["sync_info"]["latest_block_height"],"time":s["sync_info"]["latest_block_time"]}

def evm(method, params):
    return get(EVM,{"jsonrpc":"2.0","id":1,"method":method,"params":params})["result"]

def probe():
    print(json.dumps(rpc_status(YF,"yokefellow-testnet-2")),flush=True)
    b=get(YF+"/block?height=1")["result"]["block_id"]["hash"]
    if b!=FIRST_BLOCK:
        raise ValueError("Wrong Testnet-2 block-one hash")
    print(json.dumps(rpc_status(INJ,"injective-888")),flush=True)
    if int(evm("eth_chainId",[]),16)!=1439:
        raise ValueError("Wrong Injective EVM chain ID")
    if int(evm("eth_call",[{"to":CONTRACT,"data":"0x313ce567"},"latest"]),16)!=6:
        raise ValueError("Unexpected Circle testnet contract decimal count")
    print(json.dumps({"official_circle_testnet_contract":CONTRACT,"decimals":6}),flush=True)
    print(json.dumps({"injective_unbonding":get(LCD+"/cosmos/staking/v1beta1/params")["params"]["unbonding_time"]}),flush=True)
    # A bank denomination is case-sensitive; don't infer it from EVM display casing.
    positive=[]
    for denom in dict.fromkeys(("erc20:"+CONTRACT,"erc20:"+CONTRACT.lower())):
        try:
            coin=get(LCD+"/cosmos/bank/v1beta1/supply/by_denom?"+urlencode({"denom":denom}))["amount"]
            if coin["denom"]!=denom or int(coin["amount"])<0:
                raise ValueError("Unexpected bank response")
            print(json.dumps({"candidate_denom":denom,"supply_atoms":coin["amount"]}),flush=True)
            if int(coin["amount"])>0:
                positive.append(denom)
        except Exception as exc:
            print(json.dumps({"candidate_denom":denom,"error":str(exc)}),flush=True)
            raise
    if len(positive)!=1:
        raise ValueError("No uniquely confirmed positive candidate bank denomination; inspect Injective native mapping")
    print(json.dumps({"candidate_positive_supply_denom":positive[0],"status":"still requires native mapping and real ICS-20 round-trip verification"}),flush=True)

if __name__=="__main__":
    try:
        probe()
    except Exception as e:
        print(f"Commissioning stopped: {e}",file=sys.stderr)
        sys.exit(1)

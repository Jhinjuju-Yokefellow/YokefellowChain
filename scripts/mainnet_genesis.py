#!/usr/bin/env python3
"""Assemble mainnet genesis from explicit public allocations and signed gentxs.

No private keys, disposable validator accounts, test quote assets, or startup.
"""
import argparse
import base64
import copy
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import native_yes_devnet as prior
from network_profile import NETWORKS, network_for, MIN_GAS_PRICE_DEC, GENTX_GAS, GENTX_FEE

CHAIN=NETWORKS["mainnet"].chain_id
EVM=NETWORKS["mainnet"].evm_id
DENOM="yoke"
YEAR_ONE=65871016074533234203852910
TREASURY_CAP=YEAR_ONE-YEAR_ONE*5//100
FOUNDING_BOND=750_000*10**18
SELF_BOND=10**18
OPERATING_BALANCE=10*10**18
MAX_ACTIVE_VALIDATORS=100
MIN_CANDIDATE_VALIDATORS=4
MAX_SUPPORTED_VALIDATORS=NETWORKS["mainnet"].max_supported_validators
FUNDING_MODEL="treasury_delegation_buyout_v3"
FUNDING_MODULE="yokefellow_founding"
FUNDING_ADDRESS="0x"+hashlib.sha256(FUNDING_MODULE.encode()).hexdigest()[:40]

# Identical launch settings for the RC.3 rehearsal and the mainnet candidate.
# The genesis document changes; the reviewed binary and prepared identities do not.
# Jail duration and other upstream slashing fields remain unchanged.
SLASHING_PARAMS = {
    "signed_blocks_window": "10000",
    "min_signed_per_window": "0.500000000000000000",
    "slash_fraction_downtime": "0.000100000000000000",
    "slash_fraction_double_sign": "0.050000000000000000",
}

def apply_slashing_policy(app_state):
    params = app_state.get("slashing", {}).get("params")
    if not isinstance(params, dict) or not SLASHING_PARAMS.keys() <= params.keys():
        raise ValueError("Missing expected native SDK slashing parameters in initialization template")
    params.update(SLASHING_PARAMS)


def read(path):
    return json.loads(Path(path).read_text())

def write_new(path,value):
    with Path(path).open("x") as f:
        json.dump(value,f,indent=2,sort_keys=True)
        f.write("\n")

def atoms(value,positive=True):
    if not isinstance(value,str) or not re.fullmatch(r"0|[1-9][0-9]*",value):
        raise ValueError("All amounts must be explicit integer yoke strings")
    n=int(value)
    if (positive and n==0) or n>TREASURY_CAP:
        raise ValueError("Amount outside permitted genesis range")
    return n

def address(value,hrp="yoke"):
    if not isinstance(value,str) or not re.fullmatch(r"0x[0-9a-fA-F]{40}",value) or int(value,16)==0:
        raise ValueError("Supply explicit nonzero EVM public addresses")
    raw=bytes.fromhex(value[2:])
    alphabet="qpzry9x8gf2tvdw0s3jn54khce6mua7l"
    data=[(int.from_bytes(raw,"big")>>i)&31 for i in range(155,-1,-5)]
    check=1
    for v in [ord(c)>>5 for c in hrp]+[0]+[ord(c)&31 for c in hrp]+data+[0]*6:
        top=check>>25
        check=((check&0x1ffffff)<<5)^v
        for i,g in enumerate((0x3b6a57b2,0x26508e6d,0x1ea119fa,0x3d4233dd,0x2a1462b3)):
            if (top>>i)&1:check^=g
    return hrp+"1"+"".join(alphabet[v] for v in data+[((check^1)>>i)&31 for i in range(25,-1,-5)])

def build(template,spec,network=NETWORKS["mainnet"]):
    g=copy.deepcopy(template)
    if g["chain_id"]!=network.chain_id or network_for(spec["chain_id"], spec["evm_chain_id"])!=network:
        raise ValueError("Wrong genesis network identity")
    if not isinstance(spec["genesis_time"],str):
        raise ValueError("Approve an explicit UTC genesis time")
    when=dt.datetime.fromisoformat(spec["genesis_time"].replace("Z","+00:00"))
    if when.tzinfo is None or when.utcoffset()!=dt.timedelta(0):
        raise ValueError("Genesis time must be UTC")
    g["genesis_time"]=when.isoformat().replace("+00:00","Z")
    s=g["app_state"]
    if s["auth"]["accounts"] or s["bank"]["balances"] or s["bank"]["supply"] or s["genutil"]["gen_txs"] or s["staking"]["validators"] or s["staking"]["delegations"]:
        raise ValueError("Only a fresh empty initialization template is permitted")
    if g.get("validators") or (g.get("consensus") or {}).get("validators"):
        raise ValueError("Unexpected pre-existing consensus validators")
    prior.consensus_block_params(g)["max_gas"]="30000000"
    s["staking"]["params"]["bond_denom"]=DENOM
    s["staking"]["params"]["max_validators"]=MAX_ACTIVE_VALIDATORS
    apply_slashing_policy(s)
    s["mint"]["params"]["mint_denom"]=DENOM
    evm=s["evm"]["params"]
    evm["evm_denom"]=DENOM
    if "extended_denom_options" in evm:
        evm["extended_denom_options"]["extended_denom"]=DENOM
    for k in ("inflation_min","inflation_max","inflation_rate_change"):
        s["mint"]["params"][k]="0.000000000000000000"
    for k in ("inflation","annual_provisions"):
        if k in s["mint"]["minter"]:s["mint"]["minter"][k]="0.000000000000000000"
    s["feemarket"]["params"]["no_base_fee"]=True
    s["feemarket"]["params"]["min_gas_price"]=MIN_GAS_PRICE_DEC
    s["distribution"]["params"]["community_tax"]="0.000000000000000000"
    for section in ("params","deposit_params"):
        for key in ("min_deposit","expedited_min_deposit"):
            for coin in (s["gov"].get(section) or {}).get(key,[]):coin["denom"]=DENOM
    meta=prior.native_yes_metadata()
    meta.update(description="Native YES of Yokefellow Chain",name="Yokefellow Empowerment System")
    if network.name=="testnet":
        meta.update(description="Testnet-only YES; not redeemable or transferable to mainnet",name="Yokefellow Test YES",symbol="TYES")
        meta["uri"]=""
    s["bank"]["denom_metadata"]=[meta]
    s["erc20"]["native_precompiles"]=[prior.NATIVE_ERC20]
    s["erc20"]["token_pairs"]=[{"contract_owner":1,"erc20_address":prior.NATIVE_ERC20,"denom":DENOM,"enabled":True}]
    balances={}
    for allocation in spec["allocations"]:
        addr=address(allocation["address"])
        if addr in balances:raise ValueError("Duplicate allocation")
        balances[addr]=atoms(allocation["amount_yoke"])
    total=sum(balances.values())
    if not 0<total<=TREASURY_CAP:
        raise ValueError("Genesis allocation exceeds first-year treasury share")
    treasury=address(spec["treasury"])
    authority=address(spec["exchange_authority"])
    if treasury==authority or treasury not in balances or authority not in balances:
        raise ValueError("Fund distinct treasury and exchange authority accounts explicitly")
    s["auth"]["accounts"]=[{"@type":"/cosmos.auth.v1beta1.BaseAccount","address":a,"pub_key":None,"account_number":"0","sequence":"0"} for a in sorted(balances)]
    s["bank"]["balances"]=[{"address":a,"coins":[{"denom":DENOM,"amount":str(balances[a])}]} for a in sorted(balances)]
    s["bank"]["supply"]=[{"denom":DENOM,"amount":str(total)}]
    s["yokefellow_yes"]={"treasury":treasury}
    s["yokefellow_exchange"]={"Config":{"authority":authority,"treasury":treasury}}
    evm["active_static_precompiles"]=sorted(set(evm["active_static_precompiles"]+[prior.EXCHANGE,prior.RANDOMNESS_VERIFIER]))
    validators=spec["validators"]
    if spec.get("funding_model")!=FUNDING_MODEL:
        raise ValueError("Old direct-grant genesis is superseded; require explicit treasury buyout funding model")
    supported=[v for v in validators if v.get("funding_role")=="supported"]
    company=[v for v in validators if v.get("funding_role")=="company"]
    if not MIN_CANDIDATE_VALIDATORS<=len(supported)<=network.max_supported_validators or len(company)!=1 or len(validators)!=len(supported)+1:
        raise ValueError(f"Require 4–{network.max_supported_validators} approved independent supported operators and exactly one Yokefellow-owned validator")
    names=[v["moniker"] for v in validators]
    if len(set(names))!=len(names) or any(not isinstance(n,str) or not re.fullmatch(r"[a-z][a-z0-9-]{0,62}",n) for n in names):
        raise ValueError("Use unique approved validator monikers")
    fund=address(spec["funding_account"])
    if fund!=address(FUNDING_ADDRESS):
        raise ValueError("Founding funds must use the protocol-owned module account")
    for i,account in enumerate(s["auth"]["accounts"]):
        if account["address"]==fund:
            base={k:v for k,v in account.items() if k!="@type"}
            s["auth"]["accounts"][i]={"@type":"/cosmos.auth.v1beta1.ModuleAccount","base_account":base,"name":FUNDING_MODULE,"permissions":[]}
    if fund in (treasury,authority) or balances.get(fund)!=len(supported)*(FOUNDING_BOND-SELF_BOND):
        raise ValueError("Fund a separate program account with exactly the planned treasury delegation reserve")
    keys=set();ids=set();operators=set()
    for v in validators:
        op=address(v["operator_address"])
        if op in operators or op in (treasury,authority,fund) or op not in balances:
            raise ValueError("Each validator needs a separate funded operator account")
        operators.add(op)
        node_id=v["node_id"]
        if not isinstance(node_id,str) or not re.fullmatch(r"[a-f0-9]{40}",node_id) or node_id in ids:
            raise ValueError("Invalid or duplicate node ID")
        ids.add(node_id)
        key=v["consensus_public_key"]
        raw=base64.b64decode(key,validate=True)
        if len(raw)!=32 or raw in keys or not any(raw):
            raise ValueError("Invalid or duplicate consensus public key")
        keys.add(raw)
        bond=atoms(v["bond_yoke"])
        expected_bond=FOUNDING_BOND if v["funding_role"]=="company" else SELF_BOND
        if bond!=expected_bond or atoms(v["target_bond_yoke"])!=FOUNDING_BOND or atoms(v["min_self_delegation"])!=SELF_BOND:
            raise ValueError("Require 1 YES self-bond for supported operators or 750,000 YES company self-bond, with 1 YES minimum")
        if balances[op]!=bond+OPERATING_BALANCE:
            raise ValueError("Operator balance must equal self-bond plus approved operating balance; no direct program-principal grants")
    if set(balances)!=operators|{treasury,authority,fund}:
        raise ValueError("Unexpected genesis allocation outside approved accounts")
    plan=funding_plan(spec,network)
    s["yokefellow_founding"]={"version":3,"funding_account":plan["funding_account"],"delegations":plan["delegations"],"company_validator":plan["company_validator"]}
    return g

def funding_plan(spec,network=NETWORKS["mainnet"]):
    """Public genesis funding instructions; applied only by the new initialization hook."""
    supported=[v for v in spec["validators"] if v["funding_role"]=="supported"]
    company=[v for v in spec["validators"] if v["funding_role"]=="company"]
    if len(company)!=1:raise ValueError("Exactly one company validator required")
    return {
        "company_validator":address(company[0]["operator_address"],"yokevaloper"),
        "status":"INITCHAIN_FUNDING_CANDIDATE_NOT_LAUNCH_APPROVAL",
        "chain_id":network.chain_id,
        "funding_account":address(spec["funding_account"]),
        "total_treasury_delegation_yoke":str(len(supported)*(FOUNDING_BOND-SELF_BOND)),
        "delegations":[{"validator_address":address(v["operator_address"],"yokevaloper"),"amount_yoke":str(FOUNDING_BOND-SELF_BOND),"target_total_bond_yoke":str(FOUNDING_BOND)} for v in sorted(supported,key=lambda v:v["moniker"])],
        "activation_gate":"New binary must apply and verify all treasury delegations during InitChain. No public launch until this path and operator quorum pass rehearsal. Settlement and custody require separate end-to-end verification."
    }

def attach(g,spec,files,network=NETWORKS["mainnet"]):
    if g["chain_id"]!=network.chain_id or network_for(spec["chain_id"],spec["evm_chain_id"])!=network:
        raise ValueError("Gentx assembly network mismatch")
    result=copy.deepcopy(g)
    by_addr={address(v["operator_address"],"yokevaloper"):v for v in spec["validators"]}
    seen=set();txs=[]
    for path in files:
        tx=read(path);body=tx["body"];msgs=body["messages"]
        if len(msgs)!=1 or msgs[0]["@type"]!="/cosmos.staking.v1beta1.MsgCreateValidator":
            raise ValueError("Only one create-validator message per gentx")
        m=msgs[0];addr=m["validator_address"]
        v=by_addr.get(addr)
        if v is None or addr in seen:raise ValueError("Unexpected or duplicate gentx validator")
        seen.add(addr)
        if m["pubkey"]!={"@type":"/cosmos.crypto.ed25519.PubKey","key":v["consensus_public_key"]} or m["description"]["moniker"]!=v["moniker"] or m["value"]!={"denom":DENOM,"amount":v["bond_yoke"]}:
            raise ValueError("Gentx differs from approved public identity or bond")
        if m["commission"]!=v["commission"] or m["min_self_delegation"]!=v["min_self_delegation"]:
            raise ValueError("Gentx differs from approved commission or self-delegation")
        if not body.get("memo","").startswith(v["node_id"]+"@"):
            raise ValueError("Gentx memo does not match node ID")
        if len(tx["signatures"])!=1 or not base64.b64decode(tx["signatures"][0],validate=True):
            raise ValueError("Missing signed gentx")
        fee=tx["auth_info"]["fee"]
        if fee["gas_limit"]!=str(GENTX_GAS) or fee["amount"]!=[{"denom":DENOM,"amount":str(GENTX_FEE)}] or fee.get("payer") or fee.get("granter"):
            raise ValueError("Gentx must use the fixed reviewed gas limit and native fee")
        if len(tx["auth_info"]["signer_infos"])!=1:
            raise ValueError("Expected exactly one signer per genesis transaction")
        txs.append((v["moniker"],tx))
    if seen!=set(by_addr):raise ValueError("Require exactly one signed gentx per validator")
    result["app_state"]["genutil"]["gen_txs"]=[tx for _,tx in sorted(txs)]
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=["template","assemble"])
    p.add_argument("--network",choices=NETWORKS,default="mainnet",help="Explicitly choose testnet for test-only keys and state")
    p.add_argument("--template",type=Path,required=True,help="Public genesis JSON from an empty prepared node")
    p.add_argument("--spec",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--binary",type=Path)
    p.add_argument("--gentx",type=Path,action="append",default=[])
    p.add_argument("--funding-plan",type=Path,required=True,help="Separate public unsigned founding delegation plan; not a launch authorization")
    a=p.parse_args()
    if a.output.exists() or a.funding_plan.exists() or a.output.resolve()==a.funding_plan.resolve():raise ValueError("Use distinct new output paths")
    network=NETWORKS[a.network]
    spec=read(a.spec);g=build(read(a.template),spec,network)
    if a.stage=="assemble":
        if not a.binary:raise ValueError("Supply the reviewed mainnet binary for module validation")
        g=attach(g,spec,a.gentx,network)
        with tempfile.TemporaryDirectory(prefix="yf-genesis-check-") as home:
            cfg=Path(home)/"config";cfg.mkdir()
            write_new(cfg/"genesis.json",g)
            subprocess.run([str(a.binary.resolve()),"genesis","validate-genesis","--home",home],check=True)
    elif a.gentx:raise ValueError("The unsigned template stage does not accept gentxs")
    write_new(a.funding_plan,funding_plan(spec,network))
    write_new(a.output,g)
    print(json.dumps({"stage":a.stage,"sha256":hashlib.sha256(a.output.read_bytes()).hexdigest(),"genesis_supply_yoke":g["app_state"]["bank"]["supply"][0]["amount"],"signed_gentxs":len(g["app_state"]["genutil"]["gen_txs"]),"funding_plan":str(a.funding_plan),"fully_bonded":False,"started":False},indent=2))
    if a.stage=="assemble":print("Candidate only: funding specified in genesis, not executed by offline assembly. No public launch until actual InitChain passes.")

if __name__=="__main__":
    main()

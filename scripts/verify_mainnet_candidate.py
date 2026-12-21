#!/usr/bin/env python3
"""Exercise every supported founding-set size using disposable offline signers. Never start a node."""
import base64
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import mainnet_genesis as mg
from network_profile import NETWORKS, GENTX_GAS, GENTX_FEE, MIN_GAS_PRICE_DEC

def run(binary, *args):
    p = subprocess.run([str(binary), *map(str, args)], capture_output=True, text=True)
    if p.returncode:
        # Key creation outputs may contain recovery words. Never print raw stdout/stderr.
        raise RuntimeError("Candidate CLI failed: " + " ".join(map(str, args[:2])) + f" (exit {p.returncode})")
    return p.stdout.strip()

def hex_address(bech):
    alphabet = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
    hrp, data = bech.rsplit("1", 1)
    if hrp != "yoke" or len(data) != 38:
        raise ValueError("Unexpected account address")
    n = 0
    for c in data[:-6]:
        n = (n << 5) | alphabet.index(c)
    h = "0x" + n.to_bytes(20, "big").hex()
    if mg.address(h) != bech:
        raise ValueError("Address round trip failed")
    return h

def main():
    binary = Path(sys.argv[1]).resolve()
    network=NETWORKS[sys.argv[2] if len(sys.argv)>2 else "mainnet"]
    terms = mg.read(Path(__file__).resolve().parents[1]/"chain/mainnet/founding-terms.proposed.json")
    t = terms["validator"]
    assert terms["validators"]*int(t["total_yoke"]) + int(terms["company_validator"]["total_yoke"]) + int(terms["funding_account_reserve_yoke"]) + int(terms["treasury_liquid_yoke"]) + int(terms["exchange_authority_liquid_yoke"]) == int(terms["total_genesis_yoke"])
    assert mg.TREASURY_CAP-int(terms["total_genesis_yoke"]) == int(terms["year_one_treasury_remaining_yoke"])
    with tempfile.TemporaryDirectory(prefix="yf-candidate-disposable-") as td:
        root = Path(td)
        validators, allocations, homes = [], [], []
        for i in range(1,network.max_supported_validators+2):
            company=i==network.max_supported_validators+1
            moniker = "yf-company-validator" if company else f"yf-validator-{i}"
            vterms=terms["company_validator"] if company else t
            node = root / f"node-{i}"
            signer = root / f"signer-{i}"
            run(binary, "init", moniker, "--chain-id", network.chain_id, "--home", node)
            run(binary, "init", f"signer-{i}", "--chain-id", network.chain_id, "--home", signer)
            pub = mg.read(node/"config/priv_validator_key.json")["pub_key"]
            assert pub["type"] == "tendermint/PubKeyEd25519" and len(base64.b64decode(pub["value"], validate=True)) == 32
            node_id = run(binary, "comet", "show-node-id", "--home", node)
            assert re.fullmatch(r"[a-f0-9]{40}", node_id)
            run(binary, "keys", "add", "fixture", "--algo", "eth_secp256k1", "--keyring-backend", "test", "--home", signer, "--output", "json")
            bech = run(binary, "keys", "show", "fixture", "--address", "--keyring-backend", "test", "--home", signer)
            addr = hex_address(bech)
            validators.append(dict(moniker=moniker, node_id=node_id, consensus_public_key=pub["value"],operator_address=addr,funding_role="company" if company else "supported",bond_yoke=vterms["self_bond_yoke"],target_bond_yoke=t["target_bond_yoke"],commission=vterms["commission"],min_self_delegation=vterms["min_self_delegation"]))
            allocations.append(dict(address=addr,amount_yoke=vterms["total_yoke"]))
            homes.append(signer)
        # Disposable independent treasury signer for the signed infrastructure
        # payout regression. Never ship any fixture genesis or signer home.
        treasury_home=root/"treasury-signer"
        run(binary,"init","treasury-signer","--chain-id",network.chain_id,"--home",treasury_home)
        run(binary,"keys","add","fixture","--algo","eth_secp256k1","--keyring-backend","test","--home",treasury_home,"--output","json")
        treasury=hex_address(run(binary,"keys","show","fixture","--address","--keyring-backend","test","--home",treasury_home))
        authority="0x"+"22"*20
        fund=mg.FUNDING_ADDRESS
        # Reuse disposable identities only across isolated offline fixtures.
        all_validators, all_allocations, all_homes = validators, allocations, homes
        template=mg.read(root/"node-1/config/genesis.json")
        source=Path(__file__).resolve().parents[1]/f".sandbox/yokefellow-{network.name}/evmd"
        atom=10**18
        company_total=int(terms["company_validator"]["total_yoke"])
        assert terms["validators"]==mg.MAX_SUPPORTED_VALIDATORS
        assert terms["min_candidate_validators"]==mg.MIN_CANDIDATE_VALIDATORS
        def rejected(spec, reason):
            try:
                mg.build(template,spec,network)
            except ValueError:
                return
            raise AssertionError("Unsafe candidate accepted: "+reason)
        sizes = range(mg.MIN_CANDIDATE_VALIDATORS,network.max_supported_validators+1) if network.name=="mainnet" else (mg.MIN_CANDIDATE_VALIDATORS,mg.MAX_SUPPORTED_VALIDATORS,network.max_supported_validators)
        for n in sizes:
            validators=all_validators[:n]+all_validators[-1:]
            homes=all_homes[:n]+all_homes[-1:]
            reserve=n*(mg.FOUNDING_BOND-mg.SELF_BOND)
            allocations=all_allocations[:n]+all_allocations[-1:]+[
                dict(address=treasury,amount_yoke=terms["treasury_liquid_yoke"]),
                dict(address=authority,amount_yoke=terms["exchange_authority_liquid_yoke"]),
                dict(address=fund,amount_yoke=str(reserve))]
            total=n*(mg.FOUNDING_BOND+mg.OPERATING_BALANCE)+company_total+int(terms["treasury_liquid_yoke"])+int(terms["exchange_authority_liquid_yoke"])
            remaining=mg.TREASURY_CAP-total
            assert remaining>=0
            assert remaining==int(terms["year_one_treasury_remaining_yoke"])+(mg.MAX_SUPPORTED_VALIDATORS-n)*(mg.FOUNDING_BOND+mg.OPERATING_BALANCE)
            spec=dict(chain_id=network.chain_id,evm_chain_id=network.evm_id,genesis_time="2035-01-01T00:00:00Z",treasury=treasury,exchange_authority=authority,funding_account=fund,funding_model=mg.FUNDING_MODEL,allocations=allocations,validators=validators)
            unsigned=mg.build(template,spec,network)
            assert unsigned["app_state"]["bank"]["supply"]==[{"denom":"yoke","amount":str(total)}]
            plan=mg.funding_plan(spec,network)
            assert len(plan["delegations"])==n
            assert sum(int(d["amount_yoke"]) for d in plan["delegations"])==reserve
            assert plan["company_validator"] not in {d["validator_address"] for d in plan["delegations"]}
            assert plan["company_validator"]==mg.address(validators[-1]["operator_address"],"yokevaloper")
            assert unsigned["app_state"]["staking"]["params"]["max_validators"]==100
            assert unsigned["app_state"]["feemarket"]["params"]["min_gas_price"]==MIN_GAS_PRICE_DEC
            bad=copy.deepcopy(spec); bad["evm_chain_id"]=NETWORKS["mainnet" if network.name=="testnet" else "testnet"].evm_id
            rejected(bad,"cross-network EVM ID")
            bad=copy.deepcopy(spec)
            bad["funding_account"]="0x"+"33"*20
            bad["allocations"][-1]["address"]=bad["funding_account"]
            rejected(bad,"ordinary-wallet funding account")
            bad=copy.deepcopy(spec)
            bad["allocations"][-1]["amount_yoke"]=str(reserve+atom)
            rejected(bad,"excess funding reserve")
            bad=copy.deepcopy(spec)
            bad["validators"][-1]["funding_role"]="supported"
            rejected(bad,"missing company role")
            bad=copy.deepcopy(spec)
            bad["validators"][0]["funding_role"]="company"
            rejected(bad,"duplicate company role")
            bad=copy.deepcopy(spec)
            bad["validators"][0]["bond_yoke"]=str(mg.FOUNDING_BOND)
            rejected(bad,"incorrect supported self-bond")
            if n==mg.MIN_CANDIDATE_VALIDATORS:
                bad=copy.deepcopy(spec)
                removed=bad["validators"].pop(0)
                bad["allocations"]=[a for a in bad["allocations"] if a["address"]!=removed["operator_address"]]
                bad["allocations"][-1]["amount_yoke"]=str(reserve-(mg.FOUNDING_BOND-mg.SELF_BOND))
                rejected(bad,"below independent minimum")
            # Fresh signatures for each distinct template; no node startup.
            fixture=root/f"case-{n+1}"
            fixture.mkdir()
            gentxs=[]
            for i,(v,signer) in enumerate(zip(validators,homes),1):
                (signer/"config/genesis.json").write_text(json.dumps(unsigned))
                out=fixture/f"gentx-{i}.json"
                pk=json.dumps({"@type":"/cosmos.crypto.ed25519.PubKey","key":v["consensus_public_key"]})
                run(binary,"genesis","gentx","fixture",v["bond_yoke"]+"yoke","--home",signer,"--keyring-backend","test","--chain-id",network.chain_id,"--moniker",v["moniker"],"--node-id",v["node_id"],"--pubkey",pk,"--ip","192.0.2.1","--p2p-port","26656","--commission-rate","0.10","--commission-max-rate","0.20","--commission-max-change-rate","0.01","--min-self-delegation",v["min_self_delegation"],"--gas",str(GENTX_GAS),"--fees",str(GENTX_FEE)+"yoke","--output-document",out)
                gentxs.append(out)
            final=mg.attach(unsigned,spec,gentxs,network)
            check=fixture/"check";(check/"config").mkdir(parents=True)
            mg.write_new(check/"config/genesis.json",final)
            run(binary,"genesis","validate-genesis","--home",check)
            assert len(final["app_state"]["genutil"]["gen_txs"])==n+1
            env=dict(os.environ,YF_TEST_GENESIS=str(check/"config/genesis.json"),YF_TEST_VALIDATOR_COUNT=str(n+1),YF_TEST_BINARY=str(binary),YF_TEST_SIGNER_HOME=str(homes[0]),YF_TEST_OTHER_SIGNER_HOME=str(homes[1]),YF_TEST_TREASURY_SIGNER_HOME=str(treasury_home))
            subprocess.run(["go","test",".","-run","^TestYokefellowFoundingInit$","-count=1","-v"],cwd=source,env=env,check=True)
            print(f"PASS: {n} independent + 1 company; bonded={(n+1)*mg.FOUNDING_BOND//atom} YES; genesis={total//atom} YES; remaining treasury base units={remaining}",flush=True)
        # Assert actual production CLI-generated config and genesis EVM identity where represented.
        import tomllib
        app=tomllib.loads((root/"node-1/config/app.toml").read_text())
        assert int(app["evm"]["evm-chain-id"])==network.evm_id, "Production EVM chain ID mismatch"
        print(f"PASS: {list(sizes)} independent-operator sizes plus company, disposable gentxs, funding and supply checks, rejected unsafe specs, and in-memory InitChain. No node started; no keys or fixture genesis packaged.")

if __name__=="__main__":
    main()

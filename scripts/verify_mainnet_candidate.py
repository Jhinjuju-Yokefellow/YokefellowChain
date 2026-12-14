#!/usr/bin/env python3
"""Exercise the production binary and twelve offline disposable gentxs. Never start a node."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import mainnet_genesis as mg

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
    terms = mg.read(Path(__file__).resolve().parents[1]/"chain/mainnet/founding-terms.proposed.json")
    t = terms["validator"]
    assert terms["validators"]*int(t["total_yoke"]) + int(terms["company_validator"]["total_yoke"]) + int(terms["funding_account_reserve_yoke"]) + int(terms["treasury_liquid_yoke"]) + int(terms["exchange_authority_liquid_yoke"]) == int(terms["total_genesis_yoke"])
    assert mg.TREASURY_CAP-int(terms["total_genesis_yoke"]) == int(terms["year_one_treasury_remaining_yoke"])
    with tempfile.TemporaryDirectory(prefix="yf-candidate-disposable-") as td:
        root = Path(td)
        validators, allocations, homes = [], [], []
        for i in range(1,terms["total_validators"]+1):
            company=i==terms["total_validators"]
            moniker = "yf-company-validator" if company else f"yf-validator-{i}"
            vterms=terms["company_validator"] if company else t
            node = root / f"node-{i}"
            signer = root / f"signer-{i}"
            run(binary, "init", moniker, "--chain-id", mg.CHAIN, "--home", node)
            run(binary, "init", f"signer-{i}", "--chain-id", mg.CHAIN, "--home", signer)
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
        # Explicitly disposable unspendable example balances; never ship fixture genesis.
        treasury="0x"+"11"*20
        authority="0x"+"22"*20
        fund="0x"+"33"*20
        allocations.extend([dict(address=treasury,amount_yoke=terms["treasury_liquid_yoke"]),dict(address=authority,amount_yoke=terms["exchange_authority_liquid_yoke"]),dict(address=fund,amount_yoke=terms["funding_account_reserve_yoke"])])
        spec=dict(chain_id=mg.CHAIN,evm_chain_id=mg.EVM,genesis_time="2035-01-01T00:00:00Z",treasury=treasury,exchange_authority=authority,funding_account=fund,funding_model=mg.FUNDING_MODEL,allocations=allocations,validators=validators)
        template=mg.read(root/"node-1/config/genesis.json")
        unsigned=mg.build(template,spec)
        assert unsigned["app_state"]["bank"]["supply"] == [{"denom":"yoke","amount":terms["total_genesis_yoke"]}]
        plan=mg.funding_plan(spec)
        assert len(plan["delegations"])==terms["validators"]
        assert sum(int(d["amount_yoke"]) for d in plan["delegations"])==int(terms["funding_account_reserve_yoke"])
        assert unsigned["app_state"]["staking"]["params"]["max_validators"]==100
        gentxs=[]
        for i,(v,signer) in enumerate(zip(validators,homes),1):
            (signer/"config/genesis.json").write_text(json.dumps(unsigned))
            out=root/f"gentx-{i}.json"
            pk=json.dumps({"@type":"/cosmos.crypto.ed25519.PubKey","key":v["consensus_public_key"]})
            run(binary,"genesis","gentx","fixture",v["bond_yoke"]+"yoke","--home",signer,"--keyring-backend","test","--chain-id",mg.CHAIN,"--moniker",v["moniker"],"--node-id",v["node_id"],"--pubkey",pk,"--ip","192.0.2.1","--p2p-port","26656","--commission-rate","0.10","--commission-max-rate","0.20","--commission-max-change-rate","0.01","--min-self-delegation",v["min_self_delegation"],"--output-document",out)
            gentxs.append(out)
        final=mg.attach(unsigned,spec,gentxs)
        check=root/"check";(check/"config").mkdir(parents=True)
        mg.write_new(check/"config/genesis.json",final)
        run(binary,"genesis","validate-genesis","--home",check)
        assert len(final["app_state"]["genutil"]["gen_txs"])==terms["total_validators"]
        assert plan["company_validator"] not in {d["validator_address"] for d in plan["delegations"]}
        assert plan["company_validator"]==mg.address(validators[-1]["operator_address"],"yokevaloper")
        source=Path(__file__).resolve().parents[1]/".sandbox/yokefellow-mainnet/evmd"
        env=dict(os.environ,YF_TEST_GENESIS=str(check/"config/genesis.json"))
        subprocess.run(["go","test",".","-run","^TestYokefellowFoundingInit$","-count=1","-v"],cwd=source,env=env,check=True)
        # Assert actual production CLI-generated config and genesis EVM identity where represented.
        import tomllib
        app=tomllib.loads((root/"node-1/config/app.toml").read_text())
        assert int(app["evm"]["evm-chain-id"])==9653, "Production EVM chain ID mismatch"
        print("PASS: mainnet identity, twelve disposable separate-signer gentxs, initial self-bonds, separate funding reserve, supply credit, module validation and in-memory InitChain treasury delegations. No node started; no keys or fixture genesis packaged.")

if __name__=="__main__":
    main()

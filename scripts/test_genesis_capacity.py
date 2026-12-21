"""Offline structural genesis tests; no real wallets, signatures, or network startup."""
import base64
import copy
import json
from pathlib import Path
import unittest
import mainnet_genesis as mg
from network_profile import NETWORKS

ROOT=Path(__file__).resolve().parents[1]

def fake_addr(i):
    return "0x"+f"{i:040x}"

def candidate(network,n):
    example=json.loads((ROOT/"chain/testnet/genesis-input.example.json").read_text())
    supported=example["validators"][0]
    company=example["validators"][-1]
    vals=[]
    allocations=[]
    for i in range(1,n+2):
        v=copy.deepcopy(company if i==n+1 else supported)
        v.update(moniker="yf-company-validator" if i==n+1 else f"yf-validator-{i}",
                 operator_address=fake_addr(i),node_id=f"{i:040x}",
                 consensus_public_key=base64.b64encode(i.to_bytes(32,"big")).decode())
        vals.append(v)
        allocations.append(dict(address=v["operator_address"],amount_yoke=str(int(v["bond_yoke"])+mg.OPERATING_BALANCE)))
    treasury,authority=fake_addr(1000),fake_addr(1001)
    allocations.extend([dict(address=treasury,amount_yoke=str(100*10**18)),
                        dict(address=authority,amount_yoke=str(100*10**18)),
                        dict(address=mg.FUNDING_ADDRESS,amount_yoke=str(n*(mg.FOUNDING_BOND-mg.SELF_BOND)))])
    spec=dict(chain_id=network.chain_id,evm_chain_id=network.evm_id,genesis_time="2035-01-01T00:00:00Z",
              treasury=treasury,exchange_authority=authority,funding_account=mg.FUNDING_ADDRESS,
              funding_model=mg.FUNDING_MODEL,allocations=allocations,validators=vals)
    template={"chain_id":network.chain_id,"consensus_params":{"block":{}},
              "app_state":{"auth":{"accounts":[]},"bank":{"balances":[],"supply":[]},
                           "genutil":{"gen_txs":[]},"staking":{"validators":[],"delegations":[],"params":{}},
                           "mint":{"params":{},"minter":{}},"evm":{"params":{"active_static_precompiles":[]}},
                           "feemarket":{"params":{}},"distribution":{"params":{}},"gov":{},"erc20":{}}}
    return template,spec

class GenesisCapacity(unittest.TestCase):
    def test_testnet_nineteen_plus_company(self):
        net=NETWORKS["testnet"]
        template,spec=candidate(net,19)
        result=mg.build(template,spec,net)["app_state"]
        self.assertEqual(len(result["yokefellow_founding"]["delegations"]),19)
        self.assertEqual(len(spec["validators"]),20)
        self.assertEqual(mg.FOUNDING_BOND,750_000*10**18)
        self.assertEqual(int(result["bank"]["supply"][0]["amount"]),15_000_400*10**18)
        self.assertEqual(result["staking"]["params"]["max_validators"],100)
        self.assertEqual(result["bank"]["denom_metadata"][0]["symbol"],"TYES")
        self.assertEqual(int(result["bank"]["supply"][0]["amount"]),20*mg.FOUNDING_BOND+20*mg.OPERATING_BALANCE+200*10**18)
        self.assertEqual(sum(int(d["amount_yoke"]) for d in result["yokefellow_founding"]["delegations"]),19*(mg.FOUNDING_BOND-mg.SELF_BOND))

    def test_boundaries_and_production_cap(self):
        for name,accepted,rejected in [("mainnet",19,20),("testnet",19,20)]:
            net=NETWORKS[name]
            for n in range(4,accepted+1):
                template,spec=candidate(net,n)
                self.assertEqual(len(mg.build(template,spec,net)["app_state"]["yokefellow_founding"]["delegations"]),n)
            for n in (3,rejected):
                template,spec=candidate(net,n)
                with self.assertRaisesRegex(ValueError,"approved independent"):
                    mg.build(template,spec,net)

    def test_duplicate_operator_and_wrong_network_rejected(self):
        net=NETWORKS["testnet"]
        template,spec=candidate(net,19)
        spec["validators"][1]["operator_address"]=spec["validators"][0]["operator_address"]
        with self.assertRaisesRegex(ValueError,"separate funded"):
            mg.build(template,spec,net)
        template,spec=candidate(net,19)
        spec["chain_id"]="yokefellow-testnet-1";spec["evm_chain_id"]=9653001
        with self.assertRaises(ValueError):
            mg.build(template,spec,net)

    def test_profile_example_matches_capacity(self):
        for name in ("mainnet","testnet"):
            with self.subTest(network=name): self.check_profile(name)

    def check_profile(self,name):
        net=NETWORKS[name]
        profile=json.loads((ROOT/f"chain/{name}/profile.json").read_text())
        example=json.loads((ROOT/f"chain/{name}/genesis-input.example.json").read_text())
        self.assertEqual((profile["cosmos_chain_id"],profile["evm_chain_id"]),(net.chain_id,net.evm_id))
        self.assertEqual((example["chain_id"],example["evm_chain_id"]),(net.chain_id,net.evm_id))
        self.assertEqual(profile["genesis"]["maximum_supported_validators"],19)
        self.assertEqual(profile["genesis"]["maximum_initial_validators"],20)
        self.assertEqual(profile["genesis"]["supported_target_bond"],str(750000*10**18))
        self.assertEqual(profile["genesis"]["company_validator_bond"],str(750000*10**18))
        self.assertEqual(profile["genesis"]["post_genesis_supported_target_bond"],str(75000*10**18))
        self.assertEqual(sum(v["funding_role"]=="supported" for v in example["validators"]),19)
        self.assertEqual(sum(v["funding_role"]=="company" for v in example["validators"]),1)
        self.assertTrue(all(v["target_bond_yoke"]==str(750000*10**18) for v in example["validators"]))
        self.assertEqual({v["moniker"] for v in example["validators"]},{n["moniker"] for n in profile["nodes"] if n["role"]=="validator"})
        self.assertTrue(all(v["operator_address"] is None and v["consensus_public_key"] is None and v["node_id"] is None for v in example["validators"]))

    def test_revised_monetary_terms(self):
        terms=json.loads((ROOT/"chain/mainnet/founding-terms.proposed.json").read_text())
        self.assertEqual(terms["validators"],19)
        self.assertEqual(terms["total_validators"],20)
        self.assertEqual(int(terms["funding_account_reserve_yoke"]),14_249_981*10**18)
        self.assertEqual(int(terms["total_genesis_yoke"]),15_000_400*10**18)
        self.assertEqual(int(terms["year_one_treasury_remaining_yoke"]),mg.TREASURY_CAP-15_000_400*10**18)
        self.assertEqual(int(terms["post_genesis_admission"]["target_total_bond_yoke"]),75_000*10**18)
        self.assertEqual(int(terms["post_genesis_admission"]["maximum_program_top_up_yoke"]),74_999*10**18)

    def test_missing_gentxs_fail_closed(self):
        net=NETWORKS["testnet"]
        template,spec=candidate(net,19)
        with self.assertRaisesRegex(ValueError,"exactly one signed gentx per validator"):
            mg.attach(mg.build(template,spec,net),spec,[],net)

if __name__=="__main__":
    unittest.main()

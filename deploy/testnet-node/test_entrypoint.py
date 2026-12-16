import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import entrypoint as ep

class Guards(unittest.TestCase):
    def test_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"manifest.json"
            m = dict(status="OFFLINE_VERIFIED_CANDIDATE_NOT_LAUNCH_APPROVAL", network="testnet",
                chain_id=ep.CHAIN, evm_chain_id=ep.EVM_ID, architecture="linux-amd64",
                source_commit=ep.SOURCE, min_gas_price_atomic_yoke="100000000000",binary_sha256="a"*64)
            p.write_text(json.dumps(m))
            self.assertEqual(ep.read_manifest(p), m)
            for key, value in (("chain_id","yokefellow-1"),("evm_chain_id",9653),("source_commit","b"*40),("min_gas_price_atomic_yoke","6000000000000")):
                p.write_text(json.dumps(dict(m, **{key:value})))
                with self.assertRaises(ValueError): ep.read_manifest(p)
    def test_immutable_role(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            self.assertEqual(ep.role_config(base,{}), ("sentry","yf-testnet-sentry"))
            self.assertEqual(ep.role_config(base,{}), ("sentry","yf-testnet-sentry"))
            for env in ({"YF_ROLE":"rpc"},{"YF_ROLE":"validator"},{"YF_MONIKER":"yf-mainnet-sentry"}):
                with self.assertRaises((ValueError,RuntimeError)): ep.role_config(base,env)
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            (base/"node").mkdir()
            with self.assertRaises(RuntimeError): ep.role_config(base,{})
    def test_fresh_and_upgrade(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            (home/"data").mkdir()
            (home/"data/priv_validator_state.json").write_text('{"height":"0"}')
            ep.check_fresh(home)
            ep.check_upgrade(home)
            (home/"data/blockstore.db").mkdir()
            with self.assertRaises(RuntimeError): ep.check_fresh(home)
            (home/"data/upgrade-info.json").write_text("{}")
            with self.assertRaises(RuntimeError): ep.check_upgrade(home)
    def test_storage(self):
        with patch.object(ep.shutil,"disk_usage") as usage:
            usage.return_value.free = ep.MIN_FREE_BYTES - 1
            with self.assertRaises(RuntimeError): ep.check_storage(Path("/data"))
            usage.return_value.free = ep.MIN_FREE_BYTES
            ep.check_storage(Path("/data"))
    def test_peers(self):
        e = dict(YF_PERSISTENT_PEERS="b"*40+"@peer.example:26656",YF_PRIVATE_PEER_IDS="c"*40,YF_EXTERNAL_ADDRESS="sentry.example:12345")
        a = ep.peers_config(e,"a"*40,"sentry")
        self.assertEqual(a.min_gas_prices,ep.GAS)
        self.assertEqual(a.evm_chain_id,ep.EVM_ID)
        for drift in ({"YF_PERSISTENT_PEERS":"a"*40+"@peer.example:26656"},{"YF_PRIVATE_PEER_IDS":"b"*40},
                      {"YF_PRIVATE_PEER_IDS":""},{"YF_PRIVATE_PEER_IDS":"bad"},{"YF_EXTERNAL_ADDRESS":"bad"},
                      {"YF_PERSISTENT_PEERS":"b"*40+"@sentry.example:12345"}):
            with self.assertRaises(ValueError): ep.peers_config(dict(e,**drift),"a"*40,"sentry")
        with self.assertRaises(ValueError): ep.peers_config(e,"a"*40,"rpc")
        self.assertEqual(ep.peers_config(dict(e,YF_PRIVATE_PEER_IDS=""),"a"*40,"rpc").role,"rpc")
    def test_final_genesis_guards(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            (home/"config").mkdir()
            (home/"config/priv_validator_key.json").write_text(json.dumps({"pub_key":{"value":"nonvoting-key"}}))
            args = ep.peers_config(dict(YF_PERSISTENT_PEERS="b"*40+"@peer.example:26656",YF_EXTERNAL_ADDRESS="rpc.example:12345"),"a"*40,"rpc")
            g={"chain_id":ep.CHAIN,"consensus_params":{"block":{"max_gas":"30000000"}},
               "app_state":{"staking":{"params":{"bond_denom":"yoke"}},"evm":{"params":{"evm_denom":"yoke"}},
                   "bank":{"supply":[],"denom_metadata":[{"base":"yoke","symbol":"TYES"}]},
                   "feemarket":{"params":{"min_gas_price":"100000000000.000000000000000000","no_base_fee":True}},
                   "genutil":{"gen_txs":[{"body":{},"signatures":["signed"]} for _ in range(5)]}}}
            ep.check_final_genesis(home,args,g)
            g["chain_id"]="yokefellow-1"
            with self.assertRaises(ValueError): ep.check_final_genesis(home,args,g)
            g["chain_id"]=ep.CHAIN
            g["app_state"]["bank"]["denom_metadata"][0]["symbol"]="YES"
            with self.assertRaises(ValueError): ep.check_final_genesis(home,args,g)
            g["app_state"]["bank"]["denom_metadata"][0]["symbol"]="TYES"
            g["app_state"]["genutil"]["gen_txs"][0]["signatures"]=[]
            with self.assertRaises(ValueError): ep.check_final_genesis(home,args,g)
            g["app_state"]["genutil"]["gen_txs"][0]={"pubkey":"nonvoting-key","signatures":["signed"]}
            with self.assertRaises(RuntimeError): ep.check_final_genesis(home,args,g)

if __name__ == "__main__":
    unittest.main()

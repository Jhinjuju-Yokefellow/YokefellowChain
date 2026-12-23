"""Offline structural fixtures; mocked module validation; no live signatures."""
import argparse
import base64
import copy
import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import mainnet_genesis as mg
from network_profile import NETWORKS,GENTX_GAS,GENTX_FEE
from package_genesis import package,digest
from test_genesis_capacity import candidate

class PackageTest(unittest.TestCase):
    network_name="testnet"
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.now=dt.datetime(2034,12,29,12,tzinfo=dt.timezone.utc)
        self.network=NETWORKS[self.network_name]
        empty,spec=candidate(self.network,19)
        unsigned=mg.build(empty,spec,self.network)
        txs=[]
        for v in spec["validators"]:
            tx={"body":{"messages":[{"@type":"/cosmos.staking.v1beta1.MsgCreateValidator","validator_address":mg.address(v["operator_address"],"yokevaloper"),"pubkey":{"@type":"/cosmos.crypto.ed25519.PubKey","key":v["consensus_public_key"]},"description":{"moniker":v["moniker"]},"value":{"denom":"yoke","amount":v["bond_yoke"]},"commission":v["commission"],"min_self_delegation":v["min_self_delegation"]}],"memo":v["node_id"]+"@192.0.2.1:26656"},"auth_info":{"fee":{"gas_limit":str(GENTX_GAS),"amount":[{"denom":"yoke","amount":str(GENTX_FEE)}]},"signer_infos":[{}]},"signatures":[base64.b64encode(b"fake signature").decode()]}
            f=self.root/(v["moniker"]+".json");mg.write_new(f,tx);txs.append(f)
        self.final=mg.attach(unsigned,spec,txs,self.network)
        self.args=argparse.Namespace(network=self.network_name,empty_template=self.root/"empty.json",unsigned_template=self.root/"unsigned.json",spec=self.root/"spec.json",genesis=self.root/"final.json",binary=self.root/"evmd",build_manifest=self.root/"build.json",peers=self.root/"peers.in",output=self.root/"out",public_peers_reviewed=True)
        for fn,obj in [(self.args.empty_template,empty),(self.args.unsigned_template,unsigned),(self.args.spec,spec),(self.args.genesis,self.final)]:mg.write_new(fn,obj)
        self.args.binary.write_bytes(b"fake binary; NEVER execute")
        self.args.binary_sha=digest(self.args.binary)
        self.args.template_sha=digest(self.args.unsigned_template)
        mg.write_new(self.args.build_manifest,{"network":self.network_name,"chain_id":self.network.chain_id,"evm_chain_id":self.network.evm_id,"architecture":"linux-amd64","source_commit":"a"*40,"binary_sha256":self.args.binary_sha})
        # Public-address-shaped documentation fixtures only; no networking performed.
        self.args.peers.write_text("a"*40+"@8.8.8.8:26656\n"+"b"*40+"@1.1.1.1:26656\n")
        self.spec=spec

    @patch("package_genesis.subprocess.run")
    def test_whitelist_and_exact_bytes(self,run):
        m=package(self.args,self.now)
        self.assertEqual(set(p.name for p in self.args.output.iterdir()),{"genesis.json","manifest.json","peers.txt","STARTUP.md","SHA256SUMS"})
        self.assertEqual(m["genesis_sha256"],digest(self.args.genesis))
        self.assertEqual((self.args.output/"genesis.json").read_bytes(),self.args.genesis.read_bytes())
        self.assertEqual(len(m["roster"]),20)
        self.assertTrue(all(set(v)=={"moniker","role","target_bond_yoke"} for v in m["roster"]))
        self.assertEqual(m["status"],"PREPARED_NOT_LAUNCH_AUTHORIZATION")
        for line in (self.args.output/"SHA256SUMS").read_text().splitlines():
            checksum,file=line.split("  ");self.assertEqual(checksum,digest(self.args.output/file))
        self.assertEqual(run.call_args.args[0][1:3],["genesis","validate-genesis"])
        with self.assertRaises(ValueError):package(self.args,self.now)

    def reject(self):
        with self.assertRaises(ValueError):package(self.args,self.now)
        self.assertFalse(self.args.output.exists())

    def test_wrong_template_hash(self):
        self.args.template_sha="f"*64;self.reject()

    def test_wrong_binary_hash(self):
        self.args.binary.write_bytes(b"modified");self.reject()

    def test_time_too_close(self):
        self.now=dt.datetime(2034,12,31,1,tzinfo=dt.timezone.utc);self.reject()

    def test_genesis_mutated(self):
        final=copy.deepcopy(self.final);final["app_state"]["bank"]["supply"][0]["amount"]="1"
        self.args.genesis.write_text(json.dumps(final));self.reject()

    def test_missing_gentx(self):
        final=copy.deepcopy(self.final);final["app_state"]["genutil"]["gen_txs"].pop()
        self.args.genesis.write_text(json.dumps(final));self.reject()

    def test_private_peer_and_validator_address_blocked(self):
        for peer in ("a"*40+"@10.0.0.5:26656",self.spec["validators"][0]["node_id"]+"@8.8.8.8:26656"):
            self.args.peers.write_text(peer+"\n"+"b"*40+"@1.1.1.1:26656\n");self.reject()

    def test_unreviewed_peers(self):
        self.args.public_peers_reviewed=False;self.reject()

class MainnetPackageTest(PackageTest):
    network_name="mainnet"

if __name__=="__main__":unittest.main()

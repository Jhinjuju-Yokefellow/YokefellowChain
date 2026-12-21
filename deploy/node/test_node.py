import argparse
import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

spec=importlib.util.spec_from_file_location("node",Path(__file__).with_name("node.py"))
node=importlib.util.module_from_spec(spec)
spec.loader.exec_module(node)

class ConfigurationTests(unittest.TestCase):
    def test_toml_scoped_updates(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"config.toml"
            p.write_text('[rpc]\nladdr = "old"\n[p2p]\nladdr = "keep"\n')
            node.set_toml(p,{("rpc","laddr"):"new"})
            self.assertEqual(node.tomllib.loads(p.read_text()),{"rpc":{"laddr":"new"},"p2p":{"laddr":"keep"}})
    def test_missing_field_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"config.toml"
            p.write_text("[rpc]\nunsafe = false\n")
            with self.assertRaises(ValueError):
                node.set_toml(p,{("rpc","missing"):False})
            self.assertEqual(p.read_text(),"[rpc]\nunsafe = false\n")
    def test_duplicate_peers_refused(self):
        a="a"*40+"@example.org:26656"
        with self.assertRaises(ValueError):
            node.peer_ids([a,a])
    def test_validator_firewall(self):
        s=node.firewall(SimpleNamespace(role="validator",sentry_ip=["10.1.0.1","10.2.0.1"]))
        self.assertIn("ip saddr { 10.1.0.1, 10.2.0.1 } tcp dport 26656 accept",s)
        self.assertIn("tcp dport 26656 drop",s)
        self.assertIn("8545",s)
    def test_upgrade_guard(self):
        from unittest.mock import patch
        m={"name":"release","height":"123"}
        with patch.object(node,"marker",return_value=m):
            with self.assertRaises(ValueError):
                node.check_marker({"approved_upgrade":None})
            s={"approved_upgrade":{"name":"release","height":123,"binary_sha":"abc"},"binary_sha":"abc"}
            node.check_marker(s)
            s["binary_sha"]="wrong"
            with self.assertRaises(ValueError):
                node.check_marker(s)

class BootstrapTests(unittest.TestCase):
    def test_named_instance_ports_and_paths(self):
        from unittest.mock import patch
        with patch.multiple(node,USER=node.USER,HOME=node.HOME,CONF=node.CONF,UNIT=node.UNIT,LOCAL_RPC=node.LOCAL_RPC,INSTANCE=node.INSTANCE,OFFSET=node.OFFSET):
            node.select_instance("validator-2",1)
            self.assertEqual(node.port(26656),26756)
            self.assertEqual(node.USER,"yf-validator-2")
            self.assertEqual(str(node.HOME),"/var/lib/yokefellow-instances/validator-2/node")
            self.assertIn("26756",node.firewall(SimpleNamespace(role="validator",sentry_ip=["127.0.0.1"])))
            self.assertNotEqual(node.UNIT,"yokefellow-node.service")

    def test_local_validator_rejects_external_peer(self):
        a=SimpleNamespace(role="validator",peer=["a"*40+"@example.org:26656"],private_peer_id=[],sentry_ip=["127.0.0.1"],bootstrap_local=True)
        with self.assertRaisesRegex(ValueError,"loopback"):
            node.configure(Path("/unused"),a,{})

    def test_standard_validator_rejects_shared_sentry_ip(self):
        a=SimpleNamespace(role="validator",peer=["a"*40+"@127.0.0.1:26656","b"*40+"@127.0.0.1:26756"],private_peer_id=[],sentry_ip=["127.0.0.1","127.0.0.1"],bootstrap_local=False)
        with self.assertRaisesRegex(ValueError,"distinct"):
            node.configure(Path("/unused"),a,{})

class ReviewedNetworkTests(unittest.TestCase):
    def test_outbound_only_keeps_rpc_and_p2p_private(self):
        from unittest.mock import patch
        a=SimpleNamespace(role="validator",peer=["a"*40+"@example.org:26656"],private_peer_id=[],sentry_ip=[],bootstrap_local=False,validator_network="reviewed",external_address=None,min_gas_prices="0.000006yoke",evm_chain_id=9653)
        with patch.object(node,"set_toml") as update:
            node.configure(Path("/unused"),a,{})
            config=update.call_args_list[0].args[1]
            self.assertEqual(config[("p2p","laddr")],"tcp://127.0.0.1:26656")
            self.assertFalse(config[("p2p","pex")])
            self.assertEqual(config[("rpc","laddr")],"tcp://127.0.0.1:26657")
            self.assertFalse(update.call_args_list[1].args[1][("json-rpc","enable")])
        self.assertIn("tcp dport 26656 drop",node.firewall(a))
        self.assertNotIn("ip saddr {  }",node.firewall(a))
        a.peer=[]
        with self.assertRaisesRegex(ValueError,"persistent peers"):
            node.configure(Path("/unused"),a,{})
    def test_reviewed_does_not_allow_public_validator_advertisement(self):
        a=SimpleNamespace(role="validator",peer=["a"*40+"@example.org:26656"],private_peer_id=[],sentry_ip=[],bootstrap_local=False,validator_network="reviewed",external_address="example.org:26656")
        with self.assertRaisesRegex(ValueError,"Only public peers"):
            node.configure(Path("/unused"),a,{})
    def test_reviewed_single_inbound_peer(self):
        from unittest.mock import patch
        a=SimpleNamespace(role="validator",peer=["a"*40+"@example.org:26656"],private_peer_id=[],sentry_ip=["10.1.0.1"],bootstrap_local=False,validator_network="reviewed",external_address=None,min_gas_prices="0.000006yoke",evm_chain_id=9653)
        with patch.object(node,"set_toml") as update:
            node.configure(Path("/unused"),a,{})
            self.assertEqual(update.call_args_list[0].args[1][("p2p","laddr")],"tcp://0.0.0.0:26656")
        self.assertIn("ip saddr { 10.1.0.1 } tcp dport 26656 accept",node.firewall(a))
        self.assertIn("tcp dport 26656 drop",node.firewall(a))

class TestnetIsolationTests(unittest.TestCase):
    def test_testnet_requires_isolated_instance(self):
        from unittest.mock import patch
        with patch.object(node,"INSTANCE",None):
            with self.assertRaisesRegex(ValueError,"separate testnet"):
                node.check_network(*node.TESTNET_IDENTITY)
        with patch.object(node,"INSTANCE","testnet-operator"):
            self.assertEqual(node.check_network(*node.TESTNET_IDENTITY),node.TESTNET_IDENTITY)
            with self.assertRaises(ValueError):
                node.check_network(*node.MAINNET_IDENTITY)
            with self.assertRaises(ValueError):
                node.check_network(*node.TESTNET_IDENTITY,True)
            with self.assertRaises(ValueError):
                node.check_network(node.TESTNET_IDENTITY[0],node.MAINNET_IDENTITY[1])

    def test_launch_rejects_old_floor_and_no_base_fee_drift(self):
        from unittest.mock import patch
        g={"chain_id":node.TESTNET_IDENTITY[0],"consensus_params":{"block":{"max_gas":"30000000"}},
           "app_state":{"staking":{"params":{"bond_denom":"yoke"}},"evm":{"params":{"evm_denom":"yoke"}},
           "bank":{"supply":[]},"feemarket":{"params":{"min_gas_price":"100000000000.000000000000000000","no_base_fee":True}}}}
        a=SimpleNamespace(chain_id=node.TESTNET_IDENTITY[0],evm_chain_id=node.TESTNET_IDENTITY[1],bootstrap_local=False,min_gas_prices=node.GAS_PRICE)
        with patch.object(node,"INSTANCE","testnet-operator"):
            node.check_launch_profile(a,g)
            a.min_gas_prices="0.000006yoke"
            with self.assertRaises(ValueError):node.check_launch_profile(a,g)
            a.min_gas_prices=node.GAS_PRICE
            g["app_state"]["feemarket"]["params"]["no_base_fee"]=False
            with self.assertRaises(ValueError):node.check_launch_profile(a,g)

    def test_wrong_binary_evm_identity_refused(self):
        with tempfile.TemporaryDirectory() as d:
            home=Path(d);(home/"config").mkdir()
            (home/"config/app.toml").write_text("[evm]\nevm-chain-id = 9653\n")
            with self.assertRaisesRegex(ValueError,"Binary-generated EVM identity"):
                node.check_binary_identity(home,node.TESTNET_IDENTITY[1])

class NodeWorkingDirectoryTests(unittest.TestCase):
    def test_new_release_directory_is_not_group_writable(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            source=root/"evmd"
            source.write_bytes(b"test binary")
            releases=root/"yokefellow"/"releases"
            original_stat=Path.stat
            # The test runner need not be root; preserve the actual mode
            # and simulate root ownership for the release directory only.
            def stat(path,*args,**kwargs):
                actual=original_stat(path,*args,**kwargs)
                return SimpleNamespace(st_uid=0,st_mode=actual.st_mode) if path==releases else actual
            old_umask=os.umask(0o002)
            try:
                with patch.object(node,"BIN",releases),patch.object(Path,"stat",stat):
                    target=node.install_binary(source,node.digest(source))
                self.assertEqual(target.read_bytes(),b"test binary")
                self.assertEqual(releases.stat().st_mode & 0o777,0o755)
                self.assertEqual(releases.parent.stat().st_mode & 0o777,0o755)
            finally:
                os.umask(old_umask)

    def test_all_node_commands_use_the_explicit_node_home(self):
        home=Path("/var/lib/yokefellow-instances/testnet-check/.prepared")
        binary=Path("/opt/yokefellow/releases/approved/evmd")
        for args in (("init","check","--chain-id",node.TESTNET_IDENTITY[0]),
                     ("comet","show-node-id"),("genesis","validate-genesis")):
            with self.subTest(args=args), patch.object(node,"run") as run:
                node.run_node(binary,home,*args,capture_output=True,text=True)
                run.assert_called_once_with("runuser","-u",node.USER,"--",binary,*args,
                                            "--home",home,cwd=home,capture_output=True,text=True)

    def test_child_relative_data_stays_inside_node_home(self):
        # Model runuser's retained working directory without requiring root.
        # Execute a real child process, not a mock of subprocess.run.
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            admin=root/"administrator"
            admin.mkdir(mode=0o500)
            home=root/"validator-home"
            home.mkdir(mode=0o700)
            shim=root/"runuser"
            shim.write_text('#!/bin/sh\nshift 3\nexec "$@"\n')
            shim.chmod(0o700)
            original=Path.cwd()
            try:
                os.chdir(admin)
                with patch.dict(os.environ,{"PATH":str(root)+os.pathsep+os.environ["PATH"]}):
                    code="import pathlib,sys; assert pathlib.Path.cwd()==pathlib.Path(sys.argv[2]); pathlib.Path('data').mkdir(); print('ok')"
                    result=node.run_node(sys.executable,home,"-c",code,capture_output=True,text=True)
                self.assertEqual(result.stdout.strip(),"ok")
                self.assertTrue((home/"data").is_dir())
                self.assertFalse((admin/"data").exists())
            finally:
                os.chdir(original)
                admin.chmod(0o700)


class ReprepareTests(unittest.TestCase):
    def fixture(self, root):
        home=root/"node"
        staging=root/".prepared"
        conf=root/"conf"
        conf.mkdir()
        (staging/"config").mkdir(parents=True)
        (staging/"data").mkdir()
        data=staging/"data/priv_validator_state.json"
        node.put_json(data,{"height":"0","round":0,"step":0})
        (staging/"config/app.toml").write_text("[evm]\nevm-chain-id = 9653001\n")
        node.put_json(staging/"config/genesis.json",{"chain_id":"yokefellow-testnet-1"})
        for name in ("node_key.json","priv_validator_key.json"):
            (staging/"config"/name).write_text("mock "+name)
        (staging/"keyring-test").mkdir()
        (staging/"keyring-test"/"wallet").write_text("mock wallet")
        identity={"node_id":"a"*40,"consensus_public_key":{"type":"tendermint/PubKeyEd25519","value":"mock"}}
        record={"role":"validator","moniker":"test","chain_id":"yokefellow-testnet-1","evm_chain_id":9653001,"binary_sha":"a"*64,**identity}
        node.put_json(conf/"prepared.json",record)
        node.put_json(conf/"instance.json",{"name":"testnet-old","slot":8})
        return home,staging,conf,record,identity
    def test_unused_and_dirty_preparations(self):
        with tempfile.TemporaryDirectory() as d:
            _,s,_,rec,_=self.fixture(Path(d))
            self.assertEqual(node.validate_unused_preparation(s,rec),("yokefellow-testnet-1",9653001))
            p=s/"data/priv_validator_state.json"
            for bad in ({"height":"1","round":0,"step":0},{"height":"0","round":1,"step":0},{"height":"0","round":0,"step":0,"signature":"signed"}):
                node.put_json(p,bad)
                with self.assertRaises(ValueError):node.validate_unused_preparation(s,rec)
            node.put_json(p,{"height":"0","round":0,"step":0})
            (s/"data/blockstore.db").mkdir()
            with self.assertRaises(ValueError):node.validate_unused_preparation(s,rec)
            (s/"data/blockstore.db").rmdir()
            with self.assertRaises(ValueError):node.validate_unused_preparation(s,{**rec,"chain_id":"yokefellow-1","evm_chain_id":9653})
    def test_reprepare_retains_keys_wallet_state_and_updates_metadata(self):
        with tempfile.TemporaryDirectory() as d:
            home,staging,conf,rec,identity=self.fixture(Path(d))
            paths=[staging/"config/node_key.json",staging/"config/priv_validator_key.json",staging/"data/priv_validator_state.json",staging/"keyring-test/wallet"]
            before=[p.read_bytes() for p in paths]
            def init(binary,scratch,*args,**kw):
                (scratch/"config").mkdir()
                (scratch/"config/app.toml").write_text("[evm]\nevm-chain-id = 9653002\n")
                node.put_json(scratch/"config/genesis.json",{"chain_id":"yokefellow-testnet-2"})
            args=SimpleNamespace(confirm_unused=True,binary=Path("/unused"),binary_sha="b"*64)
            with patch.multiple(node,HOME=home,CONF=conf,INSTANCE="testnet-old",OFFSET=800,UNIT="yf-unit-test-never-installed.service"),patch.object(node,"root"),patch.object(node,"install_binary",return_value=Path("/unused")),patch.object(node,"public_identity",return_value=identity),patch.object(node,"run_node",side_effect=init),patch.object(node.shutil,"chown"),patch("builtins.print"):
                node.reprepare_testnet(args)
                self.assertEqual([p.read_bytes() for p in paths],before)
                new=node.read_json(conf/"prepared.json")
                self.assertEqual((new["chain_id"],new["evm_chain_id"],new["binary_sha"]),("yokefellow-testnet-2",9653002,"b"*64))
                self.assertEqual(node.validate_unused_preparation(staging,new),node.TESTNET_IDENTITY)
                self.assertFalse(home.exists())
                self.assertFalse((conf/"node.json").exists())
                # Re-running with the same reviewed binary is safe.
                node.reprepare_testnet(args)
                args.confirm_unused=False
                with self.assertRaises(ValueError):node.reprepare_testnet(args)
                args.confirm_unused=True
                home.mkdir()
                with self.assertRaises(ValueError):node.reprepare_testnet(args)
            self.assertEqual([p.read_bytes() for p in paths],before)

if __name__=="__main__":
    unittest.main()

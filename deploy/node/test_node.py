import argparse
import importlib.util
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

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

if __name__=="__main__":
    unittest.main()

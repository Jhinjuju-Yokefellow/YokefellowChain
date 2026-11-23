"""Unit tests for the read-only localnet verifier (no live network needed)."""
import importlib.util
import pathlib
import unittest
from unittest.mock import patch

SCRIPT = pathlib.Path(__file__).with_name("verify-localnet.py")
spec = importlib.util.spec_from_file_location("verify_localnet", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class LocalnetVerificationTests(unittest.TestCase):
    def setUp(self):
        self.endpoints = ("node0", "node1", "node2", "node3")
        self.nodes = [
            {"endpoint": e, "chain_id": "local-4221", "height": 40 + i,
             "catching_up": False}
            for i, e in enumerate(self.endpoints)
        ]

    def test_agreement_at_minimum_height(self):
        with patch.object(module, "inspect_node", side_effect=self.nodes), patch.object(
            module, "block_hash", return_value="ABCD"
        ) as hashes:
            outcome = module.verify(self.endpoints, "local-4221")
        self.assertTrue(outcome["passed"])
        self.assertEqual(outcome["common_height"], 40)
        self.assertEqual(hashes.call_count, 4)
        self.assertTrue(all(c.args[1] == 40 for c in hashes.call_args_list))

    def test_different_hash_rejected(self):
        with patch.object(module, "inspect_node", side_effect=self.nodes), patch.object(
            module, "block_hash", side_effect=["A", "A", "B", "A"]
        ):
            with self.assertRaisesRegex(ValueError, "Block hash mismatch"):
                module.verify(self.endpoints, "local-4221")

    def test_wrong_chain_rejected(self):
        with patch.object(module, "inspect_node", side_effect=self.nodes):
            with self.assertRaisesRegex(ValueError, "Expected chain"):
                module.verify(self.endpoints, "not-local-4221")

    def test_catching_up_rejected(self):
        self.nodes[2]["catching_up"] = True
        with patch.object(module, "inspect_node", side_effect=self.nodes):
            with self.assertRaisesRegex(ValueError, "catching up"):
                module.verify(self.endpoints, "local-4221")

    def test_zero_height_rejected(self):
        self.nodes[0]["height"] = 0
        with patch.object(module, "inspect_node", side_effect=self.nodes):
            with self.assertRaisesRegex(ValueError, "not produced"):
                module.verify(self.endpoints, "local-4221")


if __name__ == "__main__":
    unittest.main()

import copy
import unittest
from mainnet_genesis import apply_slashing_policy, SLASHING_PARAMS

class GenesisSlashingPolicyTests(unittest.TestCase):
    def test_replaces_only_four_fields(self):
        before = {"slashing": {"params": {"signed_blocks_window":"100","min_signed_per_window":"0.500000000000000000","slash_fraction_downtime":"0.010000000000000000","slash_fraction_double_sign":"0.050000000000000000","downtime_jail_duration":"600s"},"signing_infos":[]},"bank":{"balances":[]}}
        expected=copy.deepcopy(before)
        expected["slashing"]["params"].update({"signed_blocks_window":"10000","min_signed_per_window":"0.500000000000000000","slash_fraction_downtime":"0.000100000000000000","slash_fraction_double_sign":"0.050000000000000000"})
        apply_slashing_policy(before)
        self.assertEqual(before,expected)
        apply_slashing_policy(before)
        self.assertEqual(before,expected)
    def test_rejects_incompatible_genesis(self):
        for state in ({}, {"slashing":{"params":{}}}, {"slashing":{"params":[]}}):
            with self.subTest(state=state), self.assertRaises(ValueError): apply_slashing_policy(state)

if __name__ == '__main__': unittest.main()

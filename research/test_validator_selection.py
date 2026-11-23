"""Run from repository root: python -m unittest discover -s research -p 'test_*.py'"""
import random
import unittest

from validator_selection_sim import (
    Operator, committee_size, population, reputation, select_committee, simulate
)


class ValidatorSelectionTests(unittest.TestCase):
    def test_experience_matters_beyond_raw_accuracy(self):
        self.assertGreater(reputation(995, 1000), reputation(10, 10))
        self.assertGreater(reputation(10, 10), reputation(0, 0))
        with self.assertRaises(ValueError):
            reputation(5, 4)

    def test_committee_contains_unique_identities(self):
        candidates = population(20)
        committee = select_committee(candidates, 30, random.Random(12))
        self.assertEqual(len(committee), 30)
        self.assertEqual(len({o.name for o in committee}), 30)

    def test_bond_is_reused_only_after_hold(self):
        op = Operator("alice", "alice", "new", bonds=1)
        op.assign(0, 4)
        self.assertFalse(op.ready(3))
        self.assertTrue(op.ready(4))

    def test_small_pool_avoids_non_bft_committee(self):
        self.assertEqual(committee_size(3, 0.2, 100), 0)
        self.assertEqual(committee_size(4, 0.2, 100), 4)

    def test_more_fake_identities_remain_a_real_attack(self):
        one = simulate(1, rounds=500, seed=7)
        many = simulate(100, rounds=500, seed=7)
        self.assertGreater(many["attacker_share"], one["attacker_share"])

    def test_reproducible(self):
        self.assertEqual(simulate(10, 100), simulate(10, 100))


if __name__ == "__main__":
    unittest.main()

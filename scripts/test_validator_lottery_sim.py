"""Fast deterministic tests for the isolated Yokefellow validator lottery research tool."""
import random
import unittest

import validator_lottery_sim as lottery


class LotteryTests(unittest.TestCase):
    def cfg(self, **changes):
        config = dict(seats=8, yokefellow_seats=2, quotas=(2, 2, 1, 1),
                      honest_per_band=10, attackers_per_band=2,
                      attacker_bonds=4, yokefellow_nodes=2,
                      yokefellow_bonds=4, trials=2, epochs=4)
        config.update(changes)
        return lottery.Config(**config)

    def test_company_seats_are_reserved_and_public_bands_enforced(self):
        cfg = self.cfg()
        roster = lottery.draw_epoch(cfg, lottery.population(cfg), 0, random.Random(9))
        self.assertEqual(len(roster), 8)
        self.assertEqual(len({op.identity for op in roster}), 8)
        self.assertEqual(sum(op.band == "yokefellow" for op in roster), 2)
        for band, quota in zip(lottery.BANDS, cfg.quotas):
            self.assertEqual(sum(op.band == band for op in roster), quota)

    def test_unavailable_collateral_is_not_reused_until_review_finishes(self):
        cfg = self.cfg(seats=4, yokefellow_seats=4, quotas=(0, 0, 0, 0),
                       yokefellow_nodes=1, yokefellow_bonds=1, evidence_epochs=2)
        ops = lottery.population(cfg)
        rng = random.Random(1)
        self.assertEqual(len(lottery.draw_epoch(cfg, ops, 0, rng)), 1)
        self.assertEqual(len(lottery.draw_epoch(cfg, ops, 1, rng)), 0)
        self.assertEqual(len(lottery.draw_epoch(cfg, ops, 2, rng)), 0)
        self.assertEqual(len(lottery.draw_epoch(cfg, ops, 3, rng)), 1)

    def test_extra_collateral_supports_next_assignment_but_not_second_vote_same_epoch(self):
        cfg = self.cfg(seats=4, yokefellow_seats=4, quotas=(0, 0, 0, 0),
                       yokefellow_nodes=1, yokefellow_bonds=2, evidence_epochs=2)
        ops = lottery.population(cfg)
        rng = random.Random(3)
        self.assertEqual(len(lottery.draw_epoch(cfg, ops, 0, rng)), 1)
        self.assertEqual(len(lottery.draw_epoch(cfg, ops, 1, rng)), 1)
        self.assertEqual(len(lottery.draw_epoch(cfg, ops, 2, rng)), 0)
        self.assertEqual(len(lottery.draw_epoch(cfg, ops, 3, rng)), 1)

    def test_sybil_splitting_cannot_create_extra_collateral(self):
        single = lottery.population(self.cfg(sybils_per_attacker=1))
        split = lottery.population(self.cfg(sybils_per_attacker=4))
        for population in (single, split):
            attacker_bonds = sum(len(op.locks) for op in population if op.malicious)
            self.assertEqual(attacker_bonds, 4 * 2 * 4)
        self.assertEqual(sum(op.malicious for op in single), 8)
        self.assertEqual(sum(op.malicious for op in split), 32)

    def test_insufficient_capital_for_sybil_ids_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "requires at least one"):
            lottery.population(self.cfg(sybils_per_attacker=5))

    def test_undersubscribed_group_leaves_vacancies(self):
        cfg = self.cfg(seats=8, yokefellow_seats=3, quotas=(2, 1, 1, 1),
                       yokefellow_nodes=1)
        roster = lottery.draw_epoch(cfg, lottery.population(cfg), 0, random.Random(9))
        self.assertEqual(len(roster), 6)
        self.assertEqual(sum(op.band == "yokefellow" for op in roster), 1)

    def test_reproducible_reports_and_accounting(self):
        cfg = self.cfg()
        first = lottery.simulate(cfg)
        self.assertEqual(first, lottery.simulate(cfg))
        m = first["metrics"]
        self.assertEqual(m["epochs"], 8)
        self.assertEqual(m["completed_assignments"] + m["missed_honest_assignments"]
                         + m["adversarial_assignments"], m["filled_seats"])
        self.assertEqual(m["filled_seats"] + m["unfilled_seats"], cfg.seats * m["epochs"])

    def test_nonzero_stall_with_no_company_and_no_public(self):
        cfg = self.cfg(seats=4, yokefellow_seats=4, quotas=(0, 0, 0, 0),
                       yokefellow_nodes=1, yokefellow_bonds=1,
                       trials=1, epochs=3, evidence_epochs=2)
        report = lottery.simulate(cfg)
        self.assertEqual(report["metrics"]["liveness_stall_epoch_rate"], 1)
        self.assertEqual(report["metrics"]["undersized_epoch_rate"], 1)

    def test_bad_config_is_refused(self):
        with self.assertRaisesRegex(ValueError, "must equal seats"):
            lottery.simulate(self.cfg(quotas=(0, 0, 0, 0)))
        with self.assertRaisesRegex(ValueError, "positive"):
            lottery.simulate(self.cfg(bond_yes=0))
        with self.assertRaisesRegex(ValueError, "between 0 and 1"):
            lottery.simulate(self.cfg(honest_uptime=1.5))


if __name__ == "__main__":
    unittest.main()

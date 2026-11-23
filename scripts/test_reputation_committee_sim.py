"""Offline regression tests for the Yokefellow reputation/committee experiment."""
import random
import unittest
import reputation_committee_sim as m


class ReputationTests(unittest.TestCase):
    def policy(self, **overrides):
        base = dict(seats=12, foundation_seats=2, quotas=(3, 3, 2, 2),
                    honest_per_band=20, attacker_controllers_per_band=2,
                    trials=2, epochs=10, attack_at_epoch=5)
        base.update(overrides)
        return m.Policy(**base)

    def test_confidence_is_not_perfect_for_new_operator(self):
        first = m.Evidence()
        first.observe('success', 0)
        self.assertLess(first.confidence_lower_bound(), .3)
        seasoned = m.Evidence()
        for i in range(150):
            seasoned.observe('success', i)
        self.assertGreater(seasoned.confidence_lower_bound(), .95)

    def test_bands_are_evidence_based(self):
        self.assertEqual(m.seeded_evidence(0).band(0), 'provisional')
        self.assertEqual(m.seeded_evidence(1).band(0), 'developing')
        self.assertEqual(m.seeded_evidence(2).band(0), 'established')
        self.assertEqual(m.seeded_evidence(3).band(0), 'veteran')

    def test_inactivity_reduces_rating_without_false_misconduct(self):
        e = m.seeded_evidence(3)
        self.assertLess(e.rating(100), e.rating(0))
        self.assertEqual(e.faults, 0)

    def test_missed_duties_reduce_score(self):
        good = m.seeded_evidence(3)
        bad = m.seeded_evidence(3)
        for t in range(1, 8):
            good.observe('success', t)
            bad.observe('missed', t)
        self.assertLess(bad.rating(8), good.rating(8))

    def test_malicious_cryptographic_evidence_suspends_even_veteran(self):
        e = m.seeded_evidence(3)
        self.assertEqual(e.band(0), 'veteran')
        e.observe('equivocation', 1)
        self.assertEqual(e.band(2), 'suspended')

    def test_stake_locked_through_evidence_window(self):
        op = m.Operator('id', 'controller', 'host', False, False, [0], m.Evidence())
        op.assign(0, 3)
        self.assertFalse(op.available(1))
        self.assertFalse(op.available(3))
        self.assertTrue(op.available(4))

    def test_lottery_quotas_and_identity_uniqueness(self):
        p = self.policy()
        selected = m.choose(p, m.population(p), 0, random.Random(7))
        self.assertEqual(len(selected), p.seats)
        self.assertEqual(len({o.identity for o in selected}), p.seats)
        self.assertEqual(sum(o.foundation for o in selected), 2)
        self.assertLessEqual(sum(o.evidence.band(0)=='provisional' for o in selected), p.max_provisional_seats)

    def test_provider_cap_and_known_controller_cap(self):
        p = self.policy(identity_controls='known', max_provider_seats=2)
        selected = m.choose(p, m.population(p), 0, random.Random(8))
        pub = [o for o in selected if not o.foundation]
        self.assertEqual(len({o.controller for o in pub}), len(pub))
        counts = [sum(o.provider == k for o in pub) for k in {o.provider for o in pub}]
        self.assertLessEqual(max(counts), 2)

    def test_fixed_collateral_when_splitting_identities(self):
        for aliases in (1, 2, 4):
            p = self.policy(attacker_aliases=aliases)
            adversary = [o for o in m.population(p) if o.adversarial]
            self.assertEqual(sum(len(o.bonds) for o in adversary), 4 * 2 * 4)
            self.assertEqual(len(adversary), 4 * 2 * aliases)

    def test_attack_only_after_long_con_epoch(self):
        p = self.policy(attack_at_epoch=5, attack_mode='equivocate')
        report = m.simulate(p)
        self.assertGreater(report['metrics']['equivocations_assumed_proven'], 0)
        self.assertGreater(report['metrics']['completed_assignments'], 0)

    def test_deterministic_and_accounted(self):
        p = self.policy()
        a = m.simulate(p)
        self.assertEqual(a, m.simulate(p))
        self.assertLessEqual(a['metrics']['seats_filled'], p.seats*p.epochs*p.trials)
        self.assertEqual(a['metrics']['completed_assignments']+a['metrics']['missed_votes']+
                         a['metrics']['equivocations_assumed_proven'], a['metrics']['seats_filled'])

    def test_unfillable_quotas_never_relax_caps(self):
        p = self.policy(foundation_nodes=1, max_provider_seats=1,
                        max_provisional_seats=0, max_low_confidence_seats=0)
        selected = m.choose(p, m.population(p), 0, random.Random(4))
        self.assertEqual(sum(o.foundation for o in selected), 1)
        self.assertLessEqual(sum(o.evidence.band(0)=='provisional' for o in selected), 0)

    def test_refuse_invented_collateral_and_invalid_quotas(self):
        with self.assertRaisesRegex(ValueError, 'each attacking alias'):
            m.population(self.policy(attacker_aliases=5))
        with self.assertRaisesRegex(ValueError, 'must equal seats'):
            m.simulate(self.policy(quotas=(1, 1, 1, 1)))
        with self.assertRaisesRegex(ValueError, 'finite'):
            m.simulate(self.policy(reward_yes=float('nan')))


if __name__ == '__main__':
    unittest.main()

"""Dependency-free, offline security-invariant tests for research slashing simulation."""
import json
import random
import unittest
import evidence_slashing_sim as m


class SlashingModelTests(unittest.TestCase):
    def policy(self, **kwargs):
        d = dict(seats=12, foundation_seats=2, quotas=(3, 3, 2, 2),
                 honest_per_band=20, adversaries_per_band=2, attacker_aliases=2,
                 trials=2, epochs=12, attack_epoch=4,
                 identity_proof_epoch=5, evidence_epochs=4, detection_delay=1,
                 challenge_epochs=2)
        d.update(kwargs)
        return m.Policy(**d)

    def test_history_scores_confidence_and_temporal_decay(self):
        novice = m.seed_record(2)
        veteran = m.seed_record(180)
        self.assertLess(novice.lower_bound(), .5)
        self.assertGreater(veteran.lower_bound(), .95)
        self.assertEqual(novice.band(0), 'provisional')
        self.assertEqual(veteran.band(0), 'veteran')
        self.assertLess(veteran.score(100), veteran.score(0))

    def test_collateral_lock_stays_through_evidence_window(self):
        p = self.policy()
        t = m.Trial(p)
        operator = t.by_name['YF-0']
        b = operator.available_bond(0, p.bond_yes)
        b.lock_until = 0 + p.evidence_epochs + 1
        for epoch in range(0, p.evidence_epochs + 1):
            self.assertFalse(b.available(epoch, p.bond_yes))
        self.assertTrue(b.available(p.evidence_epochs+1, p.bond_yes))

    def test_proven_double_sign_seizes_100pct_and_bans(self):
        p = self.policy()
        t = m.Trial(p)
        o = t.by_name['a-3-0-0']
        b = o.bonds[0]
        b.lock_until = 5
        initial = t.original_total
        claim = t.claim('equivocation', o, b, 0)
        t.process_claims(0)
        self.assertEqual(b.principal, p.bond_yes)
        t.process_claims(1)
        self.assertEqual(claim.status, 'challenged')
        self.assertEqual(b.pending, 1)
        self.assertFalse(b.available(2, p.bond_yes))
        t.process_claims(3)
        self.assertEqual(claim.status, 'upheld')
        self.assertEqual(b.principal, 0)
        self.assertEqual(t.treasury_yes, p.bond_yes)
        self.assertEqual(initial, sum(b.principal for b in t.bonds.values())+t.treasury_yes)
        self.assertTrue(o.banned)

    def test_invalid_evidence_cannot_seize_or_sanction(self):
        p = self.policy()
        t = m.Trial(p)
        o = t.by_name['h-3-0']
        b = o.bonds[0]
        b.lock_until = 5
        claim = t.claim('equivocation', o, b, 0, valid=False)
        t.process_claims(1)
        self.assertEqual(claim.status, 'challenged')
        t.process_claims(3)
        self.assertEqual(claim.status, 'rejected')
        self.assertEqual(b.principal, p.bond_yes)
        self.assertFalse(o.banned)
        self.assertEqual(t.treasury_yes, 0)

    def test_evidence_detected_after_liability_deadline_cannot_seize(self):
        p = self.policy(evidence_epochs=1, detection_delay=3)
        t = m.Trial(p)
        o = t.by_name['a-3-0-0']
        b = o.bonds[0]
        b.lock_until = 2
        claim = t.claim('equivocation', o, b, 0)
        t.process_claims(3)
        self.assertEqual(claim.status, 'expired')
        self.assertFalse(o.banned)
        self.assertEqual(t.treasury_yes, 0)

    def test_timely_challenge_extends_lock_beyond_original_expiry(self):
        p = self.policy(evidence_epochs=2, detection_delay=1, challenge_epochs=7)
        t = m.Trial(p)
        o = t.by_name['a-3-0-0']
        b = o.bonds[0]
        b.lock_until = 3
        claim = t.claim('equivocation', o, b, 0)
        t.process_claims(1)
        t.process_claims(4)
        self.assertFalse(b.available(4, p.bond_yes))
        t.process_claims(8)
        self.assertEqual(claim.status, 'upheld')
        self.assertEqual(b.principal, 0)

    def test_partial_penalty_keeps_insufficient_bond_unavailable(self):
        p = self.policy(slash_bps_repeated_miss=1000)
        t = m.Trial(p)
        o = t.by_name['a-3-0-0']
        b = o.bonds[0]
        b.lock_until = 5
        c = t.claim('repeated_miss', o, b, 0)
        t.process_claims(3)
        self.assertEqual(c.status, 'upheld')
        self.assertEqual(t.treasury_yes, 10)
        self.assertEqual(b.principal, 90)
        self.assertFalse(b.available(100, p.bond_yes))
        self.assertIs(o.available_bond(100, p.bond_yes), o.bonds[1])
        self.assertFalse(o.banned)
        self.assertGreater(o.suspended_until, 3)

    def test_distinct_aliases_dont_multiply_attacker_money(self):
        for alias_count in (1, 2, 4):
            t = m.Trial(self.policy(attacker_aliases=alias_count))
            self.assertEqual(t.adversarial_initial, 4*2*4*100)
            adversaries = [o for o in t.operators if o.malicious]
            self.assertEqual(len(adversaries), 4*2*alias_count)

    def test_bond_ownership_must_match_proof_target(self):
        t = m.Trial(self.policy())
        with self.assertRaisesRegex(ValueError, 'actual collateral owner'):
            t.claim('equivocation', t.by_name['YF-0'],
                    t.by_name['YF-1'].bonds[0], 0)

    def test_verified_identity_fraud_slashes_duplicate_aliases_only(self):
        p = self.policy(identity_proof_fraction=1.0)
        t = m.Trial(p)
        t.reveal_fraud(p.identity_proof_epoch)
        self.assertGreater(len(t.claims), 0)
        self.assertTrue(all(c.kind == 'false_attestation' for c in t.claims))
        t.process_claims(p.identity_proof_epoch+p.detection_delay)
        t.process_claims(p.identity_proof_epoch+p.detection_delay+p.challenge_epochs)
        dup = t.by_name['a-3-0-1']
        primary = t.by_name['a-3-0-0']
        self.assertTrue(dup.banned)
        self.assertTrue(all(b.principal == 0 for b in dup.bonds))
        self.assertFalse(primary.banned)
        self.assertIn('a-3-0', t.known_controllers)

    def test_no_alias_fraud_when_one_identity_per_controller(self):
        p = self.policy(attacker_aliases=1, identity_proof_fraction=1)
        t = m.Trial(p)
        t.reveal_fraud(p.identity_proof_epoch)
        self.assertEqual(len(t.claims), 0)

    def test_foundation_quota_and_1_seat_per_identity(self):
        p = self.policy()
        t = m.Trial(p)
        chosen = t.choose(0)
        self.assertEqual(len(chosen), p.seats)
        self.assertEqual(sum(o.foundation for o, b in chosen), p.foundation_seats)
        self.assertEqual(len({o.identity for o, b in chosen}), len(chosen))
        self.assertTrue(all(b.lock_until == p.evidence_epochs+1 for o,b in chosen))

    def test_seized_funds_never_burned_and_no_new_bonds_minted(self):
        p = self.policy(attack_mode='equivocate', attack_epoch=0, epochs=15,
                        honest_uptime=1)
        t = m.Trial(p)
        original_bonds = len(t.bonds)
        for epoch in range(p.epochs):
            t.tick(epoch)
        self.assertGreater(t.treasury_yes, 0)
        self.assertEqual(len(t.bonds), original_bonds)
        self.assertEqual(t.original_total,
                         t.treasury_yes + sum(b.principal for b in t.bonds.values()))

    def test_deterministic_scenario_and_mode_comparison(self):
        p = self.policy(attack_mode='equivocate', epochs=16)
        a = m.simulate(p)
        self.assertEqual(a, m.simulate(p))
        self.assertGreater(a['capital_yes']['cumulative_seized_across_trials'], 0)
        no = m.simulate(self.policy(attack_mode='equivocate', epochs=16,
                                    enforcement=False))
        self.assertEqual(no['capital_yes']['cumulative_seized_across_trials'], 0)

    def test_eligibility_exhaustion_makes_vacancies_visible(self):
        p = self.policy(attack_mode='equivocate', attack_epoch=0,
                        honest_per_band=0, adversaries_per_band=1,
                        foundation_seats=0, quotas=(3, 3, 3, 3),
                        max_provisional_seats=12, max_low_confidence_seats=12,
                        epochs=20)
        report = m.simulate(p)
        self.assertGreater(report['metrics']['undersized_epoch_rate'], 0)

    def test_refuses_invalid_config(self):
        for attrs in (dict(attacker_aliases=5), dict(identity_proof_fraction=1.1),
                      dict(slash_bps_equivocation=10001), dict(quotas=(0, 0, 0, 0))):
            with self.subTest(attrs=attrs), self.assertRaises(ValueError):
                m.Policy(**{**self.policy().__dict__, **attrs}).validate()


if __name__ == '__main__':
    unittest.main()

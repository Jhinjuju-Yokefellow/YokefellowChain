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
                 challenge_epochs=2, miss_penalty_multiplier=0)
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
        b.liability_until = 0 + p.evidence_epochs + 1
        b.lock_until = b.liability_until
        for epoch in range(0, p.evidence_epochs + 1):
            self.assertFalse(b.available(epoch, p.bond_yes))
        self.assertTrue(b.available(p.evidence_epochs+1, p.bond_yes))

    def test_proven_double_sign_seizes_100pct_and_bans(self):
        p = self.policy()
        t = m.Trial(p)
        o = t.by_name['a-3-0-0']
        b = o.bonds[0]
        b.liability_until = 5
        b.lock_until = 5
        initial = t.original_total
        claim = t.claim('equivocation', o, b, 0)
        t.process_claims(0)
        self.assertEqual(b.principal, p.bond_yes)
        t.process_claims(1)
        self.assertEqual(claim.status, 'challenged')
        self.assertTrue(all(x.pending == 1 for x in o.bonds))
        self.assertFalse(b.available(2, p.bond_yes))
        self.assertIsNone(o.available_bond(2, p.bond_yes))
        t.process_claims(3)
        self.assertEqual(claim.status, 'upheld')
        self.assertTrue(all(x.principal == 0 for x in o.bonds))
        self.assertTrue(all(x.pending == 0 for x in o.bonds))
        self.assertEqual(t.treasury_yes, p.bond_yes * len(o.bonds))
        self.assertEqual(initial, sum(b.principal for b in t.bonds.values())+t.treasury_yes)
        self.assertTrue(o.banned)

    def test_invalid_evidence_cannot_seize_or_sanction(self):
        p = self.policy()
        t = m.Trial(p)
        o = t.by_name['h-3-0']
        b = o.bonds[0]
        b.liability_until = 5
        b.lock_until = 5
        claim = t.claim('equivocation', o, b, 0, valid=False)
        t.process_claims(1)
        self.assertEqual(claim.status, 'challenged')
        self.assertTrue(all(x.pending == 1 for x in o.bonds))
        self.assertIsNone(o.available_bond(2, p.bond_yes))
        t.process_claims(3)
        self.assertEqual(claim.status, 'rejected')
        self.assertTrue(all(x.pending == 0 for x in o.bonds))
        self.assertTrue(all(x.principal == p.bond_yes for x in o.bonds))
        self.assertIs(o.available_bond(3, p.bond_yes), o.bonds[1])
        self.assertFalse(o.banned)
        self.assertEqual(t.treasury_yes, 0)

    def test_operator_scope_seizes_unassigned_and_unlocked_bonds_too(self):
        p = self.policy(attacker_aliases=1, attacker_bonds_per_controller=4)
        t = m.Trial(p)
        o = t.by_name['a-3-0-0']
        self.assertEqual(len(o.bonds), 4)
        assigned = o.bonds[0]
        assigned.liability_until = 5
        assigned.lock_until = 5
        other = t.by_name['a-3-1-0']
        c = t.claim('equivocation', o, assigned, 0)
        t.process_claims(1)
        self.assertEqual(len(c.frozen_bonds), 4)
        self.assertIsNone(o.available_bond(2, p.bond_yes))
        t.process_claims(3)
        self.assertEqual(t.treasury_yes, 4 * p.bond_yes)
        self.assertTrue(all(b.principal == 0 for b in o.bonds))
        self.assertTrue(other.available_bond(3, p.bond_yes))
        self.assertTrue(all(b.principal == p.bond_yes for b in other.bonds))

    def test_assignment_scope_is_research_comparison_only(self):
        p = self.policy(slash_scope='assignment', attacker_aliases=1)
        t = m.Trial(p)
        o = t.by_name['a-3-0-0']
        b = o.bonds[0]
        b.liability_until = 5
        b.lock_until = 5
        c = t.claim('equivocation', o, b, 0)
        t.process_claims(1)
        self.assertEqual(c.frozen_bonds, (b.name,))
        t.process_claims(3)
        self.assertEqual(t.treasury_yes, p.bond_yes)
        self.assertEqual(sum(b.principal for b in o.bonds),
                         p.bond_yes * (len(o.bonds) - 1))
        self.assertTrue(o.banned)

    def test_simultaneous_proven_claims_cannot_seize_twice(self):
        p = self.policy(attacker_aliases=1)
        t = m.Trial(p)
        o = t.by_name['a-3-0-0']
        o.bonds[0].liability_until = 5
        o.bonds[1].liability_until = 5
        first = t.claim('equivocation', o, o.bonds[0], 0)
        second = t.claim('equivocation', o, o.bonds[1], 0)
        t.process_claims(1)
        self.assertTrue(all(b.pending == 2 for b in o.bonds))
        t.process_claims(3)
        self.assertEqual(first.status, 'upheld')
        self.assertEqual(second.status, 'superseded')
        self.assertEqual(t.stats['operators_disqualified'], 1)
        self.assertEqual(t.stats['upheld_equivocation'], 1)
        self.assertEqual(t.treasury_yes, 4 * p.bond_yes)
        self.assertTrue(all(b.pending == 0 for b in o.bonds))

    def test_evidence_detected_after_liability_deadline_cannot_seize(self):
        p = self.policy(evidence_epochs=1, detection_delay=3)
        t = m.Trial(p)
        o = t.by_name['a-3-0-0']
        b = o.bonds[0]
        b.liability_until = 2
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
        b.liability_until = 3
        b.lock_until = 3
        claim = t.claim('equivocation', o, b, 0)
        t.process_claims(1)
        t.process_claims(4)
        self.assertFalse(b.available(4, p.bond_yes))
        t.process_claims(8)
        self.assertEqual(claim.status, 'upheld')
        self.assertEqual(b.principal, 0)


    def test_missed_assignment_extends_bond_but_never_seizes_yes(self):
        p = self.policy(miss_cooldown_base=2, miss_cooldown_cap=16)
        t = m.Trial(p)
        o = t.by_name['h-3-0']
        b = o.bonds[0]
        b.liability_until = 5
        b.lock_until = 5
        o.record.observe('miss', 0)
        t.extend_miss_cooldown(o, b)
        self.assertEqual(b.lock_until, 7)
        self.assertFalse(b.available(6, p.bond_yes))
        self.assertTrue(b.available(7, p.bond_yes))
        self.assertIs(o.available_bond(6, p.bond_yes), o.bonds[1])
        self.assertEqual(b.principal, p.bond_yes)
        self.assertEqual(t.treasury_yes, 0)
        self.assertEqual(t.claims, [])
        self.assertFalse(o.banned)

    def test_worsening_reliability_grows_cooldown_and_success_resets_streak(self):
        p = self.policy(miss_cooldown_base=2, miss_cooldown_cap=16)
        t = m.Trial(p)
        o = t.by_name['h-3-0']
        b = o.bonds[0]
        extras = []
        for epoch in range(5):
            b.liability_until = epoch + p.evidence_epochs + 1
            b.lock_until = b.liability_until
            o.record.observe('miss', epoch)
            t.extend_miss_cooldown(o, b)
            extras.append(b.lock_until - b.liability_until)
        self.assertEqual(extras, [2, 4, 8, 16, 16])
        previous_release = b.lock_until
        o.record.observe('success', 5)
        self.assertEqual(o.record.consecutive_misses, 0)
        self.assertEqual(b.lock_until, previous_release)
        b2 = o.bonds[1]
        b2.liability_until = 11
        b2.lock_until = 11
        o.record.observe('miss', 6)
        t.extend_miss_cooldown(o, b2)
        self.assertEqual(b2.lock_until, 13)
        self.assertEqual(t.treasury_yes, 0)

    def test_rolling_cooldown_escalates_interleaved_misses(self):
        for mode, expected in [('performance', [2, 2, 2, 2, 2]),
                               ('rolling', [2, 4, 8, 16, 16])]:
            with self.subTest(mode=mode):
                p = self.policy(cooldown_mode=mode)
                t = m.Trial(p)
                o = t.by_name['h-3-0']
                b = o.bonds[0]
                delays = []
                for i in range(5):
                    epoch = 100*i
                    o.record.observe('miss', epoch)
                    b.liability_until = epoch + p.evidence_epochs + 1
                    b.lock_until = b.liability_until
                    t.extend_miss_cooldown(o, b)
                    delays.append(b.lock_until-b.liability_until)
                    o.record.observe('success', epoch+25)
                self.assertEqual(delays, expected)
                self.assertEqual(t.stats['honest_rolling_escalations'],
                                 4 if mode == 'rolling' else 0)

    def test_rolling_history_requires_work_to_expire_not_idle_time(self):
        p = self.policy(cooldown_mode='rolling', miss_history_window=4)
        t = m.Trial(p)
        o = t.by_name['h-3-0']
        o.record.observe('miss', 1)
        o.record.observe('success', 2)
        o.record.observe('miss', 1000)
        b = o.bonds[0]
        b.liability_until = 1005
        b.lock_until = 1005
        t.extend_miss_cooldown(o, b)
        self.assertEqual(b.lock_until, 1009)
        for epoch in range(1001, 1005):
            o.record.observe('success', epoch)
        o.record.observe('miss', 2000)
        b.liability_until = 2005
        b.lock_until = 2005
        t.extend_miss_cooldown(o, b)
        self.assertEqual(b.lock_until, 2007)

    def test_rolling_never_weakens_consecutive_escalation(self):
        p = self.policy(cooldown_mode='rolling', miss_history_window=1)
        t = m.Trial(p)
        o = t.by_name['h-3-0']
        b = o.bonds[0]
        for i in range(5):
            o.record.observe('miss', 100*i)
            b.liability_until = 100*i+5
            b.lock_until = b.liability_until
            t.extend_miss_cooldown(o, b)
            self.assertEqual(b.lock_until-b.liability_until,
                             min(16, 2*(2**i)))

    def test_rolling_rule_identical_for_honest_and_adversarial_operators(self):
        p = self.policy(cooldown_mode='rolling')
        t = m.Trial(p)
        for identity in ('h-3-0', 'a-3-0-0'):
            o = t.by_name[identity]
            b = o.bonds[0]
            for i, outcome in enumerate(('miss', 'success', 'miss', 'success', 'miss')):
                o.record.observe(outcome, i)
            b.liability_until = 9
            b.lock_until = 9
            t.extend_miss_cooldown(o, b)
            self.assertEqual(b.lock_until, 17)
            self.assertEqual(b.liability_until, 9)
            self.assertEqual(b.principal, p.bond_yes)
            self.assertFalse(o.banned)
            self.assertTrue(all(x.lock_until == 0 for x in o.bonds[1:]))
        self.assertEqual(t.stats['honest_rolling_extra_lock_epochs'], 6)
        self.assertEqual(t.stats['adversarial_rolling_extra_lock_epochs'], 6)
        self.assertEqual(t.treasury_yes, 0)
        self.assertEqual(t.claims, [])

    def test_rolling_recovery_does_not_shorten_existing_lock(self):
        p = self.policy(cooldown_mode='rolling', miss_history_window=4)
        t = m.Trial(p)
        o = t.by_name['h-3-0']
        for i in range(4):
            o.record.observe('miss', i)
        b = o.bonds[0]
        b.liability_until = 8
        b.lock_until = 8
        t.extend_miss_cooldown(o, b)
        self.assertEqual(b.lock_until, 24)
        for i in range(4, 8):
            o.record.observe('success', i)
        self.assertEqual(b.lock_until, 24)
        self.assertFalse(b.available(23, p.bond_yes))
        self.assertTrue(b.available(24, p.bond_yes))

    def test_rolling_window_validation(self):
        for window in (0, -1, 21, 1.5, True):
            with self.subTest(window=window), self.assertRaises(ValueError):
                self.policy(cooldown_mode='rolling',
                            miss_history_window=window).validate()

    def test_performance_cooldown_changes_future_lottery_eligibility(self):
        common = dict(seats=4, foundation_seats=4, quotas=(0, 0, 0, 0),
                      foundation_nodes=1, foundation_bonds=1,
                      honest_per_band=0, adversaries_per_band=0,
                      evidence_epochs=1, miss_cooldown_base=2, epochs=5,
                      trials=1)
        good = m.Trial(self.policy(**common, honest_uptime=1))
        poor = m.Trial(self.policy(**common, honest_uptime=0))
        for epoch in range(5):
            good.tick(epoch)
            poor.tick(epoch)
        self.assertEqual(good.stats['completed_assignments'], 3)
        self.assertEqual(poor.stats['missed_votes'], 2)
        self.assertEqual(poor.stats['miss_cooldowns_extended'], 2)
        self.assertEqual(poor.treasury_yes, 0)
        self.assertFalse(poor.by_name['YF-0'].banned)

    def test_static_control_disables_performance_delay_not_evidence_window(self):
        p = self.policy(cooldown_mode='static')
        t = m.Trial(p)
        o = t.by_name['h-3-0']
        b = o.bonds[0]
        b.liability_until = 5
        b.lock_until = 5
        o.record.observe('miss', 0)
        t.extend_miss_cooldown(o, b)
        self.assertEqual(b.lock_until, 5)
        self.assertEqual(b.liability_until, 5)

    def test_longer_performance_lock_does_not_extend_evidence_deadline(self):
        p = self.policy(detection_delay=5)
        t = m.Trial(p)
        o = t.by_name['a-3-0-0']
        b = o.bonds[0]
        b.liability_until = 3
        b.lock_until = 20
        c = t.claim('equivocation', o, b, 0)
        t.process_claims(5)
        self.assertEqual(c.status, 'expired')
        self.assertFalse(o.banned)
        self.assertEqual(b.principal, p.bond_yes)

    def test_missed_duties_cannot_be_slashing_claims(self):
        t = m.Trial(self.policy())
        o = t.by_name['h-3-0']
        with self.assertRaisesRegex(ValueError, 'unknown evidence category'):
            t.claim('repeated_miss', o, o.bonds[0], 0)
        self.assertEqual(t.treasury_yes, 0)

    def test_withholding_and_honest_outages_never_slash(self):
        p = self.policy(attack_mode='withhold', attack_epoch=0,
                        honest_uptime=0, epochs=10, enforcement=True)
        t = m.Trial(p)
        for epoch in range(p.epochs):
            t.tick(epoch)
        self.assertGreater(t.stats['missed_votes'], 0)
        self.assertGreater(t.stats['miss_cooldowns_extended'], 0)
        self.assertEqual(t.treasury_yes, 0)
        self.assertEqual(t.claims, [])
        self.assertEqual(t.original_total,
                         sum(b.principal for b in t.bonds.values()))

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

    def test_quorum_strategy_waits_for_blocking_coalition_without_slashing(self):
        p = self.policy(attack_strategy='quorum', attack_threshold=12,
                        attack_mode='withhold', attack_epoch=0,
                        honest_uptime=1, epochs=12, trials=2)
        report = m.simulate(p)
        metrics = report['metrics']
        self.assertEqual(metrics['triggered_attack_epochs'], 0)
        self.assertEqual(metrics['deliberate_withhold_assignments'], 0)
        self.assertGreater(metrics['attacker_honest_participation'], 0)
        self.assertGreater(metrics['waiting_epochs'], 0)
        self.assertEqual(metrics['post_attack_stall_rate'], 0)
        self.assertEqual(report['capital_yes']['cumulative_seized_across_trials'], 0)

    def test_quorum_strategy_strikes_only_with_enough_elected_seats(self):
        p = self.policy(seats=12, foundation_seats=0, quotas=(3, 3, 3, 3),
                        honest_per_band=0, adversaries_per_band=4,
                        attacker_aliases=1, max_provider_seats=12,
                        max_provisional_seats=12, max_low_confidence_seats=12,
                        attack_strategy='quorum', attack_mode='withhold',
                        attack_epoch=0, honest_uptime=1, epochs=1, trials=1)
        t = m.Trial(p)
        selected = t.tick(0)
        self.assertEqual(len(selected), 12)
        self.assertEqual(t.stats['blocking_opportunity_epochs'], 1)
        self.assertEqual(t.stats['triggered_attack_epochs'], 1)
        self.assertEqual(t.stats['deliberate_withhold_assignments'], 12)
        self.assertEqual(t.stats['stalls_during_triggered_attacks'], 1)
        self.assertEqual(t.treasury_yes, 0)
        self.assertEqual(t.claims, [])
        self.assertTrue(all(o.record.consecutive_misses == 1 for o, _ in selected))

    def test_long_con_participates_normally_until_coordinated_strike(self):
        p = self.policy(seats=12, foundation_seats=0, quotas=(3, 3, 3, 3),
                        honest_per_band=0, adversaries_per_band=4,
                        attacker_aliases=1, max_provider_seats=12,
                        max_provisional_seats=12, max_low_confidence_seats=12,
                        attack_strategy='quorum', attack_epoch=1,
                        honest_uptime=1, epochs=2, trials=1)
        t = m.Trial(p)
        first = t.tick(0)
        self.assertEqual(t.stats['triggered_attack_epochs'], 0)
        self.assertEqual(t.stats['attacker_honest_participation'], len(first))
        self.assertEqual(t.stats['completed_assignments'], len(first))
        self.assertEqual(t.stats['deliberate_withhold_assignments'], 0)
        second = t.tick(1)
        self.assertEqual(len(second), 12)
        self.assertEqual(t.stats['triggered_attack_epochs'], 1)
        self.assertEqual(t.stats['deliberate_withhold_assignments'], 12)
        self.assertEqual(t.treasury_yes, 0)

    def test_quorum_threshold_defaults_to_minimum_required_to_block_finality(self):
        p = self.policy(seats=12, foundation_seats=0, quotas=(3, 3, 3, 3),
                        honest_per_band=0, adversaries_per_band=4,
                        attacker_aliases=1, max_provider_seats=12,
                        max_provisional_seats=12, max_low_confidence_seats=12,
                        attack_strategy='quorum', attack_threshold=0,
                        attack_epoch=0, honest_uptime=1, epochs=1, trials=1)
        t = m.Trial(p)
        t.tick(0)
        self.assertEqual(2*p.seats//3 + 1, 9)
        self.assertEqual(t.stats['triggered_attack_epochs'], 1)
        self.assertEqual(t.stats['stalls_after_activation'], 1)

    def test_quorum_strategy_reports_are_deterministic(self):
        p = self.policy(attack_strategy='quorum', attack_mode='withhold',
                        attack_epoch=2, epochs=12, trials=2)
        a = m.simulate(p)
        self.assertEqual(a, m.simulate(p))
        self.assertIn('blocking_opportunity_epochs', a['metrics'])
        self.assertIn('stalls_during_triggered_attacks', a['metrics'])
        self.assertEqual(a['capital_yes']['cumulative_seized_across_trials'], 0)

    def test_veteran_long_con_infiltration_retains_fixed_bond_budget(self):
        original = m.Trial(self.policy(attacker_history='band', attacker_aliases=4))
        veterans = m.Trial(self.policy(attacker_history='veteran', attacker_aliases=4))
        self.assertEqual(original.adversarial_initial, veterans.adversarial_initial)
        self.assertEqual(original.adversarial_initial, 4*2*4*100)
        attacker_records = [o for o in veterans.operators if o.malicious]
        self.assertGreater(len(attacker_records), 0)
        self.assertTrue(all(o.record.band(0) == 'veteran' for o in attacker_records))
        self.assertTrue(any(o.record.band(0) != 'veteran'
                            for o in original.operators if o.malicious))

    def test_established_long_con_accounts_have_established_evidence(self):
        t = m.Trial(self.policy(attacker_history='established'))
        self.assertTrue(all(o.record.band(0) == 'established'
                            for o in t.operators if o.malicious))

    def test_invalid_opportunistic_attack_parameters_rejected(self):
        for kwargs in (
            dict(attacker_history='imaginary'),
            dict(attack_strategy='invalid'),
            dict(attack_strategy='quorum', attack_mode='equivocate'),
            dict(attack_strategy='quorum', attack_threshold=13),
            dict(attack_threshold=-1),
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.policy(**kwargs).validate()

    def test_performance_charge_is_three_rewards_and_earned_back_by_work(self):
        p = self.policy(miss_penalty_multiplier=3, reward_yes=1)
        t = m.Trial(p)
        o = t.by_name['h-3-0']
        start = o.performance_reserve
        principal = sum(b.principal for b in o.bonds)
        t.charge_missed_duty(o)
        self.assertEqual(start - o.performance_reserve, 3)
        self.assertEqual(t.fine_fund, 3)
        self.assertEqual(t.stats['honest_fines_yes'], 3)
        self.assertFalse(o.banned)
        self.assertEqual(sum(b.principal for b in o.bonds), principal)
        for n in range(1, 4):
            t.credit_reward(o)
            self.assertEqual(o.performance_reserve, start - 3 + n)
            self.assertEqual(o.reward_wallet, 0)
        self.assertEqual(t.stats['reserve_yes_earned_back'], 3)
        t.credit_reward(o)
        self.assertEqual(o.reward_wallet, 1)
        t.assert_economy()

    def test_penalty_scales_with_assignment_reward(self):
        p = self.policy(miss_penalty_multiplier=3, reward_yes=2)
        self.assertEqual(p.miss_penalty_yes(), 6)
        t = m.Trial(p)
        o = t.by_name['h-3-0']
        start = o.performance_reserve
        t.charge_missed_duty(o)
        self.assertEqual(o.performance_reserve, start - 6)
        for _ in range(3):
            t.credit_reward(o)
        self.assertEqual(o.performance_reserve, start)
        t.assert_economy()

    def test_only_missed_duties_are_charged_in_stalled_epoch(self):
        p = self.policy(seats=4, foundation_seats=4, quotas=(0, 0, 0, 0),
                        foundation_nodes=1, foundation_bonds=1,
                        honest_per_band=0, adversaries_per_band=0,
                        honest_uptime=0, miss_penalty_multiplier=3,
                        penalty_scope='stall', evidence_epochs=1, epochs=2,
                        trials=1)
        t = m.Trial(p)
        selected = t.tick(0)
        self.assertEqual(len(selected), 1)
        self.assertEqual(t.stats['performance_fines_count'], 1)
        self.assertEqual(t.stats['honest_fines_yes'], 3)
        self.assertEqual(t.fine_fund, 3)
        self.assertEqual(t.claims, [])
        self.assertEqual(t.treasury_yes, 0)
        self.assertFalse(selected[0][0].banned)
        t.assert_economy()

    def test_no_charge_for_successful_voter_even_if_committee_stalls(self):
        p = self.policy(seats=4, foundation_seats=4, quotas=(0, 0, 0, 0),
                        foundation_nodes=1, foundation_bonds=1,
                        honest_per_band=0, adversaries_per_band=0,
                        honest_uptime=1, miss_penalty_multiplier=3,
                        penalty_scope='stall', epochs=1, trials=1)
        t = m.Trial(p)
        t.tick(0)
        self.assertEqual(t.stats['stalls'], 1)
        self.assertEqual(t.stats['completed_assignments'], 1)
        self.assertEqual(t.fine_fund, 0)
        t.assert_economy()

    def test_reserve_depletion_not_malicious_ban_or_base_bond_loss(self):
        p = self.policy(miss_penalty_multiplier=3, performance_reserve_yes=3)
        t = m.Trial(p)
        o = t.by_name['h-3-0']
        self.assertEqual(o.performance_reserve, len(o.bonds) * 3)
        for _ in o.bonds:
            t.charge_missed_duty(o)
        self.assertEqual(o.performance_reserve, 0)
        self.assertIsNone(o.available_bond(100, p.bond_yes))
        self.assertFalse(o.banned)
        self.assertTrue(all(b.principal == p.bond_yes for b in o.bonds))
        t.assert_economy()

    def test_proven_malicious_violation_also_seizes_pledged_performance_reserve(self):
        p = self.policy(miss_penalty_multiplier=3, attacker_aliases=1)
        t = m.Trial(p)
        o = t.by_name['a-3-0-0']
        reserve = o.performance_reserve
        b = o.bonds[0]
        b.liability_until = 5
        b.lock_until = 5
        t.claim('equivocation', o, b, 0)
        t.process_claims(1)
        t.process_claims(3)
        self.assertEqual(o.performance_reserve, 0)
        self.assertEqual(t.seized_reserves, reserve)
        self.assertEqual(t.treasury_yes, p.bond_yes * len(o.bonds))
        self.assertTrue(o.banned)
        t.assert_economy()

    def test_coordinated_withholding_fines_do_not_create_malicious_claims(self):
        p = self.policy(seats=12, foundation_seats=0, quotas=(3, 3, 3, 3),
                        honest_per_band=0, adversaries_per_band=4,
                        attacker_aliases=1, max_provider_seats=12,
                        max_provisional_seats=12, max_low_confidence_seats=12,
                        attack_strategy='quorum', attack_mode='withhold',
                        attack_epoch=0, honest_uptime=1, epochs=1, trials=1,
                        miss_penalty_multiplier=3)
        t = m.Trial(p)
        t.tick(0)
        self.assertEqual(t.stats['deliberate_withhold_assignments'], 12)
        self.assertEqual(t.stats['attacker_fines_yes'], 36)
        self.assertEqual(t.stats['honest_fines_yes'], 0)
        self.assertEqual(t.stats['conflicting_quorum_capacity_epochs'], 1)
        self.assertEqual(t.stats['attacker_only_quorum_capacity_epochs'], 1)
        self.assertEqual(t.claims, [])
        self.assertEqual(t.treasury_yes, 0)
        t.assert_economy()

    def test_bond_penalty_deducts_five_and_requires_full_collateral(self):
        p = self.policy(penalty_source='bond', miss_penalty_multiplier=5)
        t = m.Trial(p)
        o = t.by_name['h-3-0']
        b, spare = o.bonds
        b.liability_until = b.lock_until = 5
        o.record.observe('miss', 0)
        t.extend_miss_cooldown(o, b)
        t.charge_missed_duty(o, b)
        self.assertEqual(b.principal, 95)
        self.assertEqual(spare.principal, 100)
        self.assertEqual(t.fine_fund, 5)
        self.assertEqual(t.principal_fines, 5)
        self.assertEqual(t.treasury_yes, 0)
        self.assertFalse(b.available(100, 100))
        self.assertIs(o.available_bond(100, 100), spare)
        self.assertFalse(o.banned)
        t.credit_reward(o)
        t.prepare_bonds(100)
        self.assertEqual(b.principal, 95)
        t.assert_economy()

    def test_bond_redeposit_spends_wallet_and_obeys_cooldown(self):
        p = self.policy(penalty_source='bond', miss_penalty_multiplier=5,
                        bond_repair='wallet')
        t = m.Trial(p)
        o = t.by_name['h-3-0']
        b = o.bonds[0]
        b.liability_until = 5
        b.lock_until = 7
        wallet = o.reward_wallet
        t.charge_missed_duty(o, b)
        self.assertFalse(t.redeposit_bond(o, b, 6))
        b.pending = 1
        self.assertFalse(t.redeposit_bond(o, b, 7))
        b.pending = 0
        t.prepare_bonds(7)
        self.assertEqual(b.principal, 100)
        self.assertEqual(o.reward_wallet, wallet-5)
        self.assertEqual(t.fine_fund, 5)
        self.assertEqual(t.principal_topups, 5)
        self.assertEqual(t.stats['honest_bonds_restored'], 1)
        self.assertFalse(t.redeposit_bond(o, b, 8))
        t.assert_economy()

    def test_single_underfunded_bond_needs_real_new_wallet_funds(self):
        p = self.policy(penalty_source='bond', miss_penalty_multiplier=5,
                        performance_reserve_yes=0, attacker_aliases=4)
        t = m.Trial(p)
        o = t.by_name['a-3-0-0']
        b = o.bonds[0]
        t.charge_missed_duty(o, b)
        self.assertIsNone(o.available_bond(100, 100))
        self.assertFalse(t.redeposit_bond(o, b, 100))
        for _ in range(5):
            t.credit_reward(o)  # funded work outside this bond assignment
        self.assertTrue(t.redeposit_bond(o, b, 100))
        self.assertEqual(o.reward_wallet, 0)
        self.assertTrue(b.available(100, 100))
        self.assertEqual(t.fine_fund, 5)
        t.assert_economy()

    def test_full_confiscation_after_principal_fine_conserves_funds(self):
        p = self.policy(penalty_source='bond', miss_penalty_multiplier=5)
        t = m.Trial(p)
        o = t.by_name['h-3-0']
        b = o.bonds[0]
        b.liability_until = b.lock_until = 5
        wallet = o.reward_wallet
        t.charge_missed_duty(o, b)
        t.claim('equivocation', o, b, 0)
        t.process_claims(1)
        t.process_claims(3)
        self.assertTrue(o.banned)
        self.assertEqual(t.treasury_yes, 195)
        self.assertEqual(t.fine_fund, 5)
        self.assertEqual(o.reward_wallet, wallet)
        self.assertFalse(t.redeposit_bond(o, b, 100))
        t.assert_economy()

    def test_rolling_principal_fines_escalate_despite_interleaved_successes(self):
        p = self.policy(penalty_source='bond', penalty_scope='miss',
                        penalty_schedule='rolling', miss_penalty_multiplier=5,
                        performance_reserve_yes=100, bond_repair='wallet',
                        cooldown_mode='rolling')
        t = m.Trial(p)
        o = t.by_name['h-3-0']
        b, spare = o.bonds
        fines = [5, 10, 15, 20, 25, 25]
        for i, amount in enumerate(fines):
            epoch = 100*i
            self.assertTrue(b.available(epoch, p.bond_yes))
            self.assertEqual(p.duty_penalty_yes(o.record, prospective=True), amount)
            o.record.observe('miss', epoch)
            b.lock_until = b.liability_until = epoch + p.evidence_epochs + 1
            t.extend_miss_cooldown(o, b)
            t.charge_missed_duty(o, b)
            self.assertEqual(b.principal, 100-amount)
            self.assertEqual(spare.principal, 100)
            self.assertFalse(b.available(epoch+99, 100))
            self.assertFalse(t.redeposit_bond(o, b, b.lock_until-1))
            self.assertTrue(t.redeposit_bond(o, b, b.lock_until))
            self.assertEqual(b.principal, 100)
            o.record.observe('success', epoch+50)
            t.credit_reward(o)
            t.assert_economy()
        self.assertEqual(t.fine_fund, sum(fines))
        self.assertEqual(t.principal_topups, sum(fines))
        self.assertEqual(t.stats['honest_rolling_penalty_extra_yes'], sum(fines)-30)
        self.assertEqual(t.stats['honest_rolling_penalty_escalations'], 5)
        self.assertEqual(t.stats['honest_rolling_penalty_at_cap'], 2)
        self.assertFalse(o.banned)
        self.assertEqual(t.treasury_yes, 0)

    def test_rolling_penalty_history_is_operator_wide_and_expires_by_work(self):
        p = self.policy(penalty_source='bond', penalty_scope='miss',
                        penalty_schedule='rolling', miss_penalty_multiplier=5,
                        penalty_history_window=20)
        t = m.Trial(p)
        o = t.by_name['h-3-0']
        first, second = o.bonds
        o.record.observe('miss', 0)
        t.charge_missed_duty(o, first)
        o.record.observe('success', 10)
        o.record.observe('miss', 20)
        t.charge_missed_duty(o, second)
        self.assertEqual((first.principal, second.principal), (95, 90))
        self.assertEqual(t.fine_fund, 15)
        self.assertEqual(p.duty_penalty_yes(o.record, prospective=True), 15)
        for i in range(20):
            o.record.observe('success', 100+i)
        self.assertEqual(p.duty_penalty_yes(o.record, prospective=True), 5)
        self.assertEqual((first.principal, second.principal), (95, 90))
        self.assertEqual(t.fine_fund, 15)
        t.assert_economy()

    def test_rolling_penalty_uses_same_rule_for_all_and_requires_miss(self):
        p = self.policy(penalty_source='bond', penalty_scope='miss',
                        penalty_schedule='rolling', miss_penalty_multiplier=5)
        t = m.Trial(p)
        for identity in ('h-3-0', 'a-3-0-0'):
            o = t.by_name[identity]
            before = (list(o.record.recent), o.record.assignments)
            self.assertEqual(p.duty_penalty_yes(o.record, prospective=True), 5)
            self.assertEqual((o.record.recent, o.record.assignments), before)
            with self.assertRaises(ValueError):
                t.charge_missed_duty(o, o.bonds[0])
            for i, outcome in enumerate(('miss','success','miss','success','miss')):
                o.record.observe(outcome, i)
            t.charge_missed_duty(o, o.bonds[0])
            self.assertEqual(o.bonds[0].principal, 85)
        self.assertEqual(t.stats['honest_principal_fines_yes'], 15)
        self.assertEqual(t.stats['attacker_principal_fines_yes'], 15)
        t.assert_economy()

    def test_long_financial_history_keeps_sparse_misses_without_changing_elo(self):
        for window, expected in ((20, 5), (100, 25), (200, 25)):
            with self.subTest(window=window):
                p = self.policy(penalty_source='bond', penalty_scope='miss',
                                penalty_schedule='rolling', miss_penalty_multiplier=5,
                                penalty_history_window=window, cooldown_mode='rolling')
                t = m.Trial(p)
                o = t.by_name['h-3-0']
                for i in range(4):
                    o.record.observe('miss', i*21)
                    for j in range(20):
                        o.record.observe('success', i*21+j+1)
                self.assertEqual(len(o.record.recent), 20)
                self.assertEqual(o.record.recent, [1]*20)
                before = list(o.record.penalty_recent)
                self.assertEqual(p.duty_penalty_yes(o.record, prospective=True), expected)
                self.assertEqual(o.record.penalty_recent, before)
                o.record.observe('miss', 1000)
                b = o.bonds[0]
                b.liability_until = b.lock_until = 1005
                t.extend_miss_cooldown(o, b)
                self.assertEqual(b.lock_until, 1007)
                t.charge_missed_duty(o, b)
                self.assertEqual(b.principal, 100-expected)
                t.assert_economy()

    def test_long_penalty_history_expires_at_exact_duty_boundary(self):
        p = self.policy(penalty_source='bond', penalty_scope='miss',
                        penalty_schedule='rolling', miss_penalty_multiplier=5,
                        penalty_history_window=100)
        r = m.seed_record(180)
        r.observe('miss', 0)
        for i in range(98):
            r.observe('success', i+1)
        self.assertEqual(p.duty_penalty_yes(r, prospective=True), 10)
        r.observe('success', 9999)
        self.assertEqual(p.duty_penalty_yes(r, prospective=True), 5)
        for i in range(1100):
            r.observe('success', 10000+i)
        self.assertEqual(len(r.penalty_recent), m.PENALTY_HISTORY_LIMIT)
        self.assertEqual(len(r.recent), m.HISTORY_LIMIT)

    def test_fixed_attacker_capital_limits_funded_identities(self):
        for bond, count in ((100,48), (200,24), (400,12), (800,6)):
            with self.subTest(bond=bond):
                p = self.policy(penalty_source='bond', bond_yes=bond,
                                adversaries_per_band=3, attacker_aliases=4,
                                attacker_bonds_per_controller=4,
                                attacker_principal_budget_yes=4800,
                                attacker_extra_budget_yes=576)
                t = m.Trial(p)
                bad = [o for o in t.operators if o.malicious]
                self.assertEqual(len(bad), count)
                self.assertTrue(all(len(o.bonds)==1 for o in bad))
                self.assertEqual(t.adversarial_initial, 4800)
                self.assertEqual(t.initial_attacker_wallet, 576)
                self.assertEqual(len({o.controller for o in bad}), min(count,12))
                t.assert_economy()

    def test_fixed_budget_rejects_unbacked_or_incompatible_population(self):
        common = dict(penalty_source='bond', attacker_aliases=4,
                      attacker_bonds_per_controller=4,
                      adversaries_per_band=3, attacker_principal_budget_yes=4800)
        for changes in (dict(bond_yes=700), dict(bond_yes=5000),
                        dict(attacker_principal_budget_yes=4900),
                        dict(penalty_source='reserve'),
                        dict(attacker_bonds_per_controller=8)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.policy(**{**common, **changes}).validate()

    def test_financial_window_validation(self):
        for window in (0, -1, 1001, 1.5, True):
            with self.subTest(window=window), self.assertRaises(ValueError):
                self.policy(penalty_history_window=window).validate()

    def test_rolling_penalty_validation(self):
        common = dict(penalty_source='bond', penalty_scope='miss',
                      penalty_schedule='rolling', miss_penalty_multiplier=5)
        for changes in (dict(penalty_schedule='unknown'),
                        dict(penalty_source='reserve'),
                        dict(penalty_scope='stall'),
                        dict(miss_penalty_max_steps=0),
                        dict(miss_penalty_max_steps=21),
                        dict(miss_penalty_max_steps=1.5),
                        dict(bond_yes=25)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.policy(**{**common, **changes}).validate()

    def test_bond_penalty_policy_validation(self):
        for changes in (dict(penalty_source='unknown'), dict(bond_repair='wallet'),
                        dict(penalty_source='bond', miss_penalty_multiplier=100),
                        dict(penalty_source='bond', bond_repair='unknown')):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.policy(**changes).validate()

    def test_invalid_performance_penalties_rejected(self):
        for kwargs in (dict(miss_penalty_multiplier=1),
                       dict(miss_penalty_multiplier=-1),
                       dict(miss_penalty_multiplier=3, performance_reserve_yes=2),
                       dict(miss_penalty_multiplier=3, reward_yes=0),
                       dict(penalty_scope='unknown')):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.policy(**kwargs).validate()

    def test_refuses_invalid_config(self):
        for attrs in (dict(attacker_aliases=5), dict(identity_proof_fraction=1.1),
                      dict(slash_scope='invalid'), dict(quotas=(0, 0, 0, 0)),
                      dict(miss_cooldown_base=20, miss_cooldown_cap=16),
                      dict(cooldown_mode='unsupported')):
            with self.subTest(attrs=attrs), self.assertRaises(ValueError):
                m.Policy(**{**self.policy().__dict__, **attrs}).validate()


if __name__ == '__main__':
    unittest.main()

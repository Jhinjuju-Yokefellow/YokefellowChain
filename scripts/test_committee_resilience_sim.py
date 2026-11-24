"""Regression tests for the isolated committee resilience experiment."""
import random
import unittest
from dataclasses import replace
from types import SimpleNamespace

import committee_resilience_sim as m


def fixture(seats, attackers):
    return [(SimpleNamespace(identity='v'+str(i), malicious=i < attackers), None)
            for i in range(seats)]


class ResilienceTests(unittest.TestCase):
    def policy(self, **kwargs):
        d = dict(seats=20, foundation_seats=4, quotas=(4, 4, 4, 4),
                 honest_per_band=15, adversaries_per_band=2,
                 epochs=8, trials=2, attack_epoch=0, honest_uptime=1.0)
        d.update(kwargs)
        return m.Policy(**d)

    def test_quorum_boundaries(self):
        self.assertEqual(m.quorum(20), 14)
        self.assertEqual(m.quorum(40), 27)
        self.assertEqual(m.quorum(60), 41)

    def test_conflicting_certificates_require_overlapping_adversaries(self):
        for n in (4, 12, 20, 40, 60):
            threshold = 2*m.quorum(n)-n
            self.assertEqual(m.certificate_probe(fixture(n, threshold-1), n, 0)
                             ['conflicting_valid_certificates'], 0)
            self.assertEqual(m.certificate_probe(fixture(n, threshold), n, 0)
                             ['conflicting_valid_certificates'], 1)

    def test_invalid_state_transition_rejected_even_by_unanimous_committee(self):
        result = m.certificate_probe(fixture(20, 20), 20, 0)
        self.assertEqual(result['invalid_transition_rejected_despite_quorum'], 1)
        self.assertEqual(result['invalid_transition_accepted'], 0)
        self.assertEqual(result['conflicting_valid_certificates'], 1)

    def test_certificate_requires_unique_authenticated_members_and_domain(self):
        block = m.Block(1, 'p', 'A', 'source', 'receiver', 5)
        members = {'v'+str(i) for i in range(4)}
        votes = [m.Vote('v'+str(i), 'c', 1, m.block_id(block)) for i in range(3)]
        def check(v, b=block):
            return m.accepts(b, v, members, 'c', 4, {'source': 10}, 1, 'p')
        self.assertTrue(check(votes))
        self.assertFalse(check(votes[:2]))
        self.assertFalse(check([votes[0]]*3))
        self.assertFalse(check(votes[:2]+[replace(votes[2], member='outsider')]))
        for field, value in [('committee', 'other'), ('height', 2), ('block', 'B')]:
            self.assertFalse(check(votes[:2]+[replace(votes[2], **{field: value})]))
        self.assertFalse(check(votes, replace(block, parent='other')))
        self.assertFalse(check(votes, replace(block, amount=-1)))
        self.assertFalse(check(votes, replace(block, amount=11)))
        # A different but independently valid transfer cannot replay old votes.
        self.assertFalse(check(votes, replace(block, amount=4)))
        self.assertFalse(check(votes, replace(block, receiver='different')))

    def test_economic_attack_compares_value_with_foregone_reward_and_fine(self):
        p = self.policy(attacker_motivation='economic', disruption_value_yes=28)
        self.assertFalse(m.should_attack(p, 6))
        self.assertFalse(m.should_attack(p, 7))
        self.assertTrue(m.should_attack(replace(p, disruption_value_yes=29), 7))
        self.assertTrue(m.should_attack(replace(p, attacker_motivation='destructive'), 7))

    def test_strict_bands_and_provider_cap_are_not_relaxed(self):
        p = self.policy(band_policy='strict', max_provider_seats=1)
        trial = m.Trial(p)
        selected = trial.choose(0)
        self.assertEqual(len({o.provider for o, _ in selected}), len(selected))
        self.assertEqual(len({o.identity for o, _ in selected}), len(selected))
        for band, cap in zip(m.base.BANDS, p.quotas):
            self.assertLessEqual(sum(not o.foundation and o.record.band(0) == band
                                     for o, _ in selected), cap)

    def test_known_controller_limit_does_not_assume_hidden_links(self):
        trial = m.Trial(self.policy())
        trial.known_controllers = {o.controller for o in trial.operators if o.malicious}
        selected = trial.choose(0)
        known = [o.controller for o, _ in selected if o.controller in trial.known_controllers]
        self.assertEqual(len(known), len(set(known)))

    def test_replacement_probe_does_not_change_collateral_or_authorize_new_committee(self):
        p = self.policy(honest_uptime=0.0, retry_rounds=0, check_replacement=1)
        trial = m.Trial(p)
        selected = trial.tick(0)
        self.assertEqual(trial.stats['replacement_probes'], 1)
        self.assertEqual(trial.stats['replacement_authorized'], 0)
        self.assertEqual(sum(b.lock_until > 0 for b in trial.bonds.values()), len(selected))
        self.assertEqual(trial.stats['performance_fines_count'], len(selected))
        self.assertEqual(trial.stats['completed_assignments'], 0)
        trial.assert_economy()

    def test_replacement_candidate_excludes_previous_identities_without_locking(self):
        trial = m.Trial(self.policy())
        first = trial.choose(0)
        before = {b.name: b.lock_until for b in trial.bonds.values()}
        excluded = {o.identity for o, _ in first}
        other = m.select_candidates(trial, 0, random.Random(1), excluded)
        self.assertFalse(excluded.intersection(o.identity for o, _ in other))
        self.assertEqual(before, {b.name: b.lock_until for b in trial.bonds.values()})

    def test_retries_retain_valid_votes_without_paying_twice(self):
        p = self.policy(attack_epoch=100, honest_uptime=1.0, retry_rounds=5)
        trial = m.Trial(p)
        # Primary draws fail; separate diagnostic draws recover.
        class FailPrimary:
            def shuffle(self, items):
                pass
            def random(self):
                return 1.0
        trial.rng = FailPrimary()
        selected = trial.tick(0)
        self.assertEqual(trial.stats['initial_stalls'], 1)
        self.assertEqual(trial.stats['same_committee_recoveries'], 1)
        self.assertEqual(trial.stats['unresolved_stalls'], 0)
        self.assertEqual(trial.stats['completed_assignments'], len(selected))
        self.assertEqual(trial.initial_reward_pool-trial.reward_pool, len(selected)*p.reward_yes)
        self.assertEqual(trial.stats['performance_fines_count'], 0)
        trial.assert_economy()

    def test_persistent_withholding_is_not_cured_by_retry(self):
        p = self.policy(seats=4, foundation_seats=0, quotas=(1,1,1,1),
                        honest_per_band=0, adversaries_per_band=2,
                        max_provisional_seats=4, max_low_confidence_seats=4,
                        retry_rounds=3, check_replacement=0)
        trial = m.Trial(p)
        selected = trial.tick(0)
        self.assertEqual(len(selected), 4)
        self.assertEqual(trial.stats['unresolved_stalls'], 1)
        self.assertEqual(trial.stats['retry_rounds_used'], 3)
        self.assertEqual(trial.stats['performance_fines_count'], 4)
        self.assertEqual(trial.stats['operators_disqualified'], 0)
        trial.assert_economy()

    def test_economic_decline_does_not_charge_attacker(self):
        p = self.policy(seats=4, foundation_seats=0, quotas=(1,1,1,1),
                        honest_per_band=0, adversaries_per_band=2,
                        max_provisional_seats=4, max_low_confidence_seats=4,
                        attacker_motivation='economic', disruption_value_yes=0)
        trial = m.Trial(p)
        selected = trial.tick(0)
        self.assertEqual(len(selected), 4)
        self.assertEqual(trial.stats['economic_declines'], 1)
        self.assertEqual(trial.stats['unresolved_stalls'], 0)
        self.assertEqual(trial.stats['attacker_fines_yes'], 0)
        self.assertEqual(trial.stats['attacker_rewards_yes'], 4)

    def test_replacement_diagnostics_do_not_change_primary_or_retry_sequence(self):
        p = self.policy(retry_rounds=3, honest_uptime=.8)
        a = m.simulate(replace(p, check_replacement=0))
        b = m.simulate(replace(p, check_replacement=1))
        for key in ('unresolved_stalls', 'triggered_attack_epochs', 'completed_assignments',
                    'conflicting_valid_certificates'):
            self.assertEqual(a['metrics'][key], b['metrics'][key])
        self.assertEqual(a['economy_mean_yes_per_trial'], b['economy_mean_yes_per_trial'])

    def test_rolling_cooldown_is_enforced_in_resilience_selection(self):
        common = dict(seats=4, foundation_seats=4, quotas=(0,0,0,0),
                      foundation_nodes=1, foundation_bonds=1, honest_per_band=0,
                      adversaries_per_band=0, honest_uptime=0, retry_rounds=0,
                      check_replacement=0, epochs=10, trials=1)
        for mode, expected in [('performance', 1), ('rolling', 0)]:
            with self.subTest(mode=mode):
                trial = m.Trial(self.policy(**common, cooldown_mode=mode))
                op = trial.operators[0]
                op.record.observe('miss', -10)
                op.record.observe('success', -5)
                self.assertEqual(len(trial.tick(0)), 1)
                self.assertEqual(op.bonds[0].lock_until, 7 if mode == 'performance' else 9)
                self.assertEqual(len(trial.tick(7)), expected)
                self.assertEqual(trial.stats['honest_performance_lock_excluded_epochs'],
                                 1 if mode == 'rolling' else 0)
                self.assertFalse(op.banned)
                self.assertEqual(op.bonds[0].principal, trial.p.bond_yes)
                trial.assert_economy()

    def test_rolling_report_separates_cooldown_burdens_and_is_deterministic(self):
        p = self.policy(cooldown_mode='rolling', honest_uptime=.75,
                        epochs=20, retry_rounds=0)
        report = m.simulate(p)
        self.assertEqual(report, m.simulate(p))
        metrics = report['metrics']
        self.assertEqual(metrics['additional_lock_epochs'],
                         metrics['honest_additional_lock_epochs'] +
                         metrics['adversarial_additional_lock_epochs'])
        self.assertEqual(metrics['miss_cooldowns_extended'],
                         metrics['honest_cooldown_extensions'] +
                         metrics['adversarial_cooldown_extensions'])
        for group in ('honest', 'adversarial'):
            self.assertGreaterEqual(metrics[group+'_performance_lock_exclusion_rate'], 0)
            self.assertLessEqual(metrics[group+'_performance_lock_exclusion_rate'], 1)

    def test_bond_penalty_on_missed_duty_even_when_committee_succeeds(self):
        from unittest.mock import patch
        p = self.policy(seats=4, foundation_seats=4, quotas=(0,0,0,0),
                        foundation_nodes=4, foundation_bonds=1,
                        honest_per_band=0, adversaries_per_band=0,
                        honest_uptime=.5, retry_rounds=0, check_replacement=0,
                        penalty_source='bond', miss_penalty_multiplier=5,
                        penalty_scope='miss')
        t = m.Trial(p)
        with patch.object(t.rng, 'random', side_effect=[.9, .1, .1, .1]):
            selected = t.tick(0)
        self.assertEqual(len(selected), 4)
        self.assertEqual(t.stats['unresolved_stalls'], 0)
        self.assertEqual(t.stats['completed_assignments'], 3)
        self.assertEqual(t.stats['performance_fines_count'], 1)
        self.assertEqual(t.fine_fund, 5)
        self.assertEqual(sorted(b.principal for _, b in selected), [95,100,100,100])
        t.assert_economy()

    def test_successful_duty_in_failed_committee_preserves_bond(self):
        p = self.policy(seats=4, foundation_seats=4, quotas=(0,0,0,0),
                        foundation_nodes=1, foundation_bonds=1,
                        honest_per_band=0, adversaries_per_band=0,
                        honest_uptime=1, retry_rounds=0, check_replacement=0,
                        penalty_source='bond', miss_penalty_multiplier=5,
                        penalty_scope='miss')
        t = m.Trial(p)
        selected = t.tick(0)
        self.assertEqual(len(selected), 1)
        o, b = selected[0]
        self.assertEqual(t.stats['unresolved_stalls'], 1)
        self.assertEqual(t.stats['completed_assignments'], 1)
        self.assertEqual(b.principal, 100)
        self.assertEqual(b.lock_until, b.liability_until)
        self.assertEqual(o.reward_wallet, 13)
        self.assertEqual(t.fine_fund, 0)
        t.assert_economy()

    def test_rolling_economic_attack_accounts_for_each_next_penalty(self):
        p = self.policy(penalty_source='bond', penalty_scope='miss',
                        penalty_schedule='rolling', miss_penalty_multiplier=5,
                        attacker_motivation='economic', disruption_value_yes=43)
        records = [m.base.seed_record(180) for _ in range(7)]
        self.assertTrue(m.should_attack(p, 7, records))
        records[0].observe('miss', 0)
        records[0].observe('success', 1)
        self.assertFalse(m.should_attack(p, 7, records))
        self.assertTrue(m.should_attack(replace(p, disruption_value_yes=48), 7, records))
        self.assertEqual(records[0].misses, 1)

    def test_escalating_penalty_is_charged_only_to_actual_missed_duty(self):
        from unittest.mock import patch
        p = self.policy(seats=4, foundation_seats=4, quotas=(0,0,0,0),
                        foundation_nodes=4, foundation_bonds=1,
                        honest_per_band=0, adversaries_per_band=0,
                        honest_uptime=.5, retry_rounds=0, check_replacement=0,
                        penalty_source='bond', miss_penalty_multiplier=5,
                        penalty_scope='miss', penalty_schedule='rolling')
        t = m.Trial(p)
        for op in t.operators:
            op.record.observe('miss', -2)
            op.record.observe('success', -1)
        with patch.object(t.rng, 'random', side_effect=[.9,.1,.1,.1]):
            selected = t.tick(0)
        self.assertEqual(t.stats['unresolved_stalls'], 0)
        self.assertEqual(t.stats['completed_assignments'], 3)
        self.assertEqual(t.fine_fund, 10)
        self.assertEqual(t.stats['honest_rolling_penalty_extra_yes'], 5)
        self.assertEqual(sorted(b.principal for _, b in selected), [90,100,100,100])
        t.assert_economy()

    def test_recovery_probe_preselects_disjoint_roles_without_extra_spending(self):
        p = self.policy(seats=12, foundation_seats=0, quotas=(3,3,3,3),
                        honest_per_band=35, adversaries_per_band=0,
                        honest_uptime=1, recovery_probe=1,
                        reserve_seats=12, authority_seats=12)
        t = m.Trial(p)
        selected = t.tick(0)
        self.assertEqual(len(selected),12)
        self.assertEqual(t.stats['recovery_both_roles_full'],1)
        self.assertEqual(t.stats['recovery_primary_finality_probe'],1)
        self.assertEqual(t.stats['recovery_unresolved_probe'],0)
        self.assertEqual(t.initial_reward_pool-t.reward_pool,12)
        self.assertEqual(sum(b.lock_until>0 for b in t.bonds.values()),12)
        t.assert_economy()

    def test_recovery_diagnostics_preserve_primary_random_sequence(self):
        p = self.policy(recovery_probe=1, reserve_seats=8, authority_seats=8)
        a = m.simulate(p)
        b = m.simulate(replace(p,recovery_probe=0))
        for key in ('unresolved_stalls','completed_assignments','performance_fines_count',
                    'conflicting_valid_certificates'):
            self.assertEqual(a['metrics'][key],b['metrics'][key])
        self.assertEqual(a['economy_mean_yes_per_trial'],b['economy_mean_yes_per_trial'])
        self.assertEqual(a['metrics']['recovery_probes'],p.trials*p.epochs)

    def test_invalid_research_configuration(self):
        for kw in ({'retry_rounds': -1}, {'band_policy':'invented'},
                   {'attacker_motivation':'invented'}, {'check_replacement':2},
                   {'attack_mode':'equivocate'}):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                self.policy(**kw).validate()


if __name__ == '__main__':
    unittest.main()

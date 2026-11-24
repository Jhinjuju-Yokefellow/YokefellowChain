import unittest
from dataclasses import replace

import population_scale_sim as s


class ScaleTests(unittest.TestCase):
    def test_exact_population_and_fixed_capital(self):
        for nodes in s.SIZES:
            with self.subTest(nodes=nodes):
                p=s.make_policy(nodes,trials=1,epochs=2,attack_epoch=0)
                ops=s.model.base.population(p)
                bad=[o for o in ops if o.malicious]
                self.assertEqual(len(ops),nodes)
                self.assertEqual(len(bad),48)
                self.assertEqual(sum(b.principal for o in bad for b in o.bonds),4800)
                self.assertEqual(sum(o.reward_wallet for o in bad),576)

    def test_percentage_case_exact_counts_including_remainders(self):
        for nodes,share in ((200,5),(500,5),(500,10),(1000,30),(10000,40)):
            with self.subTest(nodes=nodes,share=share):
                p=s.make_policy(nodes,share,trials=1,epochs=2,attack_epoch=0)
                ops=s.model.base.population(p)
                self.assertEqual(len(ops),nodes)
                bad=[o for o in ops if o.malicious]
                self.assertEqual(len(bad),nodes*share//100)
                self.assertEqual(sum(b.principal for o in bad for b in o.bonds),len(bad)*100)
                self.assertEqual(sum(o.reward_wallet for o in bad),len(bad)*12)

    def test_uniform_control(self):
        self.assertAlmostEqual(s.uniform_tail(188,48),.010887118023316057)
        self.assertEqual(s.uniform_tail(188,13),0)
        self.assertEqual(s.uniform_tail(188,188),1)
        self.assertGreater(s.uniform_tail(188,48),s.uniform_tail(988,48))

    def test_band_diagnostics_observe_actual_eligible_collateral(self):
        p=s.make_policy(200,trials=1,epochs=2,attack_epoch=0)
        t=s.ScaleTrial(p)
        op=next(o for o in t.operators if o.malicious)
        band=op.record.band(0)
        b=op.bonds[0]
        b.lock_until=10
        expected=sum(o.available_bond(0,p.bond_yes) is not None
                     for o in t.operators if not o.foundation and o.record.band(0)==band)
        t.choose(0)
        self.assertEqual(t.eligible_sums[band,'eligible'],expected)
        self.assertLess(t.eligible_sums[band,'eligible'],t.eligible_sums[band,'registered'])
        self.assertEqual(sum(t.eligible_sums[k,'registered'] for k in s.BANDS),200)
        t.assert_economy()

    def test_report_deterministic_and_does_not_change_primary_lottery(self):
        p=s.make_policy(200,20,trials=1,epochs=6,attack_epoch=0)
        a=s.simulate_case(p,20)
        self.assertEqual(a,s.simulate_case(p,20))
        original=s.model.simulate(p)
        self.assertEqual(a['primary']['unresolved_stalls'],original['metrics']['post_attack_unresolved_stalls'])
        self.assertEqual(a['primary']['blocking_opportunities'],original['metrics']['blocking_opportunity_epochs'])
        self.assertEqual(a['recovery_probe']['post_attack_unresolved_probes'],
                         original['metrics']['post_attack_recovery_unresolved_probe'])
        self.assertAlmostEqual(sum(row['mean_registered'] for row in a['eligible_bands_after_activation'].values()),200)
        self.assertLessEqual(a['recovery_probe']['mean_authority_seats'],20)

    def test_higher_bond_keeps_fixed_capital(self):
        p=s.make_policy(500,bond=400,trials=1,epochs=2,attack_epoch=0)
        ops=s.model.base.population(p)
        self.assertEqual(len(ops),500)
        self.assertEqual(sum(o.malicious for o in ops),12)
        self.assertEqual(sum(b.principal for o in ops if o.malicious for b in o.bonds),4800)

    def test_invalid_population(self):
        for kwargs in (dict(nodes=50),dict(nodes=200,share=100),
                       dict(nodes=200,bond=700),dict(nodes=200,epochs=10)):
            with self.subTest(kwargs=kwargs),self.assertRaises(ValueError):
                s.make_policy(**kwargs)


if __name__=='__main__':
    unittest.main()

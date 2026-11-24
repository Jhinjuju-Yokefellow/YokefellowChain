"""Tests of explicit handoff certificates and persistent failure scenarios."""
import unittest
from dataclasses import replace
import committee_handoff as h
import committee_resilience_sim as r


class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.old = h.Committee(0, 4, ('a','b','c','d'))
        self.new = h.Committee(1, 4, ('a','b','e','f'))
        self.proposal = h.Handoff('test','retire',1,'parent',self.old.digest(),self.new.digest())
        self.signers = [h.HonestSigner(x) for x in self.old.members]
        self.approvals = [s.approve(self.old,self.proposal) for s in self.signers[:3]]

    def verify(self, approvals=None, proposal=None, new=None, **kw):
        args = dict(chain='test', height=1, parent='parent', mode='retire',
                    finalized_checkpoint=False)
        args.update(kw)
        return h.valid_handoff(self.old,new or self.new,proposal or self.proposal,
                               self.approvals if approvals is None else approvals, **args)

    def test_valid_retirement_certificate_needs_strict_old_quorum(self):
        self.assertTrue(self.verify())
        self.assertFalse(self.verify([]))
        self.assertFalse(self.verify(self.approvals[:2]))
        self.assertFalse(self.verify([self.approvals[0]]*3))
        self.assertFalse(self.verify(self.approvals[:2]+[
            h.Approval('outsider',self.proposal.digest())]))

    def test_handoff_binds_chain_height_parent_and_exact_membership(self):
        for changes in (dict(chain='other'),dict(height=2),dict(parent='other')):
            self.assertFalse(self.verify(**changes))
        for changes in (dict(chain='other'),dict(height=2),dict(parent='other'),
                        dict(successor='wrong'),dict(previous='wrong')):
            self.assertFalse(self.verify(proposal=replace(self.proposal,**changes)))
        self.assertFalse(self.verify(new=replace(self.new,version=2)))
        self.assertFalse(self.verify(new=replace(self.new,members=('a','b','g','f'))))
        self.assertFalse(self.verify(new=replace(self.new,members=('a','b'))))

    def test_signers_cannot_finalize_old_height_after_retiring(self):
        for s in self.signers[:3]:
            self.assertFalse(s.final_vote('test',self.old,1,'parent','A'))
        self.assertTrue(self.signers[3].final_vote('test',self.old,1,'parent','A'))

    def test_prior_finality_vote_prevents_retirement(self):
        s=h.HonestSigner('a')
        self.assertTrue(s.final_vote('test',self.old,1,'parent','A'))
        self.assertIsNone(s.approve(self.old,self.proposal))
        self.assertFalse(s.final_vote('test',self.old,1,'parent','B'))

    def test_overlapping_signer_must_validate_successor_activation(self):
        s=self.signers[0]
        self.assertFalse(s.final_vote('test',self.new,1,'parent','B'))
        args=dict(chain='test',height=1,parent='parent',mode='retire',
                  finalized_checkpoint=False)
        self.assertFalse(s.activate(self.old,self.new,self.proposal,self.approvals[:2],**args))
        self.assertTrue(s.activate(self.old,self.new,self.proposal,self.approvals,**args))
        self.assertTrue(s.final_vote('test',self.new,1,'parent','B'))
        self.assertFalse(s.final_vote('test',self.old,1,'parent','A'))
        self.assertFalse(s.final_vote('test',self.new,1,'parent','C'))

    def test_checkpoint_handoff_requires_finalized_checkpoint(self):
        p=replace(self.proposal,mode='checkpoint',height=2)
        approvals=[s.approve(self.old,p) for s in self.signers[:3]]
        self.assertFalse(self.verify(approvals,p,height=2,mode='checkpoint'))
        self.assertTrue(self.verify(approvals,p,height=2,mode='checkpoint',
                                    finalized_checkpoint=True))

    def test_cannot_approve_conflicting_successors_at_same_height(self):
        other=h.Committee(1,4,('a','b','g','f'))
        p=replace(self.proposal,successor=other.digest())
        self.assertIsNone(self.signers[0].approve(self.old,p))

    def test_timeout_does_not_authorize_candidate_even_with_quorum(self):
        result=h.probe(self.old.members,self.new.members,4,{'a','b'},set(),
                       {'c','d'},{'a','b','e'})
        self.assertEqual(result['retirement_authorized'],0)
        self.assertEqual(result['retirement_and_candidate_quorum'],0)
        self.assertEqual(result['timeout_only_conflict_capacity'],1)

    def test_responsive_nonvoters_can_certify_retirement(self):
        result=h.probe(self.old.members,self.new.members,4,{'d'},set(),
                       set(),{'a','b','e'})
        self.assertEqual(result['retirement_approvals'],3)
        self.assertEqual(result['retirement_authorized'],1)
        self.assertEqual(result['retirement_and_candidate_quorum'],1)

    def test_blocking_coalition_can_also_block_retirement(self):
        old=tuple(str(i) for i in range(20))
        new=tuple('n'+str(i) for i in range(20))
        result=h.probe(old,new,20,set(old[:13]),set(old[13:]),
                       set(old[13:]),set(new))
        self.assertEqual(result['retirement_authorized'],0)
        self.assertEqual(result['timeout_only_conflict_capacity'],1)

    def test_intersection_threshold_is_distinct_from_liveness_threshold(self):
        old=tuple(str(i) for i in range(20))
        new=tuple('n'+str(i) for i in range(20))
        for count, expected in ((7,0),(8,1)):
            result=h.probe(old,new,20,set(),set(old[:count]),set(),set(new))
            self.assertEqual(result['old_quorum_intersection_exposure'],expected)

    def test_reject_duplicate_committee_members(self):
        with self.assertRaises(ValueError):
            h.Committee(1,4,('a','a','b','c'))


class StressTests(unittest.TestCase):
    def policy(self, **kwargs):
        d=dict(seats=20,foundation_seats=4,quotas=(4,4,4,4),
               foundation_nodes=12,honest_per_band=15,
               epochs=6,trials=1,attack_epoch=0,honest_uptime=1.0)
        d.update(kwargs)
        return r.Policy(**d)

    def test_compromised_reserved_nodes_reclassify_existing_collateral(self):
        normal=r.Trial(self.policy())
        compromised=r.Trial(self.policy(compromised_foundation_nodes=6))
        self.assertEqual(normal.original_total,compromised.original_total)
        self.assertEqual(normal.initial_reserve,compromised.initial_reserve)
        self.assertEqual(len(normal.operators),len(compromised.operators))
        self.assertEqual(compromised.adversarial_initial-normal.adversarial_initial,6*5*100)
        self.assertEqual(compromised.initial_attacker_reserve-normal.initial_attacker_reserve,6*5*12)
        self.assertEqual(sum(o.foundation and o.malicious for o in compromised.operators),6)

    def test_shared_provider_outage_persists_across_epochs_and_retries(self):
        p=self.policy(outage_probability=1.0,outage_providers=28,
                      outage_duration=3,retry_rounds=3)
        t=r.Trial(p)
        first=t.tick(0)
        self.assertEqual(t.stats['completed_assignments'],0)
        self.assertEqual(t.stats['provider_outage_misses'],len(first))
        self.assertEqual(t.stats['same_committee_recoveries'],0)
        self.assertEqual(t.stats['retry_rounds_used'],3)
        prior=set(t.offline_providers)
        t.tick(1)
        t.tick(2)
        self.assertEqual(prior,t.offline_providers)
        self.assertEqual(t.stats['outage_events'],1)
        self.assertEqual(t.stats['outage_epochs'],3)
        t.tick(3)
        self.assertEqual(t.stats['outage_events'],2)
        t.assert_economy()

    def test_stress_and_retirement_metrics_are_reported(self):
        p=self.policy(outage_probability=1.0,outage_providers=28,
                      outage_duration=3,compromised_foundation_nodes=2)
        report=r.simulate(p)
        m=report['metrics']
        self.assertGreater(m['unresolved_stalls'],0)
        self.assertGreater(m['provider_outage_misses'],0)
        self.assertEqual(m['retirement_authorized'],0)
        self.assertEqual(m['replacement_authorized'],0)
        self.assertEqual(report,r.simulate(p))

    def test_invalid_stress_parameters_rejected(self):
        for kw in (dict(compromised_foundation_nodes=13),dict(outage_probability=1.1),
                   dict(outage_probability=.5,outage_providers=0),
                   dict(outage_probability=.5,outage_providers=2,outage_duration=0),
                   dict(compromised_foundation_nodes=1,identity_proof_fraction=.5)):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                self.policy(**kw).validate()


if __name__=='__main__':
    unittest.main()
